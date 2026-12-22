"""One-time backfill: fill the source database with synthetic history.

Usage (from the repository root):
    uv run python -m generator.backfill           # refuses to run if data already exists
    uv run python -m generator.backfill --reset   # wipes all source tables, then regenerates
"""

import argparse
import random
import sys
import time
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime, timedelta

import psycopg
from faker import Faker

from common.source_db import connect
from generator import config
from generator.entities import build_merchants, build_users, build_wallets
from generator.transactions import TRANSACTION_COLUMNS, build_transactions

# Child tables first, so TRUNCATE never trips over foreign keys.
SOURCE_TABLES = ("app.transactions", "app.wallets", "app.merchants", "app.users")


def copy_rows(cur: psycopg.Cursor, table: str, columns: Sequence[str], rows: Iterable) -> None:
    """Bulk insert with Postgres COPY: much faster than one INSERT per row."""
    with cur.copy(f"COPY {table} ({', '.join(columns)}) FROM STDIN") as copy:
        for row in rows:
            copy.write_row(row)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Backfill the e-wallet source database.")
    parser.add_argument("--reset", action="store_true", help="truncate all source tables first")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    rng = random.Random(config.SEED)
    fake = Faker("id_ID")
    fake.seed_instance(config.SEED)

    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    window_start = now - timedelta(days=config.BACKFILL_DAYS)
    started = time.perf_counter()

    with connect() as conn, conn.cursor() as cur:
        existing = cur.execute("SELECT count(*) FROM app.users").fetchone()[0]
        if existing and not args.reset:
            sys.exit(
                f"ERROR: app.users already has {existing:,} rows. "
                "Run again with --reset to wipe and regenerate."
            )
        if args.reset:
            cur.execute(f"TRUNCATE {', '.join(SOURCE_TABLES)} RESTART IDENTITY")
            print("Reset: all source tables truncated.")

        users = build_users(config.NUM_USERS, now, rng, fake)
        copy_rows(
            cur,
            "app.users",
            (
                "full_name",
                "email",
                "phone_number",
                "city",
                "kyc_tier",
                "registered_at",
                "updated_at",
            ),
            users,
        )
        print(f"Inserted {len(users):,} users")

        merchants = build_merchants(config.NUM_MERCHANTS, window_start, rng, fake)
        copy_rows(
            cur,
            "app.merchants",
            ("merchant_name", "category", "city", "created_at", "updated_at"),
            merchants,
        )
        print(f"Inserted {len(merchants):,} merchants")

        # Wallets need the user_id values that Postgres just generated.
        user_keys = cur.execute(
            "SELECT user_id, registered_at FROM app.users ORDER BY user_id"
        ).fetchall()
        wallets = build_wallets(user_keys, rng)
        copy_rows(
            cur,
            "app.wallets",
            ("user_id", "balance_idr", "status", "created_at", "updated_at"),
            wallets,
        )
        print(f"Inserted {len(wallets):,} wallets")

        # Transactions need wallet and merchant ids; wallets sorted by creation time.
        wallet_keys = cur.execute(
            "SELECT wallet_id, created_at FROM app.wallets ORDER BY created_at, wallet_id"
        ).fetchall()
        merchant_keys = cur.execute(
            "SELECT merchant_id, category FROM app.merchants ORDER BY merchant_id"
        ).fetchall()
        transactions, quality = build_transactions(
            config.NUM_TRANSACTIONS, wallet_keys, merchant_keys, now, rng
        )
        copy_rows(cur, "app.transactions", TRANSACTION_COLUMNS, transactions)
        print(f"Inserted {len(transactions):,} transactions")
        print(
            "  of which: "
            f"{quality['refunded_payment']:,} refunds, "
            f"{quality['pending']:,} pending, "
            f"{quality['double_submit']:,} double submits, "
            f"{quality['orphan_merchant']:,} orphan merchants, "
            f"{quality['invalid_amount']:,} invalid amounts"
        )
    # Leaving the `with connect()` block commits everything at once (all or nothing).

    print(f"Backfill finished in {time.perf_counter() - started:.1f}s")


if __name__ == "__main__":
    main()
