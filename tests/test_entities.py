import random
from datetime import UTC, datetime, timedelta

from faker import Faker

from generator import config
from generator.entities import build_merchants, build_users, build_wallets

NOW = datetime(2026, 12, 20, tzinfo=UTC)


def make_generators(seed: int = 1) -> tuple[random.Random, Faker]:
    fake = Faker("id_ID")
    fake.seed_instance(seed)
    return random.Random(seed), fake


def test_users_have_unique_emails_and_valid_values():
    rng, fake = make_generators()
    users = build_users(500, NOW, rng, fake)

    assert len(users) == 500
    assert len({user[1] for user in users}) == 500  # email is unique
    for _name, _email, phone, city, kyc_tier, registered_at, updated_at in users:
        assert phone.startswith("+628")
        assert city in config.CITY_WEIGHTS
        assert kyc_tier in config.KYC_TIER_WEIGHTS
        assert registered_at <= NOW
        assert updated_at == registered_at


def test_merchants_open_before_backfill_window():
    rng, fake = make_generators()
    window_start = NOW - timedelta(days=config.BACKFILL_DAYS)
    merchants = build_merchants(200, window_start, rng, fake)

    for name, category, city, created_at, _updated_at in merchants:
        assert name
        assert category in config.MERCHANT_CATEGORY_WEIGHTS
        assert city in config.CITY_WEIGHTS
        assert created_at <= window_start


def test_one_wallet_per_user_created_at_registration():
    rng, _fake = make_generators()
    users = [(1, NOW - timedelta(days=10)), (2, NOW - timedelta(days=5))]
    wallets = build_wallets(users, rng)

    assert [wallet[0] for wallet in wallets] == [1, 2]
    for (_user_id, registered_at), wallet in zip(users, wallets, strict=True):
        assert wallet[3] == registered_at
        assert 0 <= wallet[1] <= 5_000_000


def test_same_seed_gives_same_data():
    first = build_users(50, NOW, *make_generators(seed=7))
    second = build_users(50, NOW, *make_generators(seed=7))

    assert first == second
