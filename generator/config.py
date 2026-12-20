"""Settings and reference data for the synthetic e-wallet generator."""

from datetime import timedelta, timezone

SEED = 42

NUM_USERS = 20_000
NUM_MERCHANTS = 2_000

# Transactions are generated for this many days before "now" (used from S2b-2).
BACKFILL_DAYS = 90

# Users registered up to this many days before "now"; merchants opened before the backfill window.
USER_HISTORY_DAYS = 730
MERCHANT_HISTORY_DAYS = 1095

# Relative weights (not percentages): Jakarta gets ~3x more users than Surabaya.
CITY_WEIGHTS = {
    "Jakarta": 30,
    "Surabaya": 10,
    "Bandung": 9,
    "Tangerang": 8,
    "Bekasi": 8,
    "Medan": 7,
    "Depok": 6,
    "Semarang": 6,
    "Makassar": 5,
    "Palembang": 5,
    "Yogyakarta": 4,
    "Denpasar": 4,
}

KYC_TIER_WEIGHTS = {"BASIC": 70, "PREMIUM": 30}

WALLET_STATUS_WEIGHTS = {"ACTIVE": 99, "FROZEN": 1}

MERCHANT_CATEGORY_WEIGHTS = {
    "FOOD_BEVERAGE": 45,
    "RETAIL": 25,
    "TRANSPORT": 15,
    "MOBILE_CREDIT": 15,
}

# "{}" is replaced with a random Indonesian last name, e.g. "Kopi Santoso".
MERCHANT_NAME_PATTERNS = {
    "FOOD_BEVERAGE": ["Warung {}", "Kopi {}", "Bakso {}", "Kedai {}", "Ayam Geprek {}"],
    "RETAIL": ["Toko {}", "{} Mart", "{} Fashion", "Apotek {}"],
    "TRANSPORT": ["{} Ojek", "{} Travel", "Parkir {}", "{} Shuttle"],
    "MOBILE_CREDIT": ["{} Cell", "{} Pulsa", "{} Phone"],
}

# --- Transactions (S2b-2) ---------------------------------------------------

NUM_TRANSACTIONS = 500_000

# Refunds are not drawn here: they are created later from successful payments.
TRANSACTION_TYPE_WEIGHTS = {"PAYMENT": 57, "TRANSFER": 25, "TOPUP": 18}

CHANNEL_WEIGHTS = {
    "PAYMENT": {"QRIS": 60, "APP": 40},
    "TRANSFER": {"APP": 85, "BANK_TRANSFER": 15},
    "TOPUP": {"BANK_TRANSFER": 70, "APP": 30},
}

# Payment amount range in IDR per merchant category.
PAYMENT_AMOUNT_RANGES = {
    "FOOD_BEVERAGE": (10_000, 150_000),
    "TRANSPORT": (8_000, 100_000),
    "MOBILE_CREDIT": (10_000, 200_000),
    "RETAIL": (20_000, 1_000_000),
}
TRANSFER_AMOUNT_RANGE = (10_000, 2_000_000)
TOPUP_AMOUNTS = [50_000, 100_000, 200_000, 300_000, 500_000, 1_000_000]
TOPUP_BANK_FEE_IDR = 1_000

# Indonesia Western Time (UTC+7, no daylight saving). Activity follows local clock hours.
LOCAL_TZ = timezone(timedelta(hours=7), "WIB")

# Activity per local hour (00-23 WIB): quiet at night, peaks at lunch and in the evening.
HOUR_WEIGHTS = [1, 1, 1, 1, 1, 2, 4, 6, 7, 7, 8, 10, 11, 9, 8, 8, 8, 9, 11, 12, 11, 8, 5, 2]

FAILED_RATE = 0.05
REFUND_RATE = 0.02  # share of successful payments refunded 1-72 hours later

# Deliberate data quality problems for the pipeline to detect later.
ORPHAN_MERCHANT_RATE = 0.0005  # payment points to a merchant_id that does not exist
INVALID_AMOUNT_RATE = 0.0002  # amount is 0 or negative (application bug)
DOUBLE_SUBMIT_RATE = 0.001  # same payment sent twice within seconds (double tap)
