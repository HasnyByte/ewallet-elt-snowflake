"""Connection helper for the source Postgres database (settings come from .env)."""

import os

import psycopg
from dotenv import load_dotenv


def connect() -> psycopg.Connection:
    """Open a connection to the source database using SOURCE_DB_* variables."""
    load_dotenv()
    return psycopg.connect(
        host=os.getenv("SOURCE_DB_HOST", "127.0.0.1"),
        port=os.environ["SOURCE_DB_PORT"],
        dbname=os.environ["SOURCE_DB_NAME"],
        user=os.environ["SOURCE_DB_USER"],
        password=os.environ["SOURCE_DB_PASSWORD"],
        connect_timeout=5,
    )
