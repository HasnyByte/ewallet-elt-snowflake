"""Hourly e-wallet ELT: Postgres to S3 to Snowflake RAW, then dbt builds and tests the marts.

The last task writes the result of the run to AUDIT.PIPELINE_RUNS, also after a failure.
"""

from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

# The pipeline has its own virtual environment inside the image (see airflow/Dockerfile).
PIPELINE = "cd /opt/pipeline && .venv/bin/python -m"
# dbt writes its working files to /tmp, because the project folder is part of the image.
DBT_BUILD = (
    "cd /opt/pipeline && .venv/bin/dbt build --project-dir transform --profiles-dir transform "
    "--target-path /tmp/dbt/target --log-path /tmp/dbt/logs"
)

with DAG(
    dag_id="ewallet_elt",
    description="Extract changed rows to S3, verify and load them, then build the dbt models",
    # Minute 15: the extractor closes an hour 10 minutes after it ends.
    schedule="15 * * * *",
    start_date=datetime(2026, 12, 1),
    # The extractor's own watermark covers missed hours, so skipped runs are not replayed.
    catchup=False,
    # Two runs at once would extract the same window.
    max_active_runs=1,
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=1),
        "execution_timeout": timedelta(minutes=15),
    },
    tags=["ewallet"],
):
    extract_to_s3 = BashOperator(
        task_id="extract_to_s3",
        bash_command=f"{PIPELINE} extractor.extract",
    )
    verify_landing = BashOperator(
        task_id="verify_landing",
        bash_command=f"{PIPELINE} scripts.verify_landing",
    )
    load_to_snowflake = BashOperator(
        task_id="load_to_snowflake",
        bash_command=f"{PIPELINE} loader.load",
    )
    # Builds every model and runs every test. A failed test with severity error fails the task.
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=DBT_BUILD,
    )
    # Compares rows and amounts per day with Postgres. A mismatch turns the run red.
    reconcile = BashOperator(
        task_id="reconcile",
        bash_command=f"{PIPELINE} scripts.reconcile",
    )
    # A teardown task runs even when earlier tasks failed, and it does not decide the color of
    # the run: a failed extract still gives a red run, although record_run itself succeeds.
    record_run = BashOperator(
        task_id="record_run",
        bash_command=f"{PIPELINE} scripts.record_run",
        env={
            "RUN_ID": "{{ run_id }}",
            "RUN_TYPE": "{{ dag_run.run_type.value }}",
            "RUN_STARTED_AT": "{{ dag_run.start_date.isoformat() }}",
            "RUN_TASK_STATES": (
                "{{ ti.get_task_states(dag_id=dag.dag_id, run_ids=[run_id])[run_id] | tojson }}"
            ),
        },
        append_env=True,
    ).as_teardown()

    # Each step runs only when the one before it succeeded.
    extract_to_s3 >> verify_landing >> load_to_snowflake >> dbt_build >> reconcile >> record_run
