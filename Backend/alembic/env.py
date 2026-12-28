"""Alembic's database and metadata wiring for the SCVMUN Platform API.

Everything that decides *where* a migration runs lives here:

* online runs (``upgrade``, ``downgrade``, ``stamp``, ``check``) connect with
  ``DATABASE_URL`` and the API's own SQLAlchemy engine settings;
* ``--sql`` offline runs render the SQL without connecting;
* ``revision --autogenerate`` compares the database with
  ``crud.database_schema.Base.metadata``, so the models remain the one description of
  the target schema and this file never needs to list columns.

The URL comes from the process environment first and ``Backend/crud/.env`` second. That
order matters: the test suite sets ``DATABASE_URL`` to the throwaway ``*_test`` database
before importing anything, and it must win over the developer's file. The Docker image
has no ``.env`` at all; its URL arrives as an environment variable from compose.
"""

from __future__ import annotations

import os
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from dotenv import dotenv_values
from sqlalchemy import create_engine, pool

# alembic.ini's prepend_sys_path already covers the normal invocation; this makes the
# env file work when it is loaded from elsewhere as well (e.g. a test importing it).
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Reads the .env file for local runs. Importing it has no database side effect: the
# metadata module imports the dotenv helper but not crud.db, so no engine is created.
from crud.database_schema import Base  # noqa: E402

config = context.config

if config.config_file_name is not None:
    # Keep loggers that other code (the test suite, an embedding application) already
    # configured. The migration run only needs its own ``alembic`` logger.
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _load_local_waiver_key() -> None:
    """Let a local ``alembic`` command find the key in the same file as its DB URL.

    A deployment provides WAIVER_MASTER_KEY in the process environment. Local development
    follows crud/.env, which prompt-based runs pass explicitly but a bare
    ``alembic upgrade`` does not. Setting it here (without overriding the environment)
    keeps the encryption migration usable from either place. The test suite sets its own
    throwaway key before importing this module, so this never replaces it.
    """
    if (os.environ.get("WAIVER_MASTER_KEY") or "").strip():
        return
    env_file = BACKEND_DIR / "crud" / ".env"
    if env_file.is_file():
        from_file = (dotenv_values(env_file).get("WAIVER_MASTER_KEY") or "").strip()
        if from_file:
            os.environ["WAIVER_MASTER_KEY"] = from_file


_load_local_waiver_key()


def _database_url() -> str:
    """The database this command is allowed to migrate.

    Environment first, then Backend/crud/.env. The same precedence as the tests, and the
    reason a test run can never touch the development database even when the developer's
    .env names app tables that also exist there.
    """
    from_environment = (os.environ.get("DATABASE_URL") or "").strip()
    if from_environment:
        return from_environment

    env_file = BACKEND_DIR / "crud" / ".env"
    if env_file.is_file():
        from_file = (dotenv_values(env_file).get("DATABASE_URL") or "").strip()
        if from_file:
            return from_file

    raise SystemExit(
        "DATABASE_URL is not set. Set it in the environment (containers and tests) or "
        "in Backend/crud/.env (local development)."
    )


def run_migrations_offline() -> None:
    """Render the migration SQL without connecting to a database."""
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        compare_type=True,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Apply the migrations using a short-lived connection.

    NullPool, not the API's pooled engine: a migration command exits as soon as it is
    done, and holding idle connections open would only get in the way of a later
    ``ALTER TABLE`` or of a deployment that stops the API first.
    """
    engine = create_engine(_database_url(), poolclass=pool.NullPool)

    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()

    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
