import pytest

from dashboard.export_data import export_mart


class FakeCursor:
    description = [("TRANSACTION_DATE",), ("TRANSACTION_COUNT",)]

    def __init__(self, rows):
        self.rows = rows

    def execute(self, sql):
        pass

    def fetchall(self):
        return self.rows


def test_mart_is_written_with_lowercase_header(tmp_path):
    assert export_mart(FakeCursor([("2026-12-30", 306)]), "mart_x", tmp_path) == 1
    assert (tmp_path / "mart_x.csv").read_text() == (
        "transaction_date,transaction_count\n2026-12-30,306\n"
    )


def test_empty_mart_keeps_the_previous_file(tmp_path):
    previous = tmp_path / "mart_x.csv"
    previous.write_text("old")

    with pytest.raises(ValueError, match="empty"):
        export_mart(FakeCursor([]), "mart_x", tmp_path)
    assert previous.read_text() == "old"
