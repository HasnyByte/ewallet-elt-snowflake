"""Connect to Snowflake as one of the project's service users, with a key pair."""

import os
from pathlib import Path

import snowflake.connector


def connect(
    user: str | None = None,
    key_file: str | None = None,
    role: str = "EWALLET_LOADER",
    schema: str = "RAW",
) -> snowflake.connector.SnowflakeConnection:
    """Open a connection. User and key default to the loader's SNOWFLAKE_* settings.

    Raises ValueError when a setting or the key file is missing.
    """
    settings = {
        "SNOWFLAKE_ACCOUNT": os.getenv("SNOWFLAKE_ACCOUNT"),
        "SNOWFLAKE_USER": user or os.getenv("SNOWFLAKE_USER"),
        "SNOWFLAKE_PRIVATE_KEY_FILE": key_file or os.getenv("SNOWFLAKE_PRIVATE_KEY_FILE"),
    }
    missing = [name for name, value in settings.items() if not value]
    if missing:
        raise ValueError(f"{', '.join(missing)} not set. Check your .env file.")
    key_path = Path(settings["SNOWFLAKE_PRIVATE_KEY_FILE"]).expanduser()
    if not key_path.is_file():
        raise ValueError(f"private key not found: {key_path}")
    return snowflake.connector.connect(
        account=settings["SNOWFLAKE_ACCOUNT"],
        user=settings["SNOWFLAKE_USER"],
        authenticator="SNOWFLAKE_JWT",
        private_key_file=str(key_path),
        role=role,
        warehouse="EWALLET_WH",
        database="EWALLET",
        schema=schema,
        login_timeout=60,
        # The pipeline runs no async queries, so always end the session on close.
        enable_server_session_keep_alive_auto_detection=False,
    )


def connect_as_transformer(schema: str) -> snowflake.connector.SnowflakeConnection:
    """Open a connection as the dbt user, the one that can read the marts."""
    return connect(
        user="EWALLET_TRANSFORMER_SVC",
        key_file=os.getenv("SNOWFLAKE_DBT_KEY_FILE", "~/.snowflake/ewallet_transformer_key.p8"),
        role="EWALLET_TRANSFORMER",
        schema=schema,
    )
