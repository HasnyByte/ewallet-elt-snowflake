"""Check that the S3 landing files hold every source row exactly once.

A row version is identified by (primary key, updated_at). For each table:
  missing     rows in Postgres with updated_at < watermark that are not in S3
  duplicated  row versions that appear more than once in S3
Both must be 0. Only files listed in a manifest are read, like the loader will do.

Usage (from the repository root):
    uv run python -m scripts.verify_landing
"""

import io
import json
import os
import sys
from collections import Counter
from collections.abc import Iterable

import boto3
import pyarrow.parquet as pq
from dotenv import load_dotenv

from common.source_db import EXTRACTOR, connect
from extractor.storage import read_watermark
from extractor.tables import TABLES
from extractor.window import MANIFEST_PREFIX


def compare(source: Iterable[tuple], landed: Iterable[tuple]) -> tuple[int, int]:
    """Return (missing, duplicated) counts of row versions."""
    landed_counts = Counter(landed)
    missing = sum(1 for version in source if version not in landed_counts)
    duplicated = sum(count - 1 for count in landed_counts.values())
    return missing, duplicated


def list_landed_files(s3, bucket: str) -> list[dict]:
    """All non-empty files recorded in the manifests."""
    pages = s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=MANIFEST_PREFIX)
    files = []
    for page in pages:
        for item in page.get("Contents", []):
            body = s3.get_object(Bucket=bucket, Key=item["Key"])["Body"].read()
            files += [file for file in json.loads(body)["files"] if file["key"]]
    return files


def main() -> None:
    load_dotenv()
    bucket = os.environ["S3_LANDING_BUCKET"]
    s3 = boto3.client("s3")
    watermark = read_watermark(s3, bucket)
    if watermark is None:
        sys.exit("ERROR: no manifest found. Run the extractor first.")
    files = list_landed_files(s3, bucket)
    print(f"Watermark: {watermark.isoformat()}")

    failed = False
    with connect(EXTRACTOR) as conn:
        for table, schema in TABLES.items():
            version_columns = [schema.names[0], "updated_at"]  # the first column is the key
            landed: list[tuple] = []
            for file in files:
                if file["table"] == table:
                    body = s3.get_object(Bucket=bucket, Key=file["key"])["Body"].read()
                    data = pq.read_table(io.BytesIO(body), columns=version_columns)
                    landed += zip(*(column.to_pylist() for column in data.columns), strict=True)
            source = conn.execute(
                f"SELECT {', '.join(version_columns)} FROM app.{table} WHERE updated_at < %s",
                (watermark,),
            ).fetchall()
            missing, duplicated = compare(source, landed)
            ok = missing == 0 and duplicated == 0
            failed = failed or not ok
            print(
                f"  {'OK  ' if ok else 'FAIL'} {table:<13} source {len(source):>9,}  "
                f"landed {len(landed):>9,}  missing {missing}  duplicated {duplicated}"
            )
    if failed:
        sys.exit("ERROR: landing files do not match the source.")


if __name__ == "__main__":
    main()
