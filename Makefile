.PHONY: install lint format typecheck imports test test-api test-db db-upgrade api worker test-mc-fast test-mc cov schemas check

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

check: lint typecheck imports cov test-api test-mc-fast
