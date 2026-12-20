"""Build synthetic users, merchants and wallets as plain tuples.

These functions never touch the database, so they are fast and easy to unit test.
The same seed always produces the same rows (reproducible data).
"""

import random
from datetime import datetime, timedelta

from faker import Faker

from generator import config


def weighted_choice(rng: random.Random, weights: dict[str, int]) -> str:
    """Pick one key from a {value: weight} mapping."""
    return rng.choices(list(weights), weights=list(weights.values()), k=1)[0]


def random_timestamp(rng: random.Random, start: datetime, end: datetime) -> datetime:
    """Return a random moment between start and end."""
    return start + timedelta(seconds=rng.uniform(0, (end - start).total_seconds()))


def build_users(n: int, now: datetime, rng: random.Random, fake: Faker) -> list[tuple]:
    """Rows for app.users: (full_name, email, phone_number, city, kyc_tier,
    registered_at, updated_at)."""
    start = now - timedelta(days=config.USER_HISTORY_DAYS)
    rows = []
    for i in range(1, n + 1):
        registered_at = random_timestamp(rng, start, now)
        # The running number i keeps every email unique.
        email = f"{fake.user_name()}{i}@{fake.free_email_domain()}"
        phone_number = f"+628{rng.randint(10**8, 10**10 - 1)}"
        rows.append(
            (
                fake.name(),
                email,
                phone_number,
                weighted_choice(rng, config.CITY_WEIGHTS),
                weighted_choice(rng, config.KYC_TIER_WEIGHTS),
                registered_at,
                registered_at,
            )
        )
    return rows


def build_merchants(
    n: int, opened_before: datetime, rng: random.Random, fake: Faker
) -> list[tuple]:
    """Rows for app.merchants: (merchant_name, category, city, created_at, updated_at).

    Every merchant opens before `opened_before`, so payments can go to any merchant.
    """
    start = opened_before - timedelta(days=config.MERCHANT_HISTORY_DAYS)
    rows = []
    for _ in range(n):
        category = weighted_choice(rng, config.MERCHANT_CATEGORY_WEIGHTS)
        name = rng.choice(config.MERCHANT_NAME_PATTERNS[category]).format(fake.last_name())
        created_at = random_timestamp(rng, start, opened_before)
        rows.append(
            (name, category, weighted_choice(rng, config.CITY_WEIGHTS), created_at, created_at)
        )
    return rows


def build_wallets(users: list[tuple[int, datetime]], rng: random.Random) -> list[tuple]:
    """Rows for app.wallets, one per (user_id, registered_at):
    (user_id, balance_idr, status, created_at, updated_at)."""
    rows = []
    for user_id, registered_at in users:
        balance_idr = rng.randint(0, 5_000) * 1_000  # 0 to 5,000,000 IDR in steps of 1,000
        status = weighted_choice(rng, config.WALLET_STATUS_WEIGHTS)
        rows.append((user_id, balance_idr, status, registered_at, registered_at))
    return rows
