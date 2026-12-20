-- Source schema for the simulated e-wallet application database.
-- Idempotent: safe to run more than once (IF NOT EXISTS everywhere).

CREATE SCHEMA IF NOT EXISTS app;

CREATE TABLE IF NOT EXISTS app.users (
    user_id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name      TEXT        NOT NULL,
    email          TEXT        NOT NULL UNIQUE,
    phone_number   TEXT        NOT NULL,
    city           TEXT        NOT NULL,
    kyc_tier       TEXT        NOT NULL CHECK (kyc_tier IN ('BASIC', 'PREMIUM')),
    registered_at  TIMESTAMPTZ NOT NULL,
    updated_at     TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS app.merchants (
    merchant_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    merchant_name  TEXT        NOT NULL,
    category       TEXT        NOT NULL
                   CHECK (category IN ('FOOD_BEVERAGE', 'TRANSPORT', 'MOBILE_CREDIT', 'RETAIL')),
    city           TEXT        NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL,
    updated_at     TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS app.wallets (
    wallet_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id        BIGINT        NOT NULL UNIQUE REFERENCES app.users (user_id),
    balance_idr    NUMERIC(18, 2) NOT NULL DEFAULT 0,
    status         TEXT          NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'FROZEN')),
    created_at     TIMESTAMPTZ   NOT NULL,
    updated_at     TIMESTAMPTZ   NOT NULL
);

CREATE TABLE IF NOT EXISTS app.transactions (
    transaction_id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    transaction_ref         TEXT          NOT NULL UNIQUE,
    transaction_type        TEXT          NOT NULL
                            CHECK (transaction_type IN ('TOPUP', 'TRANSFER', 'PAYMENT', 'REFUND')),
    wallet_id               BIGINT        NOT NULL REFERENCES app.wallets (wallet_id),
    counterparty_wallet_id  BIGINT        REFERENCES app.wallets (wallet_id),
    merchant_id             BIGINT,       -- no foreign key on purpose: merchants live in another service
    amount_idr              NUMERIC(18, 2) NOT NULL,
    fee_idr                 NUMERIC(18, 2) NOT NULL DEFAULT 0,
    channel                 TEXT          NOT NULL CHECK (channel IN ('APP', 'QRIS', 'BANK_TRANSFER')),
    status                  TEXT          NOT NULL
                            CHECK (status IN ('PENDING', 'SUCCESS', 'FAILED', 'REFUNDED')),
    created_at              TIMESTAMPTZ   NOT NULL,
    updated_at              TIMESTAMPTZ   NOT NULL
);

-- Incremental extraction reads rows with updated_at > last watermark.
CREATE INDEX IF NOT EXISTS idx_users_updated_at        ON app.users (updated_at);
CREATE INDEX IF NOT EXISTS idx_merchants_updated_at    ON app.merchants (updated_at);
CREATE INDEX IF NOT EXISTS idx_wallets_updated_at      ON app.wallets (updated_at);
CREATE INDEX IF NOT EXISTS idx_transactions_updated_at ON app.transactions (updated_at);
-- The simulator looks up transactions that are still PENDING.
CREATE INDEX IF NOT EXISTS idx_transactions_status     ON app.transactions (status);
