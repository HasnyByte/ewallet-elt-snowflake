"""Write one row about the current Airflow run to AUDIT.PIPELINE_RUNS.

Airflow runs this as the last task, also when an earlier task failed, and passes the
facts about the run in RUN_* environment variables (see airflow/dags/ewallet_elt.py).
"""

import json
import os
import sys
from typing import Any

from snowflake.connector.errors import Error as SnowflakeError

from common.snowflake_db import connect
from extractor.tables import TABLES

AUDIT_TASK = "record_run"


def summarize(task_states: dict[str, str | None]) -> tuple[str, str | None]:
    """Return (status, failed task) of the run. The audit task itself does not count."""
    states = {task: state for task, state in task_states.items() if task != AUDIT_TASK}
    if states and all(state == "success" for state in states.values()):
        return "SUCCESS", None
    return "FAILED", next((task for task, state in states.items() if state == "failed"), None)


def record(cursor: Any, run_id: str, run_type: str, started_at: str, states: dict) -> tuple:
    """Insert the audit row and return (status, failed task, rows loaded)."""
    status, failed_task = summarize(states)
    # Only one run is active at a time, so everything loaded since the start is from this run.
    counts = " UNION ALL ".join(
        f"SELECT COUNT(*) AS n FROM RAW.{table} WHERE _LOADED_AT >= %(started_at)s::TIMESTAMP_LTZ"
        for table in TABLES
    )
    cursor.execute(f"SELECT SUM(n) FROM ({counts})", {"started_at": started_at})
    rows_loaded = int(cursor.fetchone()[0])
    cursor.execute(
        "INSERT INTO AUDIT.PIPELINE_RUNS "
        "(RUN_ID, RUN_TYPE, STATUS, FAILED_TASK, ROWS_LOADED, STARTED_AT, FINISHED_AT) "
        "SELECT %(run_id)s, %(run_type)s, %(status)s, %(failed_task)s, %(rows_loaded)s, "
        "%(started_at)s::TIMESTAMP_LTZ, CURRENT_TIMESTAMP()",
        {
            "run_id": run_id,
            "run_type": run_type,
            "status": status,
            "failed_task": failed_task,
            "rows_loaded": rows_loaded,
            "started_at": started_at,
        },
    )
    return status, failed_task, rows_loaded


def main() -> None:
    try:
        run_id = os.environ["RUN_ID"]
        run_type = os.environ["RUN_TYPE"]
        started_at = os.environ["RUN_STARTED_AT"]
        states = json.loads(os.environ["RUN_TASK_STATES"])
    except KeyError as exc:
        sys.exit(f"ERROR: {exc} is not set. This script is meant to be run by Airflow.")
    try:
        with connect() as conn, conn.cursor() as cursor:
            status, failed_task, rows = record(cursor, run_id, run_type, started_at, states)
    except ValueError as exc:
        sys.exit(f"ERROR: {exc}")
    except SnowflakeError as exc:
        sys.exit(f"ERROR: Snowflake: {exc}")
    print(f"Recorded {run_id}: {status}, failed task: {failed_task}, {rows:,} rows loaded")


if __name__ == "__main__":
    main()
