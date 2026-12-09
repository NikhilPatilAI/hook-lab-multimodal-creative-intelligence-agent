"""The Alembic migrations build exactly the tables the code declares."""

from __future__ import annotations

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, inspect

from hooklab_core.db.migrate import current_revision, downgrade, upgrade
from hooklab_core.db.tables import metadata

pytestmark = pytest.mark.integration

TABLES = {
    "users",
    "workspaces",
    "memberships",
    "api_tokens",
    "videos",
    "jobs",
    "job_events",
    "stage_results",
    "reports",
}


def test_upgrade_creates_every_table(pg_engine: Engine) -> None:
    assert set(inspect(pg_engine).get_table_names()) >= TABLES
    assert current_revision(pg_engine) is not None


def test_migrations_match_the_declared_tables(pg_engine: Engine) -> None:
    with pg_engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), metadata)
    assert diff == []


def test_downgrade_removes_everything_and_upgrade_is_repeatable(pg_engine: Engine) -> None:
    downgrade(pg_engine, "base")
    assert not TABLES & set(inspect(pg_engine).get_table_names())
    upgrade(pg_engine)
    upgrade(pg_engine)
    assert set(inspect(pg_engine).get_table_names()) >= TABLES
