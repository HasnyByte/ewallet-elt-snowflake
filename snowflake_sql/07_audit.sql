-- Audit schema: one row for every pipeline run, written by the last Airflow task.
-- Run once in Snowsight. Safe to rerun: nothing is dropped or replaced.

USE ROLE SYSADMIN;
CREATE SCHEMA IF NOT EXISTS EWALLET.AUDIT;

-- Append-only. A run that is cleared and rerun adds a second row; the newest one counts.
CREATE TABLE IF NOT EXISTS EWALLET.AUDIT.PIPELINE_RUNS (
    RUN_ID       VARCHAR       NOT NULL,
    RUN_TYPE     VARCHAR       NOT NULL,  -- scheduled or manual
    STATUS       VARCHAR       NOT NULL,  -- SUCCESS or FAILED
    FAILED_TASK  VARCHAR,                 -- empty when the run succeeded
    ROWS_LOADED  NUMBER(38, 0) NOT NULL,  -- rows added to the RAW tables by this run
    STARTED_AT   TIMESTAMP_LTZ NOT NULL,
    FINISHED_AT  TIMESTAMP_LTZ NOT NULL
);

-- The loader writes the rows, dbt and the dashboard export read them.
USE ROLE SECURITYADMIN;
GRANT USAGE ON SCHEMA EWALLET.AUDIT TO ROLE EWALLET_LOADER;
GRANT SELECT, INSERT ON TABLE EWALLET.AUDIT.PIPELINE_RUNS TO ROLE EWALLET_LOADER;
GRANT USAGE ON SCHEMA EWALLET.AUDIT TO ROLE EWALLET_TRANSFORMER;
GRANT SELECT ON TABLE EWALLET.AUDIT.PIPELINE_RUNS TO ROLE EWALLET_TRANSFORMER;

SHOW GRANTS ON TABLE EWALLET.AUDIT.PIPELINE_RUNS;
