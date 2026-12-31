.DEFAULT_GOAL := help

# Load .env so recipes can use its values (never committed: see .gitignore).
-include .env
export

help: ## Show available commands
	@grep -hE '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  %-15s %s\n", $$1, $$2}'

up: ## Build images and start all containers in the background
	docker compose up -d --build

down: ## Stop and remove containers (data volume is kept)
	docker compose down

ps: ## Show container status
	docker compose ps

logs: ## Follow source database logs
	docker compose logs -f source-db

sim-logs: ## Follow app simulator logs
	docker compose logs -f app-simulator

psql: ## Open psql inside the source database container
	docker compose exec source-db sh -c 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'

schema: ## Create or update the source schema (idempotent)
	docker compose exec -T source-db sh -c 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -v ON_ERROR_STOP=1' < generator/schema.sql

extractor-role: ## Create or update the read-only extractor role (idempotent)
	docker compose exec -T -e EXTRACTOR_DB_PASSWORD="$$EXTRACTOR_DB_PASSWORD" source-db sh -c 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -v ON_ERROR_STOP=1 -v extractor_password="$$EXTRACTOR_DB_PASSWORD"' < extractor/extractor_role.sql

backfill: ## Load 3 months of history (refuses if data already exists)
	uv run python -m generator.backfill

extract: ## Extract new and changed rows from Postgres to S3
	uv run python -m extractor.extract

verify-landing: ## Check that S3 holds every source row exactly once
	uv run python -m scripts.verify_landing

load: ## Load new landing files into Snowflake RAW
	uv run python -m loader.load

dbt: ## Build dbt models and run their tests
	uv run dbt build --project-dir transform --profiles-dir transform

reconcile: ## Compare transactions in Snowflake with the source (run after dbt)
	uv run python -m scripts.reconcile

dbt-docs: ## Generate the public dbt documentation page (docs/index.html)
	uv run dbt docs generate --static --project-dir transform --profiles-dir transform
	cp transform/target/static_index.html docs/index.html

dashboard-data: ## Export the dashboard marts from Snowflake to CSV
	uv run python -m dashboard.export_data

dashboard: ## Open the dashboard at http://localhost:8501
	uv run --isolated --no-project --python 3.12 --with-requirements dashboard/requirements.txt streamlit run dashboard/app.py

install: ## Install Python dependencies with uv
	uv sync

check-db: ## Check that the source database accepts connections
	uv run python -m scripts.check_source_db

lint: ## Lint and check formatting (Python and SQL)
	uv run ruff check .
	uv run ruff format --check .
	uvx sqlfluff@4.6.1 lint transform/macros transform/models transform/tests

format: ## Auto-format code
	uv run ruff format .

test: ## Run unit tests
	uv run pytest

.PHONY: help up down ps logs sim-logs psql schema extractor-role backfill extract verify-landing load dbt dbt-docs reconcile dashboard-data dashboard install check-db lint format test
