"""Hourly e-wallet EL: Postgres to the S3 landing bucket to Snowflake RAW."""

from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

# The pipeline has its own virtual environment inside the image (see airflow/Dockerfile).
PIPELINE = "cd /opt/pipeline && .venv/bin/python -m"

with DAG(
    dag_id="ewallet_elt",
    description="Extract changed rows from Postgres to S3, verify them, load them to Snowflake",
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

    # Only verified files are loaded.
    extract_to_s3 >> verify_landing >> load_to_snowflake
