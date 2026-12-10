"""The Alembic migrations build exactly the tables the code declares."""

from __future__ import annotations

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, inspect, text

from hooklab_core.db.migrate import current_revision, downgrade, upgrade
from hooklab_core.db.tables import include_name, metadata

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
    "api_keys",
    "agent_threads",
    "tool_audit",
    "llm_calls",
    "llm_cache",
    "rate_limits",
    "hook_library",
}


def _tables(engine: Engine) -> set[str]:
    """Tables in the test's own schema: with ``public`` on the search path, the unqualified
    inspector would show public's tables once the test schema is empty."""
    with engine.connect() as conn:
        schema = conn.execute(text("SELECT current_schema()")).scalar_one()
    return set(inspect(engine).get_table_names(schema=schema))


def test_upgrade_creates_every_table(pg_engine: Engine) -> None:
    assert _tables(pg_engine) >= TABLES
    assert current_revision(pg_engine) is not None


# SQLAlchemy cannot reflect pgvector's type without a client library; the column itself is checked
# by test_upgrade_creates_every_table and the vector cache tests.
@pytest.mark.filterwarnings("ignore:Did not recognize type 'vector':sqlalchemy.exc.SAWarning")
def test_migrations_match_the_declared_tables(pg_engine: Engine) -> None:
    with pg_engine.connect() as conn:
        context = MigrationContext.configure(conn, opts={"include_name": include_name})
        diff = compare_metadata(context, metadata)
    assert diff == []


def test_downgrade_removes_everything_and_upgrade_is_repeatable(pg_engine: Engine) -> None:
    downgrade(pg_engine, "base")
    assert not TABLES & _tables(pg_engine)
    upgrade(pg_engine)
    upgrade(pg_engine)
    assert _tables(pg_engine) >= TABLES
