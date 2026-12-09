"""Alembic environment: migrations always run on the engine ``hooklab_core.db.migrate`` passes.

The API and every worker migrate on start (``HOOKLAB_AUTO_MIGRATE``); a transaction level
advisory lock makes concurrent starts take turns instead of racing.
"""

from __future__ import annotations

from alembic import context
from sqlalchemy import Engine, text

from hooklab_core.db.tables import metadata

engine = context.config.attributes.get("engine")
if not isinstance(engine, Engine):
    raise RuntimeError("run migrations through hooklab_core.db.migrate (hooklab db upgrade)")

MIGRATION_LOCK = 7_710_434

with engine.begin() as connection:
    connection.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": MIGRATION_LOCK})
    context.configure(connection=connection, target_metadata=metadata)
    with context.begin_transaction():
        context.run_migrations()
