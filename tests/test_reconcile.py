from datetime import date
from decimal import Decimal

from scripts.reconcile import grand_total, mismatched_days

MONDAY, TUESDAY = date(2026, 12, 28), date(2026, 12, 29)


def test_equal_totals_match():
    # Snowflake returns 100.00 and Postgres 100: same amount, different notation.
    source = {MONDAY: (2, Decimal("100"))}

    assert mismatched_days(source, {MONDAY: (2, Decimal("100.00"))}) == []


def test_same_row_count_with_another_amount_is_a_mismatch():
    source = {MONDAY: (2, Decimal(100)), TUESDAY: (1, Decimal(50))}
    warehouse = {MONDAY: (2, Decimal(100)), TUESDAY: (1, Decimal(51))}

    assert mismatched_days(source, warehouse) == [TUESDAY]


def test_day_that_exists_on_one_side_only_is_a_mismatch():
    source = {MONDAY: (1, Decimal(10))}
    warehouse = {TUESDAY: (1, Decimal(10))}

    assert mismatched_days(source, warehouse) == [MONDAY, TUESDAY]


def test_grand_total_adds_all_days():
    days = {MONDAY: (2, Decimal(100)), TUESDAY: (1, Decimal(50))}

    assert grand_total(days) == (3, Decimal(150))
