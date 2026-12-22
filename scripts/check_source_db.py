"""Check that both source database roles can log in from the host machine.

Connects over TCP with the credentials in .env. Unlike psql inside the
container, this also verifies the passwords.

Usage (from the repository root):
    uv run python -m scripts.check_source_db
"""

import sys

import psycopg

from common.source_db import APP, EXTRACTOR, connect

CHECK_SQL = "SELECT current_database(), current_user, current_setting('transaction_read_only')"


def main() -> None:
    for role in (APP, EXTRACTOR):
        try:
            with connect(role) as conn:
                database, user, read_only = conn.execute(CHECK_SQL).fetchone()
        except ValueError as exc:
            sys.exit(f"ERROR: {exc}. Check your .env file.")
        except psycopg.OperationalError as exc:
            sys.exit(f"ERROR: connection failed for {role}: {exc}")
        print(f"OK: connected to '{database}' as '{user}' (read-only: {read_only})")


if __name__ == "__main__":
    main()
