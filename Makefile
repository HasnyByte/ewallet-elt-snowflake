# Common commands for local development. Run `make` to list them.
.DEFAULT_GOAL := help
.PHONY: help up down ps logs psql install check-db lint format test

help: ## Show available commands
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  %-10s %s\n", $$1, $$2}'

up: ## Start local containers in the background
	docker compose up -d

down: ## Stop and remove containers (data in volumes is kept)
	docker compose down

ps: ## Show container status
	docker compose ps

logs: ## Follow source database logs (Ctrl+C to exit)
	docker compose logs -f source-db

psql: ## Open an interactive psql shell in the source database
	docker compose exec source-db sh -c 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'

install: ## Create .venv and install Python dependencies
	uv sync

check-db: ## Verify the source database is reachable with .env credentials
	uv run python scripts/check_source_db.py

lint: ## Check Python code style and formatting
	uv run ruff check .
	uv run ruff format --check .

format: ## Auto-fix Python lint issues and formatting
	uv run ruff check . --fix
	uv run ruff format .

test: ## Run unit tests
	uv run pytest
