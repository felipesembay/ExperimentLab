.PHONY: install lint format typecheck imports test test-api test-db db-upgrade api worker test-mc-fast test-mc cov schemas openapi-check check web-install web-api-types web-dev web-check web-e2e web-preview compose-setup compose-e2e

install:
	uv sync

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff check --fix .
	uv run ruff format .

typecheck:
	uv run mypy

imports:
	uv run lint-imports

test:
	uv run pytest -m "not mc"

test-api:
	uv run pytest apps/api/tests apps/api/tests_db --cov=experimentlab_api --cov-fail-under=80

test-db:
	uv run pytest apps/api/tests_db

db-upgrade:
	uv run alembic upgrade head

api:
	uv run uvicorn experimentlab_api.main:create_app --factory --no-access-log

worker:
	uv run python -m experimentlab_api.worker

test-mc-fast:
	uv run pytest -m "mc and fast"

test-mc:
	uv run pytest -m mc

cov:
	uv run pytest -m "not mc" --cov --cov-report=term-missing

schemas:
	uv run python scripts/export_schemas.py

# Fails when apps/web/openapi.json no longer matches the API (run web-api-types).
openapi-check:
	uv run python scripts/export_openapi.py --check

check: lint typecheck imports cov test-api test-mc-fast openapi-check

# --- Web app (apps/web; Node 22 + pnpm) ---
web-install:
	pnpm --dir apps/web install --frozen-lockfile

# Regenerate the OpenAPI document and the TypeScript types derived from it.
web-api-types:
	uv run python scripts/export_openapi.py
	pnpm --dir apps/web api:types

web-dev:
	pnpm --dir apps/web dev

# Lint (incl. hard-coded string check), format, types, Vitest, production build.
web-check:
	pnpm --dir apps/web check

# Real browser flows in disposable local PostgreSQL/API/production web services.
web-e2e:
	uv run python scripts/check_pages_e2e.py

# Empty disposable workspace for human review; Ctrl+C cleans owned services.
web-preview:
	uv run python scripts/check_pages_e2e.py --preview

# Generate only local secret files; actual build SHA must be exported for Compose.
compose-setup:
	python3 scripts/compose_setup.py

# Actual containers + managed/local Playwright browser; isolated and cleaned up.
compose-e2e:
	python3 scripts/check_compose_e2e.py
