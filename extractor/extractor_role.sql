-- Read-only login role for the extractor (idempotent: safe to run again).
-- The password is passed in from .env:  psql -v extractor_password=...
-- Run as the database owner (SOURCE_DB_USER).

SELECT format('CREATE ROLE extractor_ro LOGIN PASSWORD %L', :'extractor_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'extractor_ro')
\gexec

-- Keep the password in sync with .env when the role already exists.
ALTER ROLE extractor_ro WITH LOGIN PASSWORD :'extractor_password';

-- Even if a write grant slips in later, every session starts read-only.
ALTER ROLE extractor_ro SET default_transaction_read_only = on;

GRANT CONNECT ON DATABASE :"DBNAME" TO extractor_ro;
GRANT USAGE ON SCHEMA app TO extractor_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA app TO extractor_ro;

-- Tables created later in schema app by this owner are readable too.
ALTER DEFAULT PRIVILEGES IN SCHEMA app GRANT SELECT ON TABLES TO extractor_ro;
