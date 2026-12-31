# E-Wallet Transactions ELT Pipeline

[![CI](https://github.com/HasnyByte/ewallet-elt-snowflake/actions/workflows/ci.yml/badge.svg)](https://github.com/HasnyByte/ewallet-elt-snowflake/actions/workflows/ci.yml)

An hourly pipeline that moves e-wallet transactions from Postgres to Snowflake through Amazon S3,
models them with dbt, and proves after every run that no transaction and no rupiah went missing.

**[Live dashboard](https://ewallet-elt.streamlit.app)** ·
**[dbt documentation and lineage](https://hasnybyte.github.io/ewallet-elt-snowflake/)** ·
**[Runbook](docs/runbook.md)**

![E-wallet operations dashboard](docs/images/dashboard.png)

> All data is synthetic. No real customers, merchants or payments are involved. This is a portfolio
> project that runs on one laptop, not a production system.

## Contents

- [What it does](#what-it-does)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [How one run works](#how-one-run-works)
- [Data model](#data-model)
- [Data quality](#data-quality)
- [Reliability](#reliability)
- [Security and privacy](#security-and-privacy)
- [Design decisions](#design-decisions)
- [Known limits](#known-limits)
- [Run it yourself](#run-it-yourself)
- [Repository structure](#repository-structure)

## What it does

An e-wallet company needs to answer two kinds of questions: *how is the business doing* and *can we
trust the numbers*. This project covers both.

| | On 31 December 2026 |
|---|---|
| Transactions in the source | 539,081 |
| Transactions in Snowflake | 539,081, with the same total amount |
| Left out of reports by the quality rules | 390 |
| Users, and versions of their profile | 20,803 users, 21,456 versions |
| Checks | 44 unit tests, 44 dbt data tests, 1 reconciliation per run |
| Duration of a normal run | About 2 minutes |

## Architecture

![Architecture](docs/images/architecture.png)

The source is a Postgres database in Docker. A simulator keeps adding payments, transfers, top-ups
and refunds, and changes the status of older ones, the way a real app would. The pipeline does not
control the simulator. It only sees the database.

This is ELT: the data lands in Snowflake unchanged, and every business rule lives in dbt.

## Tech stack

| Tool | Role | Why this one |
|---|---|---|
| PostgreSQL 17 | Source database | A common database for transactional apps |
| Python 3.12 | Extract, load, checks | Full control over watermarks, manifests and error messages |
| Amazon S3 | Landing zone, Parquet files | Cheap, permanent copy. Snowflake can be rebuilt from it at any time |
| Snowflake | Warehouse | Separate compute, roles per job, masking policies |
| dbt Core | Transformations and tests | SQL models with tests, lineage and documentation in one place |
| Apache Airflow 3 | Orchestration | Schedule, retries and logs for each task |
| Streamlit | Dashboard | Python code that can be versioned and hosted for free |
| Docker Compose | Local platform | One command starts the source and Airflow |
| GitHub Actions | CI | Checks code only. It does not run the pipeline |

## How one run works

The Airflow DAG `ewallet_elt` runs every hour at minute 15. Each task starts only when the one
before it succeeded, except the last one, which always runs.

| Task | What it does | It fails when |
|---|---|---|
| `extract_to_s3` | Reads rows with `updated_at` between the last watermark and the last full hour, writes one Parquet file per table, then a manifest | Postgres or S3 cannot be reached |
| `verify_landing` | Compares every row version in Postgres with the files in S3 | A version is missing or appears twice |
| `load_to_snowflake` | Runs `COPY INTO` for files that are not loaded yet | Row counts differ from the manifest |
| `dbt_build` | Builds all models and runs all tests | A test with severity `error` fails |
| `reconcile` | Compares rows and total amount per business day between Postgres and Snowflake | One day differs |
| `record_run` | Writes the result of the run to an audit table, also after a failure | Snowflake cannot be reached |

**The manifest is the key idea.** It is written last and lists every file of the run. It marks the
run as complete *and* is the watermark for the next one. If a run stops halfway, there is no
manifest, so the next run extracts the same period again.

## Data model

```mermaid
erDiagram
    dim_users ||--o{ fct_transactions : "user_id"
    dim_merchants |o--o{ fct_transactions : "merchant_id"
    dim_users ||--|{ dim_users_history : "user_id"
    fct_transactions {
        number transaction_id PK
        date transaction_date "Jakarta time"
        string transaction_type
        string channel
        string status
        number user_id FK
        number merchant_id FK "-1 = unknown"
        number amount_idr
        number fee_idr
    }
    dim_users {
        number user_id PK
        string user_city
        string kyc_tier
        date registered_date
    }
    dim_merchants {
        number merchant_id PK
        string merchant_name
        string merchant_category
        string merchant_city
    }
    dim_users_history {
        number user_id FK
        number version_number
        string user_city
        string kyc_tier
        timestamp valid_from
        timestamp valid_to
    }
```

| Schema | Content |
|---|---|
| `RAW` | Append-only copies of the source tables. A changed row appears once per version |
| `STAGING` | The latest version of every row |
| `INTERMEDIATE` | Each transaction with its owner, business date and quality flags. No row is dropped here |
| `MARTS` | The tables above, daily and hourly totals, and the history of pipeline runs |
| `AUDIT` | Results of every run and every reconciliation |
| `GOVERNANCE` | Masking policies |

The full lineage, from source to dashboard, is in the
[dbt documentation](https://hasnybyte.github.io/ewallet-elt-snowflake/):

![Lineage graph](docs/images/lineage.png)

## Data quality

The generator puts mistakes in the data on purpose, because real sources have them. None of them is
removed silently: they stay in `RAW` and `INTERMEDIATE`, dbt reports them on every run, and the
dashboard shows the counts.

| Problem | Found | What the reports do |
|---|---|---|
| The same payment sent twice within 10 seconds | 265 | Keep the first, leave out the second |
| Amount of zero or less | 125 | Leave it out |
| Payment to a merchant that does not exist | 156 | Keep it as "Unknown merchant", because the money did move |

Known problems give a warning. Anything unexpected, such as a new status, a transaction without an
owner or a total that does not add up, stops the run.

## Reliability

- **Every step can run again.** Reruns do not create duplicates, and the pipeline catches up after
  downtime without manual work.
- **Three checks follow the data:** source to S3, S3 to `RAW`, and source to the final models.
- **Every recorded run leaves a trace** in `AUDIT.PIPELINE_RUNS` and on the dashboard.
- **The [runbook](docs/runbook.md)** lists error messages, causes and recovery steps.

This was tested for real. On 30 and 31 December 2026 the network of the laptop dropped several
times, and hourly runs failed. The next successful run loaded all missed hours, and the
reconciliation showed identical row counts and amounts.

## Security and privacy

- The extractor uses a read-only database role. The AWS user can read and write the landing bucket,
  but not delete from it.
- Snowflake reads S3 through an IAM role with an external ID, so it stores no AWS keys.
- The loader and dbt are separate Snowflake service users. They sign in with key pairs and have only
  the rights they need.
- Name, email and phone number in `RAW.USERS` are masked for every role except one. The marts do not
  contain them at all.
- Secrets live in `.env` and in key files outside the repository. CI needs no secrets.

## Design decisions

| Decision | Alternative | Why |
|---|---|---|
| Watermark on `updated_at` | Change data capture | Simple, and enough for hourly reports. Changes between two runs are not all visible |
| Hourly batches | Streaming with Kafka | Nobody needs these reports by the second |
| Wait 10 minutes after each full hour | Extract up to "now" | Rows that are committed a little late are not skipped |
| Append-only `RAW` | Update rows in place | Keeps history, and makes every model rebuildable |
| User history computed from `RAW` | dbt snapshots | A snapshot table cannot be rebuilt if it is lost. This one can |
| Business date in Jakarta time | UTC | A payment at 01:00 in Jakarta belongs to that day, not to the day before |
| `record_run` as an Airflow teardown task | A normal last task | It runs after a failure without turning the failed run green |
| Dashboard reads exported CSV files | Live connection to Snowflake | No credentials online, no compute cost per visitor, and it keeps working without Snowflake |

## Known limits

- Everything runs on one laptop. When it sleeps, the pipeline stops and catches up later. The dips
  in the dashboard come from this.
- The dashboard is a snapshot. New numbers appear after `make dashboard-data` and a push.
- There are no alerts by email or chat. Failures are visible in Airflow, in the audit table and on
  the dashboard.
- `verify_landing` reads all files on every run. With years of data it should check only recent
  windows.
- Rows deleted in the source are not detected. The source never deletes rows.
- Snowflake runs on a trial account. After it ends, the dashboard and the dbt documentation stay
  online as they are.

## Run it yourself

You need Docker, [uv](https://docs.astral.sh/uv/), the AWS CLI, an AWS account, and a Snowflake
account with Enterprise Edition (the free trial has it). The setup takes about an hour, mostly in
the AWS and Snowflake consoles.

<details>
<summary><b>1. Clone and configure</b></summary>

```bash
git clone https://github.com/HasnyByte/ewallet-elt-snowflake.git
cd ewallet-elt-snowflake
make install
cp .env.example .env
```

Fill in `.env`. Comments in the file show how to create the Airflow secrets.
</details>

<details>
<summary><b>2. Start the source database and fill it</b></summary>

```bash
docker compose up -d source-db
make schema
make extractor-role
make check-db
make backfill
```

The backfill creates 20,000 users, 2,000 merchants and about 500,000 transactions over 90 days.
</details>

<details>
<summary><b>3. Create the S3 bucket and the AWS access</b></summary>

1. Create a private bucket and put its name in `.env` as `S3_LANDING_BUCKET`. Bucket names are unique
   worldwide, so also replace `ewallet-elt-landing` in `snowflake_sql/02_storage_integration.sql` and
   `03_landing_stage.sql`.
2. Create an IAM user for the extractor with `s3:ListBucket` and `s3:GetBucketLocation` on the bucket,
   and `s3:GetObject` and `s3:PutObject` on its objects. Save its key with
   `aws configure --profile ewallet`, and use the same profile name in `.env`.
3. Create an IAM role for Snowflake with `s3:ListBucket` and `s3:GetBucketLocation` on the bucket, and
   `s3:GetObject` and `s3:GetObjectVersion` on `landing/*`. Its trust policy is completed in step 4.
</details>

<details>
<summary><b>4. Set up Snowflake</b></summary>

Create one key pair for each service user, outside the repository:

```bash
mkdir -p ~/.snowflake && chmod 700 ~/.snowflake
for name in loader transformer; do
  openssl genrsa 2048 | openssl pkcs8 -topk8 -inform PEM -nocrypt -out ~/.snowflake/ewallet_${name}_key.p8
  openssl rsa -in ~/.snowflake/ewallet_${name}_key.p8 -pubout -out ~/.snowflake/ewallet_${name}_key.pub
done
chmod 600 ~/.snowflake/*.p8
```

Then run the files in `snowflake_sql/` in order, from `01` to `09`, in a Snowflake worksheet.

- `02` needs your AWS account ID. Its output contains the user ARN and the external ID for the trust
  policy of the IAM role. Complete that policy before you run `03`.
- `05` and `06` need the public keys, without the BEGIN and END lines and without line breaks.
- Do not commit these values.
</details>

<details>
<summary><b>5. Run the pipeline</b></summary>

Run it once by hand:

```bash
make extract && make verify-landing && make load && make dbt && make reconcile
```

Then let Airflow take over:

```bash
make up
```

Open http://localhost:8080 and turn on the DAG `ewallet_elt`. `make down` stops everything and keeps
the data.
</details>

<details>
<summary><b>6. Open the dashboard</b></summary>

```bash
make dashboard-data
make dashboard
```

Open http://localhost:8501. The repository already contains exported data, so `make dashboard` also
works without Snowflake.
</details>

Run `make help` for all commands. `make lint` and `make test` run the same checks as CI.

## Repository structure

```text
.
├── airflow/          DAG and Docker image
├── common/           Connections to Postgres and Snowflake
├── dashboard/        Streamlit app and its exported data
├── docs/             Runbook, images, generated dbt documentation
├── extractor/        Postgres to S3: windows, Parquet files, manifests
├── generator/        Synthetic data: schema, backfill, live simulator
├── loader/           S3 to Snowflake RAW
├── scripts/          Landing check, reconciliation, run audit
├── snowflake_sql/    Warehouse, roles, stage, tables, audit, masking
├── tests/            Unit tests
├── transform/        dbt project: staging, intermediate, marts, data tests
├── docker-compose.yml
└── Makefile
```
