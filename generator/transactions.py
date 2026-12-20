"""Build synthetic e-wallet transactions, including deliberate data quality problems.

Like entities.py, nothing here touches the database.
"""

import bisect
import random
from collections import Counter
from datetime import datetime, timedelta

from generator import config
from generator.entities import weighted_choice

# Column order of every row returned by build_transactions (matches the COPY statement).
TRANSACTION_COLUMNS = (
    "transaction_ref",
    "transaction_type",
    "wallet_id",
    "counterparty_wallet_id",
    "merchant_id",
    "amount_idr",
    "fee_idr",
    "channel",
    "status",
    "created_at",
    "updated_at",
)
CREATED_AT = TRANSACTION_COLUMNS.index("created_at")


def random_created_at(rng: random.Random, window_start: datetime, now: datetime) -> datetime | None:
    """Random moment in the backfill window, busier at lunch and in the evening (WIB clock).

    Returns None when the drawn moment falls outside the window; the caller simply draws again.
    """
    first_local_midnight = window_start.astimezone(config.LOCAL_TZ).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    day = rng.randrange(config.BACKFILL_DAYS + 1)
    hour = rng.choices(range(24), weights=config.HOUR_WEIGHTS, k=1)[0]
    moment = first_local_midnight + timedelta(days=day, hours=hour, seconds=rng.uniform(0, 3600))
    if not window_start <= moment < now:
        return None
    return moment


def resolve_status(
    created_at: datetime, channel: str, now: datetime, rng: random.Random
) -> tuple[str, datetime]:
    """Decide the final status and when it was set.

    Bank transfers take up to an hour to settle, so the most recent ones are still PENDING.
    """
    if channel == "BANK_TRANSFER":
        delay = timedelta(seconds=rng.uniform(60, 3600))
    else:
        delay = timedelta(seconds=rng.uniform(1, 120))
    resolved_at = created_at + delay
    if resolved_at > now:
        return "PENDING", created_at
    status = "FAILED" if rng.random() < config.FAILED_RATE else "SUCCESS"
    return status, resolved_at


def round_down(amount: int, step: int) -> int:
    return amount // step * step


def format_ref(created_at: datetime, number: int) -> str:
    """Public transaction reference, e.g. TRX-20261220-0000123 (date on the WIB clock)."""
    return f"TRX-{created_at.astimezone(config.LOCAL_TZ):%Y%m%d}-{number:07d}"


def draw_transaction(
    rng: random.Random,
    created_at: datetime,
    wallets: list[tuple[int, datetime]],
    eligible: int,
    merchants: list[tuple[int, str]],
    max_merchant_id: int,
    now: datetime,
    counts: Counter,
) -> list:
    """One transaction row (transaction_ref left empty) in TRANSACTION_COLUMNS order.

    Only the first `eligible` wallets may be used: the ones that existed at created_at.
    Shared by the backfill and the live simulator, so both follow the same rules.
    """
    tx_type = weighted_choice(rng, config.TRANSACTION_TYPE_WEIGHTS)
    channel = weighted_choice(rng, config.CHANNEL_WEIGHTS[tx_type])
    wallet_id = wallets[rng.randrange(eligible)][0]
    counterparty_wallet_id = None
    merchant_id = None
    fee_idr = 0

    if tx_type == "PAYMENT":
        merchant_id, category = rng.choice(merchants)
        low, high = config.PAYMENT_AMOUNT_RANGES[category]
        amount_idr = round_down(rng.randint(low, high), 500)
    elif tx_type == "TRANSFER":
        counterparty_wallet_id = wallet_id
        while counterparty_wallet_id == wallet_id:
            counterparty_wallet_id = wallets[rng.randrange(eligible)][0]
        amount_idr = round_down(rng.randint(*config.TRANSFER_AMOUNT_RANGE), 1_000)
    else:  # TOPUP
        amount_idr = rng.choice(config.TOPUP_AMOUNTS)
        if channel == "BANK_TRANSFER":
            fee_idr = config.TOPUP_BANK_FEE_IDR

    status, updated_at = resolve_status(created_at, channel, now, rng)

    # --- deliberate data quality problems -----------------------------------------
    if tx_type == "PAYMENT" and rng.random() < config.ORPHAN_MERCHANT_RATE:
        merchant_id = max_merchant_id + rng.randint(1, 500)
        counts["orphan_merchant"] += 1
    if rng.random() < config.INVALID_AMOUNT_RATE:
        amount_idr = rng.choice([0, -amount_idr])
        counts["invalid_amount"] += 1

    return [None, tx_type, wallet_id, counterparty_wallet_id, merchant_id,
            amount_idr, fee_idr, channel, status, created_at, updated_at]  # fmt: skip


def build_transactions(
    n: int,
    wallets: list[tuple[int, datetime]],
    merchants: list[tuple[int, str]],
    now: datetime,
    rng: random.Random,
) -> tuple[list[tuple], Counter]:
    """Return (rows, quality_counts) for the backfill window.

    wallets:   (wallet_id, created_at) sorted by created_at
    merchants: (merchant_id, category)
    Refunds and double submits are added on top of n, so the final row count is slightly
    higher than n.
    """
    window_start = now - timedelta(days=config.BACKFILL_DAYS)
    wallet_created = [created_at for _wallet_id, created_at in wallets]
    max_merchant_id = max(merchant_id for merchant_id, _category in merchants)
    counts: Counter = Counter()
    rows: list[list] = []

    while counts["base"] < n:
        created_at = random_created_at(rng, window_start, now)
        if created_at is None:
            continue
        eligible = bisect.bisect_right(wallet_created, created_at)  # wallets that exist by now
        if eligible < 2:
            continue
        counts["base"] += 1

        row = draw_transaction(
            rng, created_at, wallets, eligible, merchants, max_merchant_id, now, counts
        )
        rows.append(row)
        tx_type, wallet_id, merchant_id, amount_idr = row[1], row[2], row[4], row[5]
        status, updated_at = row[8], row[10]

        if tx_type == "PAYMENT" and status == "SUCCESS":
            if rng.random() < config.DOUBLE_SUBMIT_RATE:
                lag = timedelta(seconds=rng.uniform(1, 3))
                duplicate = row.copy()
                duplicate[9], duplicate[10] = created_at + lag, updated_at + lag
                rows.append(duplicate)
                counts["double_submit"] += 1
            elif rng.random() < config.REFUND_RATE:
                refund_at = updated_at + timedelta(hours=rng.uniform(1, 72))
                refund_done = refund_at + timedelta(seconds=rng.uniform(1, 120))
                if refund_done < now:
                    # The original payment changes long after it was created: a "late update".
                    row[8], row[10] = "REFUNDED", refund_at
                    rows.append([None, "REFUND", wallet_id, None, merchant_id, amount_idr,
                                 0, "APP", "SUCCESS", refund_at, refund_done])  # fmt: skip
                    counts["refunded_payment"] += 1

    rows.sort(key=lambda r: r[CREATED_AT])
    for i, row in enumerate(rows, start=1):
        row[0] = format_ref(row[CREATED_AT], i)
    counts["pending"] = sum(1 for row in rows if row[8] == "PENDING")
    return [tuple(row) for row in rows], counts
