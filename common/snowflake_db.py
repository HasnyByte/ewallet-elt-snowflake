"""Connect to Snowflake as the pipeline's service user, with a key pair."""

import os
from pathlib import Path

import snowflake.connector


def connect() -> snowflake.connector.SnowflakeConnection:
    """Open a connection from the SNOWFLAKE_* settings. Raises ValueError when one is missing."""
    names = ("SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER", "SNOWFLAKE_PRIVATE_KEY_FILE")
    missing = [name for name in names if not os.getenv(name)]
    if missing:
        raise ValueError(f"{', '.join(missing)} not set. Check your .env file.")
    key_file = Path(os.environ["SNOWFLAKE_PRIVATE_KEY_FILE"]).expanduser()
    if not key_file.is_file():
        raise ValueError(f"private key not found: {key_file}")
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        authenticator="SNOWFLAKE_JWT",
        private_key_file=str(key_file),
        role="EWALLET_LOADER",
        warehouse="EWALLET_WH",
        database="EWALLET",
        schema="RAW",
        login_timeout=60,
        # The pipeline runs no async queries, so always end the session on close.
        enable_server_session_keep_alive_auto_detection=False,
    )
