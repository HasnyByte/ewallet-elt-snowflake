-- Reconciliation results: does Snowflake hold the same transactions as the source?
-- Run once in Snowsight, after 07_audit.sql. Safe to rerun: nothing is dropped or replaced.

USE ROLE SYSADMIN;

CREATE TABLE IF NOT EXISTS EWALLET.AUDIT.RECONCILIATION (
    RUN_ID            VARCHAR       NOT NULL,  -- same value as in PIPELINE_RUNS
    STATUS            VARCHAR       NOT NULL,  -- MATCH or MISMATCH
    WATERMARK         TIMESTAMP_LTZ NOT NULL,  -- the source is extracted up to this moment
    SOURCE_ROWS       NUMBER(38, 0) NOT NULL,
    SOURCE_AMOUNT     NUMBER(38, 2) NOT NULL,
    WAREHOUSE_ROWS    NUMBER(38, 0) NOT NULL,
    WAREHOUSE_AMOUNT  NUMBER(38, 2) NOT NULL,
    EXCLUDED_ROWS     NUMBER(38, 0) NOT NULL,  -- invalid amounts and double submits
    MART_ROWS         NUMBER(38, 0) NOT NULL,  -- warehouse rows minus excluded rows
    IN_FLIGHT_ROWS    NUMBER(38, 0) NOT NULL,  -- changed after the watermark, not compared
    MISMATCHED_DAYS   NUMBER(38, 0) NOT NULL,
    CHECKED_AT        TIMESTAMP_LTZ NOT NULL
);

-- The check runs as the transformer, the role that can read the marts.
USE ROLE SECURITYADMIN;
GRANT SELECT, INSERT ON TABLE EWALLET.AUDIT.RECONCILIATION TO ROLE EWALLET_TRANSFORMER;

SHOW GRANTS ON TABLE EWALLET.AUDIT.RECONCILIATION;
