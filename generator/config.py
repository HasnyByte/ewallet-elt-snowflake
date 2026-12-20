"""Settings and reference data for the synthetic e-wallet generator."""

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
