import random
from datetime import datetime

from generator import config
from generator.simulator import expected_count, sample_count


def wib(hour: int) -> datetime:
    return datetime(2026, 12, 21, hour, 30, tzinfo=config.LOCAL_TZ)


def test_evening_is_busier_than_night():
    evening = expected_count(per_hour=350, interval_seconds=300, now=wib(19))
    night = expected_count(per_hour=350, interval_seconds=300, now=wib(3))

    assert evening > night * 5


def test_average_over_a_day_matches_the_hourly_rate():
    hourly = [expected_count(per_hour=350, interval_seconds=3600, now=wib(h)) for h in range(24)]

    assert abs(sum(hourly) / 24 - 350) < 1e-6


def test_sample_count_is_never_negative_and_centers_on_expected():
    rng = random.Random(0)
    draws = [sample_count(rng, 4.0) for _ in range(5_000)]

    assert sample_count(rng, 0) == 0
    assert min(draws) >= 0
    assert 3.6 < sum(draws) / len(draws) < 4.4
