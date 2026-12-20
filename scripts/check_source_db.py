"""Check that the source Postgres database is reachable from the host machine.

Connects over TCP (127.0.0.1:SOURCE_DB_PORT) with the credentials in .env.
Unlike psql inside the container, this also verifies the password.
"""

import os
import sys
from collections.abc import Mapping

import psycopg
from dotenv import load_dotenv

REQUIRED_VARS = ("SOURCE_DB_NAME", "SOURCE_DB_USER", "SOURCE_DB_PASSWORD", "SOURCE_DB_PORT")


def get_connection_info(env: Mapping[str, str]) -> dict[str, str]:
    """Build psycopg connection settings from environment variables.

    Raises ValueError listing every missing variable, so a broken .env
    fails with a clear message instead of a vague connection error.
    """
    missing = [name for name in REQUIRED_VARS if not env.get(name)]
    if missing:
        raise ValueError(f"Missing environment variables: {', '.join(missing)}")
    return {
        "host": env.get("SOURCE_DB_HOST", "127.0.0.1"),
        "port": env["SOURCE_DB_PORT"],
        "dbname": env["SOURCE_DB_NAME"],
        "user": env["SOURCE_DB_USER"],
        "password": env["SOURCE_DB_PASSWORD"],
    }


def main() -> None:
    load_dotenv()
    try:
        info = get_connection_info(os.environ)
    except ValueError as exc:
        sys.exit(f"ERROR: {exc}. Check your .env file.")

    try:
        with psycopg.connect(**info, connect_timeout=5) as conn:
            row = conn.execute("SELECT current_database(), current_user, version()").fetchone()
    except psycopg.OperationalError as exc:
        sys.exit(f"ERROR: connection failed: {exc}")

    print(f"OK: connected to '{row[0]}' as '{row[1]}' on {info['host']}:{info['port']}")
    print(row[2])


if __name__ == "__main__":
    main()
