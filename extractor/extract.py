"""Extract new and changed rows from Postgres to Parquet files in S3.

One run = one time window for all tables:
  1. read the watermark (the newest manifest in S3),
  2. read rows with start <= updated_at < end, all tables from one snapshot,
  3. upload one Parquet file per table that has rows,
  4. upload the manifest, which marks the run as complete.

If the run fails before step 4 the watermark has not moved, so the next run
extracts the same rows again. Nothing is lost.

Usage (from the repository root):
    uv run python -m extractor.extract
"""

import io
import os
import sys
from datetime import UTC, datetime

import boto3
import psycopg
import pyarrow as pa
import pyarrow.parquet as pq
from botocore.exceptions import BotoCoreError, ClientError
from dotenv import load_dotenv

from common.source_db import EXTRACTOR, connect
from extractor.storage import read_watermark, write_data, write_manifest
from extractor.tables import TABLES
from extractor.window import Window, data_key, next_window

BATCH_ROWS = 50_000


def table_to_parquet(
    conn: psycopg.Connection, table: str, schema: pa.Schema, window: Window
) -> tuple[bytes, int]:
    """Return (Parquet file content, row count) for one table and window."""
    query = (
        f"SELECT {', '.join(schema.names)} FROM app.{table} "
        "WHERE updated_at >= %s AND updated_at < %s"
    )
    buffer = io.BytesIO()
    row_count = 0
    # A named cursor streams from the server in batches instead of loading every row at once.
    with (
        conn.cursor(name=f"extract_{table}") as cur,
        pq.ParquetWriter(buffer, schema, compression="snappy") as writer,
    ):
        cur.execute(query, (window.start, window.end))
        while rows := cur.fetchmany(BATCH_ROWS):
            columns = [
                pa.array(values, type=field.type)
                for values, field in zip(zip(*rows, strict=True), schema, strict=True)
            ]
            writer.write_batch(pa.record_batch(columns, schema=schema))
            row_count += len(rows)
    return buffer.getvalue(), row_count


def run(conn: psycopg.Connection, s3, bucket: str, now: datetime) -> str | None:
    """Extract the next window. Returns the manifest key, or None when nothing is due."""
    window = next_window(read_watermark(s3, bucket), now)
    if window is None:
        print("Nothing to extract: no complete hour since the last run.")
        return None
    print(f"Window: {window.start.isoformat()} <= updated_at < {window.end.isoformat()}")

    # One snapshot: all tables are read as they were at the same moment.
    conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
    files = []
    with conn.transaction():
        for table, schema in TABLES.items():
            body, row_count = table_to_parquet(conn, table, schema, window)
            key = None
            if row_count:
                key = data_key(table, window)
                write_data(s3, bucket, key, body)
            files.append({"table": table, "key": key, "rows": row_count})
            size_kb = len(body) / 1024 if row_count else 0
            print(f"  {table:<13} {row_count:>9,} rows  {size_kb:>9,.1f} KB")

    key = write_manifest(s3, bucket, window, now, files)
    print(f"Manifest: s3://{bucket}/{key}")
    return key


def main() -> None:
    load_dotenv()
    bucket = os.getenv("S3_LANDING_BUCKET")
    if not bucket:
        sys.exit("ERROR: S3_LANDING_BUCKET is not set. Check your .env file.")
    try:
        s3 = boto3.client("s3")  # credentials come from AWS_PROFILE
        with connect(EXTRACTOR) as conn:
            run(conn, s3, bucket, datetime.now(UTC))
    except ValueError as exc:
        sys.exit(f"ERROR: {exc}")
    except psycopg.Error as exc:
        sys.exit(f"ERROR: source database: {exc}")
    except (BotoCoreError, ClientError) as exc:
        sys.exit(f"ERROR: S3: {exc}")


if __name__ == "__main__":
    main()
