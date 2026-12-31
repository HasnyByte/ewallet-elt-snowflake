# Runbook

What to do when the pipeline fails, is late, or shows wrong numbers.
Commands run from the repository root. The Airflow UI shows WIB; run ids and Snowflake use UTC.

## At a glance

| | |
|---|---|
| Schedule | Every hour at minute 15, DAG `ewallet_elt`, one run at a time |
| Order | `extract_to_s3` → `verify_landing` → `load_to_snowflake` → `dbt_build` → `reconcile` → `record_run` |
| Normal duration | About 2 minutes |
| Retries | 2 per task, 1 minute apart |
| Airflow UI | http://localhost:8080 |
| Audit tables | `EWALLET.AUDIT.PIPELINE_RUNS`, `EWALLET.AUDIT.RECONCILIATION` |
| Alerts | None. Someone has to look at Airflow, the audit tables, or the dashboard |

**The rule that makes recovery simple:** every step can run again without creating duplicates.

- The extractor writes its manifest last. A failed run has no manifest, so the watermark does not
  move and the next run extracts the same period again.
- The loader skips files that are already in the RAW tables.
- dbt rebuilds the marts from RAW on every run.

So after a temporary problem, the fix is usually to wait for the next run or to trigger one.

## Is the pipeline healthy?

Run in Snowflake:

```sql
USE ROLE SYSADMIN;

-- Last 10 recorded runs
SELECT RUN_TYPE, STATUS, FAILED_TASK, ROWS_LOADED, STARTED_AT, FINISHED_AT
FROM EWALLET.AUDIT.PIPELINE_RUNS
ORDER BY STARTED_AT DESC
LIMIT 10;

-- Hours since the last successful run. More than 2 means the pipeline is late.
SELECT DATEDIFF('hour', MAX(FINISHED_AT), CURRENT_TIMESTAMP()) AS HOURS_SINCE_SUCCESS
FROM EWALLET.AUDIT.PIPELINE_RUNS
WHERE STATUS = 'SUCCESS';
```

A run that could not reach Snowflake is missing from this table. The complete list is in Airflow.

## A run failed: first steps

1. In Airflow, find the **first** red task. Orange tasks were only skipped because of it.
2. Read the message from the script, not the Airflow traceback. It is an INFO line that starts
   with `ERROR:`. This lists the latest ones:

   ```bash
   docker compose exec -T airflow-scheduler sh -c \
     'cd /opt/airflow/logs/dag_id=ewallet_elt && grep -roE "ERROR: [^\"]*" . | sort | tail -20'
   ```

3. Find the message in the table below, fix the cause, then press **Trigger** in Airflow.
4. Check that `reconcile` is green. It proves that nothing was lost.

| Message or symptom | Likely cause | Action |
|---|---|---|
| `Could not connect to the endpoint URL`, `Name or service not known`, `SSL validation failed ... EOF` | No internet in the containers | See [No network](#no-network) |
| `JWT token is invalid`, `Invalid auth token` | The clock in Docker is wrong after the laptop slept | See [No network](#no-network) |
| `ERROR: source database: ...` | Postgres is stopped or the password changed | `make ps`, then `make up`, then `make check-db` |
| `ERROR: S3: ... AccessDenied`, `InvalidAccessKeyId` | AWS key removed or policy changed | Test with `aws sts get-caller-identity --profile ewallet` |
| `ERROR: private key not found` | The key file is not in `~/.snowflake/` | Restore the file, then `make up` |
| `landing files do not match the source` | A file in S3 is missing or wrong | See [Landing check fails](#landing-check-fails) |
| `row counts in Snowflake do not match the manifests` | A RAW table was changed by hand | See [Rebuild a RAW table](#rebuild-a-raw-table) |
| `dbt_build` red, `ERROR` in the log | A test found bad data, or a model is broken | See [A dbt test fails](#a-dbt-test-fails) |
| `Snowflake does not match the source` | Rows or amounts differ | See [Reconciliation mismatch](#reconciliation-mismatch) |
| No new runs at all | Docker is stopped or the DAG is paused | `make up`, then check the switch next to the DAG |

## Procedures

### No network

This happened on 30 and 31 December 2026. Runs failed overnight, and once during the day when the
connection dropped. No data was lost: the next green run loaded all missed hours.

1. Check the connection from inside a container. Any HTTP status code means it works:

   ```bash
   docker compose exec -T airflow-scheduler curl -sS -o /dev/null -w "%{http_code}\n" https://s3.ap-southeast-3.amazonaws.com
   ```

2. If the laptop has internet but the container does not, restart Docker Desktop. This also
   corrects the clock.
3. Trigger the DAG.

To keep the pipeline running overnight, connect the charger and run `caffeinate -s`.
A real deployment would run Airflow on a server that is always on.

### Landing check fails

`verify_landing` compares every row version in Postgres with the files in S3.

1. Read which table fails, and whether rows are `missing` or `duplicated`.
2. Trigger the DAG once more. If the result is the same, the problem is real.
3. Do not skip this task. The loader must not load files that failed the check.
4. If a file was deleted from S3, delete the manifest of that window and all newer manifests in the
   S3 console (`manifests/`). The next run extracts from that point again. If those windows were
   already loaded, also rebuild the RAW tables, otherwise they contain the rows twice.

### Rebuild a RAW table

S3 keeps every file, so a RAW table can always be loaded again.

1. Pause the DAG in Airflow.
2. In Snowflake, empty the table. This also clears its load history, so the same files can be
   loaded again:

   ```sql
   USE ROLE SYSADMIN;
   TRUNCATE TABLE EWALLET.RAW.TRANSACTIONS;
   ```

3. Load, rebuild and check:

   ```bash
   make load && make dbt && make reconcile
   ```

4. Turn the DAG on again.

### A dbt test fails

`WARN` is expected: three tests count known problems in the source (invalid amounts, unknown
merchants, double submits). `ERROR` stops the run.

1. Find the test name in the log, then run only that test. Example:

   ```bash
   uv run --env-file .env dbt test --project-dir transform --profiles-dir transform --select no_transaction_is_lost
   ```

2. Look at the failing rows with the SQL file named after `compiled code at`.
3. Fix the model, or agree on a rule for the new kind of data. Do not lower a test to `warn` only
   to make the run green.
4. Models are part of the Airflow image, so run `make up` after a change.

### Reconciliation mismatch

The marts are already updated when this check runs, so treat the dashboard as wrong until the
mismatch is explained.

1. The log lists the business days that differ, with rows and amount on both sides.
2. Rerun the steps in order and stop at the first one that fails:

   ```bash
   make verify-landing && make load && make dbt && make reconcile
   ```

3. Fewer rows in Snowflake: a file was not extracted or not loaded.
   Same rows, different amount: an update did not arrive.
   More rows in Snowflake: rows were deleted in the source, which this pipeline does not detect.

### Refresh the public dashboard

The dashboard reads CSV files from the repository, not from Snowflake. To publish new numbers:

```bash
make dashboard-data
git add dashboard/data
git commit -m "update: dashboard data"
git push
```

The online app shows the new files within an hour. **Reboot app** in Streamlit does it right away.

### Read personal data

Name, email and phone number in `RAW.USERS` are masked for every role except
`EWALLET_PII_READER`. Switch to that role only when a case needs it, then switch back.

## Known limits

- Everything runs on one laptop, so the pipeline stops when the laptop sleeps.
- There are no active alerts by email or chat.
- `verify_landing` reads all landing files on every run, so it gets slower as history grows.
- Deleted source rows are not detected. The source never deletes rows.
