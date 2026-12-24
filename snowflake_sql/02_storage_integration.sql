-- Let Snowflake read the landing files through an IAM role (no access keys).
-- Replace <AWS_ACCOUNT_ID> before running. Do not commit the real value.
-- Never use CREATE OR REPLACE here: it changes the external ID and breaks the AWS trust.

USE ROLE ACCOUNTADMIN;

CREATE STORAGE INTEGRATION IF NOT EXISTS EWALLET_S3
    TYPE = EXTERNAL_STAGE
    STORAGE_PROVIDER = 'S3'
    ENABLED = TRUE
    STORAGE_AWS_ROLE_ARN = 'arn:aws:iam::<AWS_ACCOUNT_ID>:role/ewallet-snowflake-loader'
    STORAGE_ALLOWED_LOCATIONS = ('s3://ewallet-elt-landing/landing/');

GRANT USAGE ON INTEGRATION EWALLET_S3 TO ROLE SYSADMIN;

-- Copy STORAGE_AWS_IAM_USER_ARN and STORAGE_AWS_EXTERNAL_ID into the role's trust policy.
DESC INTEGRATION EWALLET_S3;
