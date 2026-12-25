-- RAW tables: append-only copies of the Parquet files, one column per file column.
-- A row that changed in the source appears once per version. dbt picks the latest.

-- Show and store times in UTC everywhere (the account default is Los Angeles).
USE ROLE ACCOUNTADMIN;
ALTER ACCOUNT SET TIMEZONE = 'UTC';

USE ROLE SYSADMIN;
USE SCHEMA EWALLET.RAW;

-- Keys and updated_at are NOT NULL: COPY fills a missing column with NULL,
-- so a renamed source column must fail the load instead of passing silently.

CREATE TABLE IF NOT EXISTS USERS (
    USER_ID       NUMBER(38, 0) NOT NULL,
    FULL_NAME     VARCHAR,
    EMAIL         VARCHAR,
    PHONE_NUMBER  VARCHAR,
    CITY          VARCHAR,
    KYC_TIER      VARCHAR,
    REGISTERED_AT TIMESTAMP_LTZ,
    UPDATED_AT    TIMESTAMP_LTZ NOT NULL,
    _SOURCE_FILE  VARCHAR       NOT NULL,
    _LOADED_AT    TIMESTAMP_LTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS MERCHANTS (
    MERCHANT_ID   NUMBER(38, 0) NOT NULL,
    MERCHANT_NAME VARCHAR,
    CATEGORY      VARCHAR,
    CITY          VARCHAR,
    CREATED_AT    TIMESTAMP_LTZ,
    UPDATED_AT    TIMESTAMP_LTZ NOT NULL,
    _SOURCE_FILE  VARCHAR       NOT NULL,
    _LOADED_AT    TIMESTAMP_LTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS WALLETS (
    WALLET_ID     NUMBER(38, 0) NOT NULL,
    USER_ID       NUMBER(38, 0),
    BALANCE_IDR   NUMBER(18, 2),
    STATUS        VARCHAR,
    CREATED_AT    TIMESTAMP_LTZ,
    UPDATED_AT    TIMESTAMP_LTZ NOT NULL,
    _SOURCE_FILE  VARCHAR       NOT NULL,
    _LOADED_AT    TIMESTAMP_LTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS TRANSACTIONS (
    TRANSACTION_ID         NUMBER(38, 0) NOT NULL,
    TRANSACTION_REF        VARCHAR,
    TRANSACTION_TYPE       VARCHAR,
    WALLET_ID              NUMBER(38, 0),
    COUNTERPARTY_WALLET_ID NUMBER(38, 0),
    MERCHANT_ID            NUMBER(38, 0),
    AMOUNT_IDR             NUMBER(18, 2),
    FEE_IDR                NUMBER(18, 2),
    CHANNEL                VARCHAR,
    STATUS                 VARCHAR,
    CREATED_AT             TIMESTAMP_LTZ,
    UPDATED_AT             TIMESTAMP_LTZ NOT NULL,
    _SOURCE_FILE           VARCHAR       NOT NULL,
    _LOADED_AT             TIMESTAMP_LTZ NOT NULL
);

SHOW TABLES IN SCHEMA EWALLET.RAW;
