import json
from datetime import UTC, datetime

import boto3
import pytest
from moto import mock_aws

from extractor.storage import read_watermark, write_manifest
from extractor.window import Window

BUCKET = "test-landing"


@pytest.fixture
def s3(monkeypatch):
    """An in-memory S3 from moto: no network and no real AWS account."""
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=BUCKET)
        yield client


def hour(value: int) -> datetime:
    return datetime(2026, 12, 22, value, tzinfo=UTC)


def test_watermark_is_none_before_the_first_run(s3):
    assert read_watermark(s3, BUCKET) is None


def test_watermark_is_the_end_of_the_newest_manifest(s3):
    write_manifest(s3, BUCKET, Window(hour(10), hour(11)), hour(12), [])
    write_manifest(s3, BUCKET, Window(hour(9), hour(10)), hour(12), [])

    assert read_watermark(s3, BUCKET) == hour(11)


def test_data_file_without_manifest_does_not_move_the_watermark(s3):
    s3.put_object(Bucket=BUCKET, Key="landing/users/dt=2026-12-22/hour=11/x.parquet", Body=b"x")

    assert read_watermark(s3, BUCKET) is None


def test_manifest_records_window_and_row_counts(s3):
    files = [{"table": "users", "key": "landing/users/x.parquet", "rows": 7}]
    key = write_manifest(s3, BUCKET, Window(hour(9), hour(10)), hour(11), files)

    manifest = json.loads(s3.get_object(Bucket=BUCKET, Key=key)["Body"].read())
    assert manifest["window_start"] == "2026-12-22T09:00:00+00:00"
    assert manifest["window_end"] == "2026-12-22T10:00:00+00:00"
    assert manifest["files"] == files
