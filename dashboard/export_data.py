"""Save the dashboard marts as small CSV files, so the dashboard runs without Snowflake.

Run from the repository root: python -m dashboard.export_data
"""

import csv
import os
import sys
from pathlib import Path

import snowflake.connector
from dotenv import load_dotenv

from common.snowflake_db import connect

DATA_DIR = Path(__file__).parent / "data"
MARTS = ("mart_daily_transactions", "mart_hourly_transactions", "mart_daily_data_quality")


def export_mart(cur, mart: str, data_dir: Path) -> int:
    """Write one mart to <data_dir>/<mart>.csv and return its row count."""
    cur.execute(f"SELECT * FROM {mart} ORDER BY ALL")  # sorted, so git shows real changes only
    columns = [column[0].lower() for column in cur.description]
    rows = cur.fetchall()
    if not rows:
        raise ValueError(f"{mart} is empty, keeping the previous file")
    with open(data_dir / f"{mart}.csv", "w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)
    return len(rows)


def main() -> int:
    load_dotenv()
    DATA_DIR.mkdir(exist_ok=True)
    try:
        with (
            connect(
                user="EWALLET_TRANSFORMER_SVC",
                key_file=os.getenv(
                    "SNOWFLAKE_DBT_KEY_FILE", "~/.snowflake/ewallet_transformer_key.p8"
                ),
                role="EWALLET_TRANSFORMER",
                schema="MARTS",
            ) as conn,
            conn.cursor() as cur,
        ):
            for mart in MARTS:
                print(f"{mart:<26} {export_mart(cur, mart, DATA_DIR):>6,} rows")
    except (ValueError, snowflake.connector.Error) as error:
        print(f"Export failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
