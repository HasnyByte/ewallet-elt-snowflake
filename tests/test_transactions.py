import random
from datetime import UTC, datetime, timedelta

from generator import config
from generator.transactions import TRANSACTION_COLUMNS, build_transactions, format_ref

NOW = datetime(2026, 12, 20, 12, tzinfo=UTC)
N = 20_000


def build_sample(seed: int = 3):
    rng = random.Random(seed)
    wallets = sorted(
        ((wallet_id, NOW - timedelta(days=rng.uniform(0, 400))) for wallet_id in range(1, 501)),
        key=lambda wallet: wallet[1],
    )
    merchants = [(merchant_id, "FOOD_BEVERAGE") for merchant_id in range(1, 51)]
    rows, counts = build_transactions(N, wallets, merchants, NOW, rng)
    return [dict(zip(TRANSACTION_COLUMNS, row, strict=True)) for row in rows], counts, wallets


def test_row_count_includes_refunds_and_double_submits():
    rows, counts, _ = build_sample()

    assert len(rows) == N + counts["refunded_payment"] + counts["double_submit"]


def test_timestamps_are_consistent():
    rows, _, wallets = build_sample()
    wallet_created = dict(wallets)
    window_start = NOW - timedelta(days=config.BACKFILL_DAYS)

    for row in rows:
        assert window_start <= row["created_at"] < NOW
        assert row["created_at"] <= row["updated_at"] <= NOW
        assert row["created_at"] >= wallet_created[row["wallet_id"]]


def test_each_type_has_the_right_counterpart():
    rows, _, _ = build_sample()

    for row in rows:
        if row["transaction_type"] in ("PAYMENT", "REFUND"):
            assert row["merchant_id"] is not None
            assert row["counterparty_wallet_id"] is None
        elif row["transaction_type"] == "TRANSFER":
            assert row["counterparty_wallet_id"] not in (None, row["wallet_id"])
            assert row["merchant_id"] is None
        else:
            assert row["transaction_type"] == "TOPUP"
            assert row["merchant_id"] is None


def test_every_refund_matches_a_refunded_payment():
    rows, counts, _ = build_sample()
    refunded = {
        (row["wallet_id"], row["merchant_id"], row["amount_idr"])
        for row in rows
        if row["status"] == "REFUNDED"
    }
    refunds = [row for row in rows if row["transaction_type"] == "REFUND"]

    assert len(refunds) == counts["refunded_payment"] > 0
    for refund in refunds:
        assert (refund["wallet_id"], refund["merchant_id"], refund["amount_idr"]) in refunded


def test_references_are_unique_and_follow_time_order():
    rows, _, _ = build_sample()
    refs = [row["transaction_ref"] for row in rows]

    assert len(set(refs)) == len(refs)
    assert [row["created_at"] for row in rows] == sorted(row["created_at"] for row in rows)


def test_deliberate_quality_problems_are_present():
    rows, counts, _ = build_sample()

    orphans = [row for row in rows if row["merchant_id"] is not None and row["merchant_id"] > 50]
    invalid_amounts = [row for row in rows if row["amount_idr"] <= 0]
    assert counts["orphan_merchant"] > 0
    assert len(orphans) >= counts["orphan_merchant"]
    assert counts["invalid_amount"] > 0
    assert len(invalid_amounts) >= counts["invalid_amount"]
    assert counts["double_submit"] > 0


def test_format_ref_uses_the_wib_date():
    late_evening_utc = datetime(2026, 12, 20, 17, 59, tzinfo=UTC)  # 00:59 WIB on Dec 21

    assert format_ref(late_evening_utc, 42) == "TRX-20261221-0000042"
