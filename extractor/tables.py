"""Which source tables are extracted, and the Parquet type of every column.

The schema is explicit on purpose: guessing types from the data could turn an
all-NULL column or a money amount into a different type from one file to the next.
"""

import pyarrow as pa

MONEY = pa.decimal128(18, 2)  # same as NUMERIC(18, 2) in Postgres, never float
TIMESTAMP = pa.timestamp("us", tz="UTC")

TABLES: dict[str, pa.Schema] = {
    "users": pa.schema(
        {
            "user_id": pa.int64(),
            "full_name": pa.string(),
            "email": pa.string(),
            "phone_number": pa.string(),
            "city": pa.string(),
            "kyc_tier": pa.string(),
            "registered_at": TIMESTAMP,
            "updated_at": TIMESTAMP,
        }
    ),
    "merchants": pa.schema(
        {
            "merchant_id": pa.int64(),
            "merchant_name": pa.string(),
            "category": pa.string(),
            "city": pa.string(),
            "created_at": TIMESTAMP,
            "updated_at": TIMESTAMP,
        }
    ),
    "wallets": pa.schema(
        {
            "wallet_id": pa.int64(),
            "user_id": pa.int64(),
            "balance_idr": MONEY,
            "status": pa.string(),
            "created_at": TIMESTAMP,
            "updated_at": TIMESTAMP,
        }
    ),
    "transactions": pa.schema(
        {
            "transaction_id": pa.int64(),
            "transaction_ref": pa.string(),
            "transaction_type": pa.string(),
            "wallet_id": pa.int64(),
            "counterparty_wallet_id": pa.int64(),
            "merchant_id": pa.int64(),
            "amount_idr": MONEY,
            "fee_idr": MONEY,
            "channel": pa.string(),
            "status": pa.string(),
            "created_at": TIMESTAMP,
            "updated_at": TIMESTAMP,
        }
    ),
}
