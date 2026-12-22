from datetime import UTC, datetime, timedelta, timezone

from extractor.window import BEGINNING, Window, data_key, manifest_key, next_window


def utc(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, 22, hour, minute, tzinfo=UTC)


def test_first_run_covers_all_history_up_to_the_last_full_hour():
    assert next_window(None, utc(10, 52)) == Window(BEGINNING, utc(10))


def test_hour_stays_open_until_the_safety_lag_has_passed():
    assert next_window(utc(10), utc(11, 9)) is None
    assert next_window(utc(10), utc(11, 10)) == Window(utc(10), utc(11))


def test_window_catches_up_after_downtime():
    assert next_window(utc(3), utc(10, 30)) == Window(utc(3), utc(10))


def test_consecutive_windows_have_no_gap_and_no_overlap():
    first = next_window(None, utc(10, 30))
    second = next_window(first.end, utc(11, 30))

    assert second.start == first.end


def test_window_is_the_same_for_any_time_zone():
    wib = timezone(timedelta(hours=7))

    assert next_window(None, utc(10, 30).astimezone(wib)) == next_window(None, utc(10, 30))


def test_keys_are_deterministic_and_partitioned_by_window_end():
    window = Window(utc(9), utc(10))

    assert data_key("users", window) == (
        "landing/users/dt=2026-12-22/hour=10/users_20261222T090000Z_20261222T100000Z.parquet"
    )
    assert manifest_key(window) == "manifests/20261222T100000Z.json"
