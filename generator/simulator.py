"""Simulate live app activity on the source database, forever (or once with --once).

Every SIMULATOR_INTERVAL_SECONDS one "tick" runs in a single database transaction:
  1. a few new users sign up (each gets a wallet),
  2. new transactions arrive (more at lunch and in the evening, WIB clock),
  3. PENDING transactions older than a few minutes are settled,
  4. a few recent payments are refunded (a late update to an older row),
  5. a few users move city or upgrade their KYC tier (history for SCD2 later).

Usage (from the repository root):
    uv run python -m generator.simulator --once   # one tick, then exit
    uv run python -m generator.simulator          # tick every SIMULATOR_INTERVAL_SECONDS
"""

import argparse
import bisect
import os
import random
import signal
import statistics
import threading
from collections import Counter
from datetime import UTC, datetime, timedelta

import psycopg
from dotenv import load_dotenv
from faker import Faker

from common.source_db import connect
from generator import config
from generator.entities import weighted_choice
from generator.transactions import TRANSACTION_COLUMNS, draw_transaction, format_ref

INSERT_TRANSACTION_SQL = (
    f"INSERT INTO app.transactions (transaction_id, {', '.join(TRANSACTION_COLUMNS)}) "
    f"OVERRIDING SYSTEM VALUE VALUES ({', '.join(['%s'] * (len(TRANSACTION_COLUMNS) + 1))})"
)
NEXT_IDS_SQL = (
    "SELECT nextval(pg_get_serial_sequence('app.transactions', 'transaction_id')) "
    "FROM generate_series(1, %s)"
)

stop_requested = threading.Event()


def handle_stop_signal(signum: int, _frame: object) -> None:
    """`docker compose stop` sends SIGTERM: finish the current tick, then exit cleanly."""
    print(f"Received signal {signum}, stopping after the current tick.", flush=True)
    stop_requested.set()


def expected_count(per_hour: float, interval_seconds: int, now: datetime) -> float:
    """Average number of new transactions for one tick, scaled by the WIB hour of day."""
    local_hour = now.astimezone(config.LOCAL_TZ).hour
    hour_factor = config.HOUR_WEIGHTS[local_hour] / statistics.mean(config.HOUR_WEIGHTS)
    return per_hour * interval_seconds / 3600 * hour_factor


def sample_count(rng: random.Random, expected: float) -> int:
    """Turn an average like 2.4 into a whole number that varies naturally (2, 3, 1, ...)."""
    return max(0, round(rng.gauss(expected, expected**0.5))) if expected > 0 else 0


def add_new_users(cur: psycopg.Cursor, rng: random.Random, fake: Faker, now: datetime) -> int:
    added = 0
    for _ in range(sample_count(rng, 0.5)):
        email = f"{fake.user_name()}.{rng.randrange(10**8):08d}@{fake.free_email_domain()}"
        row = cur.execute(
            "INSERT INTO app.users (full_name, email, phone_number, city, kyc_tier, "
            "registered_at, updated_at) VALUES (%s, %s, %s, %s, 'BASIC', %s, %s) "
            "ON CONFLICT (email) DO NOTHING RETURNING user_id",
            (
                fake.name(),
                email,
                f"+628{rng.randint(10**8, 10**10 - 1)}",
                weighted_choice(rng, config.CITY_WEIGHTS),
                now,
                now,
            ),
        ).fetchone()
        if row:
            cur.execute(
                "INSERT INTO app.wallets (user_id, balance_idr, status, created_at, updated_at) "
                "VALUES (%s, 0, 'ACTIVE', %s, %s)",
                (row[0], now, now),
            )
            added += 1
    return added


def add_new_transactions(
    cur: psycopg.Cursor, rng: random.Random, now: datetime, n: int, interval_seconds: int
) -> Counter:
    counts: Counter = Counter()
    if n == 0:
        return counts
    wallets = cur.execute(
        "SELECT wallet_id, created_at FROM app.wallets WHERE status = 'ACTIVE' "
        "ORDER BY created_at, wallet_id"
    ).fetchall()
    merchants = cur.execute(
        "SELECT merchant_id, category FROM app.merchants ORDER BY merchant_id"
    ).fetchall()
    if len(wallets) < 2 or not merchants:
        print("No wallets or merchants yet: run the backfill first.", flush=True)
        return counts
    wallet_created = [created_at for _wallet_id, created_at in wallets]
    max_merchant_id = max(merchant_id for merchant_id, _category in merchants)

    # Reserve ids first so transaction_ref uses the same numbering as the backfill.
    new_ids = [row[0] for row in cur.execute(NEXT_IDS_SQL, (n,)).fetchall()]
    rows = []
    for transaction_id in new_ids:
        created_at = now - timedelta(seconds=rng.uniform(0, interval_seconds))
        eligible = bisect.bisect_right(wallet_created, created_at)
        if eligible < 2:
            continue
        row = draw_transaction(
            rng, created_at, wallets, eligible, merchants, max_merchant_id, now, counts
        )
        row[0] = format_ref(created_at, transaction_id)
        rows.append((transaction_id, *row))
        counts[row[8]] += 1  # count by status
    cur.executemany(INSERT_TRANSACTION_SQL, rows)
    counts["inserted"] = len(rows)
    return counts


def settle_pending(cur: psycopg.Cursor, now: datetime) -> int:
    """Bank transfers settle after a few minutes: most succeed, some fail."""
    cur.execute(
        "UPDATE app.transactions "
        "SET status = CASE WHEN random() < %s THEN 'FAILED' ELSE 'SUCCESS' END, updated_at = %s "
        "WHERE status = 'PENDING' AND created_at < %s",
        (config.FAILED_RATE, now, now - timedelta(minutes=10)),
    )
    return cur.rowcount


def refund_payments(cur: psycopg.Cursor, rng: random.Random, now: datetime, n: int) -> int:
    """Refund successful payments from 1-72 hours ago and record a REFUND transaction."""
    if n == 0:
        return 0
    refunded = cur.execute(
        "UPDATE app.transactions SET status = 'REFUNDED', updated_at = %s "
        "WHERE transaction_id IN ("
        "  SELECT transaction_id FROM app.transactions"
        "  WHERE transaction_type = 'PAYMENT' AND status = 'SUCCESS'"
        "    AND created_at BETWEEN %s AND %s"
        "  ORDER BY random() LIMIT %s"
        ") RETURNING wallet_id, merchant_id, amount_idr",
        (now, now - timedelta(hours=72), now - timedelta(hours=1), n),
    ).fetchall()
    if not refunded:
        return 0
    new_ids = [row[0] for row in cur.execute(NEXT_IDS_SQL, (len(refunded),)).fetchall()]
    rows = [
        (
            transaction_id,
            format_ref(now, transaction_id),
            "REFUND",
            wallet_id,
            None,
            merchant_id,
            amount_idr,
            0,
            "APP",
            "SUCCESS",
            now,
            now,
        )  # fmt: skip
        for transaction_id, (wallet_id, merchant_id, amount_idr) in zip(
            new_ids, refunded, strict=True
        )
    ]
    cur.executemany(INSERT_TRANSACTION_SQL, rows)
    return len(rows)


def change_user_profiles(cur: psycopg.Cursor, rng: random.Random, now: datetime) -> int:
    """A few users move city or upgrade to PREMIUM: slowly changing attributes."""
    changed = 0
    for _ in range(sample_count(rng, 0.3)):
        cur.execute(
            "UPDATE app.users SET city = %s, updated_at = %s WHERE user_id = "
            "(SELECT user_id FROM app.users ORDER BY random() LIMIT 1)",
            (weighted_choice(rng, config.CITY_WEIGHTS), now),
        )
        changed += cur.rowcount
    for _ in range(sample_count(rng, 0.2)):
        cur.execute(
            "UPDATE app.users SET kyc_tier = 'PREMIUM', updated_at = %s WHERE user_id = "
            "(SELECT user_id FROM app.users WHERE kyc_tier = 'BASIC' ORDER BY random() LIMIT 1)",
            (now,),
        )
        changed += cur.rowcount
    return changed


def run_tick(
    conn: psycopg.Connection, rng: random.Random, fake: Faker, per_hour: float, interval: int
) -> str:
    now = datetime.now(UTC)
    n_transactions = sample_count(rng, expected_count(per_hour, interval, now))
    n_refunds = sample_count(rng, n_transactions * 0.57 * config.REFUND_RATE)
    with conn.transaction(), conn.cursor() as cur:  # one tick = all or nothing
        new_users = add_new_users(cur, rng, fake, now)
        tx_counts = add_new_transactions(cur, rng, now, n_transactions, interval)
        settled = settle_pending(cur, now)
        refunds = refund_payments(cur, rng, now, n_refunds)
        profile_changes = change_user_profiles(cur, rng, now)
    local_time = now.astimezone(config.LOCAL_TZ).strftime("%Y-%m-%d %H:%M:%S %Z")
    return (
        f"{local_time} tick: +{tx_counts['inserted']} transactions "
        f"({tx_counts['PENDING']} pending), +{new_users} users, {settled} settled, "
        f"{refunds} refunds, {profile_changes} profile changes"
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Simulate live e-wallet app activity.")
    parser.add_argument("--once", action="store_true", help="run a single tick and exit")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    load_dotenv()
    interval = int(os.getenv("SIMULATOR_INTERVAL_SECONDS", "300"))
    per_hour = float(os.getenv("SIMULATOR_TRANSACTIONS_PER_HOUR", "350"))
    # No fixed seed: live activity should differ every run.
    rng = random.Random()
    fake = Faker("id_ID")
    signal.signal(signal.SIGTERM, handle_stop_signal)
    signal.signal(signal.SIGINT, handle_stop_signal)
    print(f"Simulator started: every {interval}s, ~{per_hour:.0f} transactions/hour", flush=True)

    while not stop_requested.is_set():
        try:
            with connect() as conn:
                print(run_tick(conn, rng, fake, per_hour, interval), flush=True)
        except psycopg.OperationalError as exc:
            # Database restarting or unreachable: log it and try again next tick.
            print(f"WARNING: tick skipped, database unavailable: {exc}", flush=True)
        if args.once:
            break
        stop_requested.wait(interval)
    print("Simulator stopped.", flush=True)


if __name__ == "__main__":
    main()
