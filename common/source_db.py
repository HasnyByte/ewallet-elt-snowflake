"""Connection to the source Postgres database, shared by the generator and the extractor.

Two sets of credentials exist in .env:
  SOURCE_DB_*     owner of the app schema, used by the generator (the "application")
  EXTRACTOR_DB_*  read-only role, used by the pipeline
"""

import os
from collections.abc import Mapping

import psycopg
from dotenv import load_dotenv

APP = "SOURCE_DB"
EXTRACTOR = "EXTRACTOR_DB"


def get_connection_info(env: Mapping[str, str], role: str = APP) -> dict[str, str]:
    """Build psycopg connection settings for one role from environment variables.

    Raises ValueError listing every missing variable, so a broken .env
    fails with a clear message instead of a vague connection error.
    """
    required = ("SOURCE_DB_NAME", "SOURCE_DB_PORT", f"{role}_USER", f"{role}_PASSWORD")
    missing = [name for name in required if not env.get(name)]
    if missing:
        raise ValueError(f"Missing environment variables: {', '.join(missing)}")
    return {
        "host": env.get("SOURCE_DB_HOST", "127.0.0.1"),
        "port": env["SOURCE_DB_PORT"],
        "dbname": env["SOURCE_DB_NAME"],
        "user": env[f"{role}_USER"],
        "password": env[f"{role}_PASSWORD"],
    }


def connect(role: str = APP) -> psycopg.Connection:
    """Open a connection to the source database as the given role."""
    load_dotenv()
    return psycopg.connect(**get_connection_info(os.environ, role), connect_timeout=5)
