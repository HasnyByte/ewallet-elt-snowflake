"""Read and write the S3 landing bucket.

A manifest is written last, after every data file of the run is uploaded, so it
marks the run as complete. The newest manifest is also the watermark: there is no
separate state file that could disagree with it.
"""

import json
from datetime import datetime
from typing import Any

from extractor.window import MANIFEST_PREFIX, Window, manifest_key


def read_watermark(s3: Any, bucket: str) -> datetime | None:
    """End of the last completed window, or None when nothing was extracted yet."""
    pages = s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=MANIFEST_PREFIX)
    keys = [item["Key"] for page in pages for item in page.get("Contents", [])]
    if not keys:
        return None
    body = s3.get_object(Bucket=bucket, Key=max(keys))["Body"].read()
    return datetime.fromisoformat(json.loads(body)["window_end"])


def list_landed_files(s3: Any, bucket: str) -> list[dict]:
    """All non-empty files recorded in the manifests: [{"table", "key", "rows"}, ...]."""
    pages = s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=MANIFEST_PREFIX)
    files = []
    for page in pages:
        for item in page.get("Contents", []):
            body = s3.get_object(Bucket=bucket, Key=item["Key"])["Body"].read()
            files += [file for file in json.loads(body)["files"] if file["key"]]
    return files


def write_data(s3: Any, bucket: str, key: str, body: bytes) -> None:
    s3.put_object(Bucket=bucket, Key=key, Body=body)


def write_manifest(
    s3: Any, bucket: str, window: Window, extracted_at: datetime, files: list[dict]
) -> str:
    """Record what the run produced. Returns the manifest key."""
    manifest = {
        "window_start": window.start.isoformat(),
        "window_end": window.end.isoformat(),
        "extracted_at": extracted_at.isoformat(),
        "files": files,
    }
    key = manifest_key(window)
    s3.put_object(
        Bucket=bucket,
        Key=key,
        Body=json.dumps(manifest, indent=2).encode(),
        ContentType="application/json",
    )
    return key
