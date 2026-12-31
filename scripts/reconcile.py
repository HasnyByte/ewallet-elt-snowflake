"""Compare the transactions in Snowflake with the source, after dbt has run.

For every business day, the number of transactions and their total amount must be equal in
Postgres and in Snowflake. A transaction that changed after the watermark is not extracted
yet (or only in an older version), so it is left out on both sides.

The result is saved to AUDIT.RECONCILIATION. A mismatch exits with code 1.

Usage (from the repository root, after extract, load and dbt):
    uv run python -m scripts.reconcile
"""

import json
import os
import sys
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import boto3
import psycopg
from botocore.exceptions import BotoCoreError, ClientError
from dotenv import load_dotenv
from snowflake.connector.errors import Error as SnowflakeError

from common.snowflake_db import connect_as_transformer
from common.source_db import EXTRACTOR, connect
from extractor.storage import read_watermark

DailyTotals = dict[date, tuple[int, Decimal]]  # business day -> (rows, amount)
MAX_DAYS_SHOWN = 10


def read_source(conn: psycopg.Connection, watermark: datetime) -> tuple[DailyTotals, list[int]]:
    """Return the daily totals up to the watermark and the ids that changed after it."""
    # One snapshot, so a transaction cannot change between the two queries.
    conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
    with conn.transaction():
        totals = conn.execute(
            "SELECT (created_at AT TIME ZONE 'Asia/Jakarta')::date, COUNT(*), SUM(amount_idr) "
            "FROM app.transactions WHERE updated_at < %s GROUP BY 1",
            (watermark,),
        ).fetchall()
        in_flight = conn.execute(
            "SELECT transaction_id FROM app.transactions WHERE updated_at >= %s", (watermark,)
        ).fetchall()
    return {day: (rows, amount) for day, rows, amount in totals}, [row[0] for row in in_flight]


def read_warehouse(cursor: Any, in_flight: list[int]) -> tuple[DailyTotals, int, int]:
    """Return the daily totals, the excluded rows and the rows in the fact table."""
    not_in_flight = (
        "transaction_id NOT IN (SELECT value::NUMBER FROM TABLE(FLATTEN(PARSE_JSON(%s))))"
    )
    ids = (json.dumps(in_flight),)
    cursor.execute(
        "SELECT transaction_date, COUNT(*), SUM(amount_idr), COUNT_IF(NOT is_reportable) "
        f"FROM INTERMEDIATE.INT_TRANSACTIONS_CHECKED WHERE {not_in_flight} GROUP BY 1",
        ids,
    )
    days = cursor.fetchall()
    cursor.execute(f"SELECT COUNT(*) FROM MARTS.FCT_TRANSACTIONS WHERE {not_in_flight}", ids)
    mart_rows = cursor.fetchone()[0]
    totals = {day: (rows, amount) for day, rows, amount, _ in days}
    return totals, sum(day[3] for day in days), mart_rows


def mismatched_days(source: DailyTotals, warehouse: DailyTotals) -> list[date]:
    """Business days where the rows or the amount differ, or that exist on one side only."""
    return sorted(
        day for day in source.keys() | warehouse.keys() if source.get(day) != warehouse.get(day)
    )


def grand_total(days: DailyTotals) -> tuple[int, Decimal]:
    return sum(rows for rows, _ in days.values()), sum(
        (amount for _, amount in days.values()), Decimal(0)
    )


def reconcile(cursor: Any, conn: psycopg.Connection, watermark: datetime, run_id: str) -> bool:
    """Compare both sides, print and save the result. Returns True when they match."""
    source, in_flight = read_source(conn, watermark)
    warehouse, excluded, mart_rows = read_warehouse(cursor, in_flight)
    days = mismatched_days(source, warehouse)
    source_rows, source_amount = grand_total(source)
    warehouse_rows, warehouse_amount = grand_total(warehouse)
    ok = not days and mart_rows == warehouse_rows - excluded

    print(f"Watermark: {watermark.isoformat()}, {len(in_flight):,} later changes not compared")
    print(f"  source     {source_rows:>9,} rows  IDR {source_amount:>20,.0f}")
    print(f"  warehouse  {warehouse_rows:>9,} rows  IDR {warehouse_amount:>20,.0f}")
    print(f"  fact table {mart_rows:>9,} rows  ({excluded:,} excluded as not reportable)")
    for day in days[:MAX_DAYS_SHOWN]:
        print(f"  FAIL {day}: source {source.get(day)}, warehouse {warehouse.get(day)}")
    if len(days) > MAX_DAYS_SHOWN:
        print(f"  ... and {len(days) - MAX_DAYS_SHOWN} more days")

    cursor.execute(
        "INSERT INTO AUDIT.RECONCILIATION (RUN_ID, STATUS, WATERMARK, SOURCE_ROWS, "
        "SOURCE_AMOUNT, WAREHOUSE_ROWS, WAREHOUSE_AMOUNT, EXCLUDED_ROWS, MART_ROWS, "
        "IN_FLIGHT_ROWS, MISMATCHED_DAYS, CHECKED_AT) "
        "SELECT %s, %s, %s::TIMESTAMP_LTZ, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP()",
        (
            run_id,
            "MATCH" if ok else "MISMATCH",
            watermark.isoformat(),
            source_rows,
            source_amount,
            warehouse_rows,
            warehouse_amount,
            excluded,
            mart_rows,
            len(in_flight),
            len(days),
        ),
    )
    return ok


def main() -> None:
    load_dotenv()
    bucket = os.getenv("S3_LANDING_BUCKET")
    if not bucket:
        sys.exit("ERROR: S3_LANDING_BUCKET is not set. Check your .env file.")
    # Airflow sets this variable for every Bash task.
    run_id = os.getenv("AIRFLOW_CTX_DAG_RUN_ID", "local")
    try:
        watermark = read_watermark(boto3.client("s3"), bucket)
        if watermark is None:
            sys.exit("ERROR: no manifest found. Run the extractor first.")
        with (
            connect(EXTRACTOR) as source,
            connect_as_transformer(schema="MARTS") as warehouse,
            warehouse.cursor() as cursor,
        ):
            ok = reconcile(cursor, source, watermark, run_id)
    except ValueError as exc:
        sys.exit(f"ERROR: {exc}")
    except psycopg.Error as exc:
        sys.exit(f"ERROR: source database: {exc}")
    except SnowflakeError as exc:
        sys.exit(f"ERROR: Snowflake: {exc}")
    except (BotoCoreError, ClientError) as exc:
        sys.exit(f"ERROR: S3: {exc}")
    if not ok:
        sys.exit("ERROR: Snowflake does not match the source.")
    print("OK: Snowflake matches the source.")


if __name__ == "__main__":
    main()
