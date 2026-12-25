"""Alembic environment for the Trading Journal database.

The migration URL is taken from application settings (``DATABASE_URL`` or
the default SQLite file) so that ``alembic upgrade head`` always targets
the same database as the running application.
"""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from trading_journal.core.config import get_settings
from trading_journal.models import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# The URL can be supplied by the caller (the desktop application and the
# test suite migrate a specific database file); otherwise application
# settings decide, so `alembic upgrade head` targets the running app's DB.
database_url = (
    config.attributes.get("sqlalchemy_url")
    or get_settings().resolved_database_url
)
# configparser interpolation safety
config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Emit migration SQL without a database connection."""
    context.configure(
        url=database_url,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        target_metadata=target_metadata,
        render_as_batch=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations against a live connection."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
