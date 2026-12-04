"""Real PostgreSQL fixtures; never migrate or clear the database named in the URL.

TEST_DATABASE_URL must point to a disposable local/CI PostgreSQL cluster with a
CREATEDB/CREATEROLE administrator. Every test database has a generated UUID name.
Missing configuration is an error, never a skipped migration test.
"""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import Connection, Engine, make_url

ROOT = Path(__file__).resolve().parents[3]


def migration_config(connection: Connection) -> Config:
    config = Config(str(ROOT / "alembic.ini"))
    config.attributes["connection"] = connection
    return config


@contextmanager
def temporary_database() -> Iterator[Engine]:
    configured = os.environ.get("TEST_DATABASE_URL")
    if not configured:
        pytest.fail("TEST_DATABASE_URL is required; see docs/architecture/database.md")
    url = make_url(configured)
    if url.drivername != "postgresql+psycopg":
        pytest.fail("Migration tests require PostgreSQL with psycopg, not SQLite")
    database = f"experimentlab_test_{uuid4().hex}"
    admin = sa.create_engine(url, isolation_level="AUTOCOMMIT", hide_parameters=True)
    engine = sa.create_engine(url.set(database=database), hide_parameters=True)
    created = False
    try:
        with admin.connect() as connection:
            connection.exec_driver_sql(f'CREATE DATABASE "{database}"')
        created = True
        with engine.begin() as connection:
            connection.exec_driver_sql((ROOT / "apps/api/sql/bootstrap_roles.sql").read_text())
        yield engine
    finally:
        engine.dispose()
        if created:
            with admin.connect() as connection:
                connection.exec_driver_sql(f'DROP DATABASE "{database}" WITH (FORCE)')
        admin.dispose()


@pytest.fixture(scope="session")
def database_engine() -> Iterator[Engine]:
    with temporary_database() as engine:
        with engine.begin() as connection:
            command.upgrade(migration_config(connection), "head")
        yield engine


@pytest.fixture
def db(database_engine: Engine) -> Iterator[Connection]:
    with database_engine.connect() as connection, connection.begin() as transaction:
        yield connection
        transaction.rollback()
