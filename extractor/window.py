"""Extraction windows and the S3 keys derived from them (pure functions, no I/O).

A run extracts rows with  start <= updated_at < end.  The end of one window is the
start of the next, so windows never overlap and never leave a gap. All times are UTC.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

# The source writes rows whose updated_at is a few minutes old by the time they are
# committed (the simulator back-dates them by up to one 5-minute tick). Waiting 10
# minutes before closing an hour keeps those late rows from being skipped forever.
SAFETY_LAG = timedelta(minutes=10)

# Start of the very first window: early enough to include all history.
BEGINNING = datetime(1970, 1, 1, tzinfo=UTC)

MANIFEST_PREFIX = "manifests/"


@dataclass(frozen=True)
class Window:
    start: datetime
    end: datetime


def next_window(watermark: datetime | None, now: datetime) -> Window | None:
    """The window to extract now, or None when no full hour is ready yet.

    watermark is the end of the last completed window (None on the first run).
    After downtime the window simply spans several hours and catches up.
    """
    end = (now.astimezone(UTC) - SAFETY_LAG).replace(minute=0, second=0, microsecond=0)
    start = watermark or BEGINNING
    return Window(start, end) if start < end else None


def compact(moment: datetime) -> str:
    """20261222T100000Z: sorts in time order and is safe in an S3 key."""
    return moment.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def data_key(table: str, window: Window) -> str:
    """Same window, same key: a retry overwrites its own file instead of adding one."""
    return (
        f"landing/{table}/dt={window.end:%Y-%m-%d}/hour={window.end:%H}/"
        f"{table}_{compact(window.start)}_{compact(window.end)}.parquet"
    )


def manifest_key(window: Window) -> str:
    return f"{MANIFEST_PREFIX}{compact(window.end)}.json"
