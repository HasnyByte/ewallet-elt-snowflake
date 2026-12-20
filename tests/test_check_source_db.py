import pytest
from check_source_db import get_connection_info

VALID_ENV = {
    "SOURCE_DB_NAME": "ewallet",
    "SOURCE_DB_USER": "ewallet_app",
    "SOURCE_DB_PASSWORD": "secret",
    "SOURCE_DB_PORT": "5433",
}


def test_builds_connection_settings_with_default_host():
    info = get_connection_info(VALID_ENV)

    assert info["host"] == "127.0.0.1"
    assert info["port"] == "5433"
    assert info["dbname"] == "ewallet"
    assert info["user"] == "ewallet_app"


def test_missing_variable_raises_clear_error():
    env = {key: value for key, value in VALID_ENV.items() if key != "SOURCE_DB_PASSWORD"}

    with pytest.raises(ValueError, match="SOURCE_DB_PASSWORD"):
        get_connection_info(env)
