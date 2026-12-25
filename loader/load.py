"""Load landed Parquet files from S3 into the Snowflake RAW tables.

For each table:
  1. list the files recorded in the manifests (only complete extractor runs),
  2. skip the files that are already in the table,
  3. COPY the rest,
  4. check that every file has as many rows in Snowflake as its manifest says.

The table itself is the record of what is loaded (_SOURCE_FILE), so there is no
separate state to keep in step. Running twice loads nothing the second time.

Usage (from the repository root):
    uv run python -m loader.load
"""

import os
import sys
from itertools import batched
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from dotenv import load_dotenv
from snowflake.connector.errors import Error as SnowflakeError

from common.snowflake_db import connect
from extractor.storage import list_landed_files
from extractor.tables import TABLES

STAGE_PREFIX = "landing/"  # the stage RAW.LANDING points to this folder of the bucket
MAX_FILES_PER_COPY = 1000  # Snowflake's limit for FILES = (...)


def copy_statement(table: str, keys: list[str] | tuple[str, ...]) -> str:
    names = ", ".join(f"'{key.removeprefix(STAGE_PREFIX)}'" for key in keys)
    return (
        f"COPY INTO {table} FROM @LANDING FILES = ({names}) "
        "MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE "
        "INCLUDE_METADATA = ("
        "_SOURCE_FILE = METADATA$FILENAME, _LOADED_AT = METADATA$START_SCAN_TIME)"
    )


def rows_per_file(cursor: Any, table: str) -> dict[str, int]:
    """Rows in the RAW table, counted by the file they came from."""
    cursor.execute(f"SELECT _SOURCE_FILE, COUNT(*) FROM {table} GROUP BY _SOURCE_FILE")
    return dict(cursor.fetchall())


def load_table(cursor: Any, table: str, expected: dict[str, int]) -> bool:
    """Load the missing files of one table. expected maps file key to row count."""
    already_loaded = rows_per_file(cursor, table)
    pending = sorted(key for key in expected if key not in already_loaded)
    for keys in batched(pending, MAX_FILES_PER_COPY):
        cursor.execute(copy_statement(table, keys))

    loaded = rows_per_file(cursor, table)
    wrong = sorted(key for key in expected if loaded.get(key, 0) != expected[key])
    new_rows = sum(loaded.get(key, 0) for key in pending)
    print(
        f"  {'FAIL' if wrong else 'OK  '} {table:<13} "
        f"{len(pending):>4} new files  {new_rows:>9,} new rows  {sum(loaded.values()):>9,} total"
    )
    for key in wrong:
        print(f"       {key}: expected {expected[key]:,} rows, found {loaded.get(key, 0):,}")
    return not wrong


def main() -> None:
    load_dotenv()
    bucket = os.getenv("S3_LANDING_BUCKET")
    if not bucket:
        sys.exit("ERROR: S3_LANDING_BUCKET is not set. Check your .env file.")
    try:
        files = list_landed_files(boto3.client("s3"), bucket)
        print(f"Files in manifests: {len(files)}")
        with connect() as conn, conn.cursor() as cursor:
            results = [
                load_table(
                    cursor, table, {f["key"]: f["rows"] for f in files if f["table"] == table}
                )
                for table in TABLES
            ]
    except ValueError as exc:
        sys.exit(f"ERROR: {exc}")
    except SnowflakeError as exc:
        sys.exit(f"ERROR: Snowflake: {exc}")
    except (BotoCoreError, ClientError) as exc:
        sys.exit(f"ERROR: S3: {exc}")
    if not all(results):
        sys.exit("ERROR: row counts in Snowflake do not match the manifests.")


if __name__ == "__main__":
    main()
