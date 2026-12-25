import re

from loader.load import copy_statement, load_table

OLD = "landing/users/dt=2026-12-22/hour=10/users_a.parquet"
NEW = "landing/users/dt=2026-12-22/hour=11/users_b.parquet"


class FakeSnowflake:
    """Answers the two statements the loader sends, for one table."""

    def __init__(self, rows_in_s3: dict[str, int], loaded: dict[str, int]):
        self.rows_in_s3 = rows_in_s3
        self.loaded = loaded
        self.copies: list[str] = []

    def execute(self, sql: str) -> None:
        if sql.startswith("COPY"):
            self.copies.append(sql)
            for name in re.findall(r"'([^']+)'", sql):
                self.loaded[f"landing/{name}"] = self.rows_in_s3[f"landing/{name}"]

    def fetchall(self) -> list[tuple[str, int]]:
        return list(self.loaded.items())


def test_copy_names_files_relative_to_the_stage():
    sql = copy_statement("users", [OLD, NEW])

    assert (
        "FILES = ('users/dt=2026-12-22/hour=10/users_a.parquet', "
        "'users/dt=2026-12-22/hour=11/users_b.parquet')" in sql
    )


def test_only_new_files_are_copied():
    snowflake = FakeSnowflake({OLD: 5, NEW: 2}, loaded={OLD: 5})

    assert load_table(snowflake, "users", {OLD: 5, NEW: 2})
    assert len(snowflake.copies) == 1
    assert "users_a" not in snowflake.copies[0]


def test_second_run_copies_nothing():
    snowflake = FakeSnowflake({OLD: 5}, loaded={})
    load_table(snowflake, "users", {OLD: 5})

    assert load_table(snowflake, "users", {OLD: 5})
    assert len(snowflake.copies) == 1


def test_row_count_different_from_the_manifest_fails():
    snowflake = FakeSnowflake({OLD: 4}, loaded={})

    assert not load_table(snowflake, "users", {OLD: 5})
