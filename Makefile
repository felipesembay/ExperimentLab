.PHONY: install lint format typecheck imports test test-mc-fast test-mc cov schemas check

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

test-mc-fast:
	uv run pytest -m "mc and fast"

test-mc:
	uv run pytest -m mc

cov:
	uv run pytest -m "not mc" --cov --cov-report=term-missing

schemas:
	uv run python scripts/export_schemas.py

check: lint typecheck imports cov test-mc-fast
