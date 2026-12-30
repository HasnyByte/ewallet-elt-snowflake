# The slim image has Airflow without the many optional integrations we do not use.
FROM apache/airflow:slim-3.4.1-python3.12

# Postgres driver for Airflow's own metadata database, pinned by the official constraints.
RUN uv pip install --no-cache \
    "apache-airflow==${AIRFLOW_VERSION}" \
    "apache-airflow-providers-postgres" \
    --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-3.12.txt"

# The pipeline runs in its own virtual environment, so its libraries (boto3, pyarrow, ...)
# never conflict with the versions Airflow needs.
USER root
RUN install -d -o airflow -g root /opt/pipeline
USER airflow
WORKDIR /opt/pipeline
COPY --chown=airflow:root pyproject.toml uv.lock README.md ./
RUN env -u VIRTUAL_ENV uv sync --frozen --no-cache --no-dev --no-install-project
COPY --chown=airflow:root common ./common
COPY --chown=airflow:root extractor ./extractor
COPY --chown=airflow:root loader ./loader
COPY --chown=airflow:root scripts ./scripts
COPY --chown=airflow:root transform ./transform

WORKDIR /opt/airflow
