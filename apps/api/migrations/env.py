"""Alembic environment: explicit URL, transactional PostgreSQL DDL, no secret logging."""

from alembic import context
from sqlalchemy import create_engine, pool

from experimentlab_api.db.config import DatabaseSettings
from experimentlab_api.db.schema import metadata


def run() -> None:
    if context.is_offline_mode():
        context.configure(
            dialect_name="postgresql",
            target_metadata=metadata,
            literal_binds=True,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()
        return

    # Tests may supply a connection inside an isolated temporary database.
    connection = context.config.attributes.get("connection")
    if connection is not None:
        context.configure(connection=connection, target_metadata=metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
        return

    settings = DatabaseSettings()
    engine = create_engine(
        settings.database_url.get_secret_value(), poolclass=pool.NullPool, hide_parameters=True
    )
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, target_metadata=metadata, compare_type=True)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


run()
