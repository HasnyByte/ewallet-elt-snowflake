import pytest

from common.source_db import EXTRACTOR, get_connection_info

VALID_ENV = {
    "SOURCE_DB_NAME": "ewallet",
    "SOURCE_DB_PORT": "5433",
    "SOURCE_DB_USER": "ewallet_app",
    "SOURCE_DB_PASSWORD": "secret",
    "EXTRACTOR_DB_USER": "extractor_ro",
    "EXTRACTOR_DB_PASSWORD": "other_secret",
}


def test_default_role_is_the_app_owner_on_localhost():
    info = get_connection_info(VALID_ENV)

    assert info["host"] == "127.0.0.1"
    assert info["port"] == "5433"
    assert info["dbname"] == "ewallet"
    assert info["user"] == "ewallet_app"


def test_extractor_role_uses_its_own_credentials():
    info = get_connection_info(VALID_ENV, EXTRACTOR)

    assert info["user"] == "extractor_ro"
    assert info["password"] == "other_secret"


def test_missing_variable_raises_clear_error():
    env = {key: value for key, value in VALID_ENV.items() if key != "EXTRACTOR_DB_PASSWORD"}

    with pytest.raises(ValueError, match="EXTRACTOR_DB_PASSWORD"):
        get_connection_info(env, EXTRACTOR)
