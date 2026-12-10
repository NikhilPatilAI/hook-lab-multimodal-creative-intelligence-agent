"""The agent checkpointer: LangGraph's PostgresSaver on a psycopg pool (Postgres is the
checkpointer, spec section 11).

The graphs run synchronously in the API's threadpool, so the sync saver is used: it avoids
psycopg's async mode, which needs a selector event loop that Windows does not give by default.
LangGraph owns its checkpoint tables and their migrations (``setup()``), outside Alembic.
"""

from __future__ import annotations

from typing import Any

from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from hooklab_core.db.engine import _SCHEMA


class PgCheckpointer:
    """Owns the pool and the saver. ``close()`` on shutdown; a new instance in a new process
    sees every paused run, which is what makes an interrupt resumable after a restart."""

    def __init__(self, database_url: str, *, schema: str | None = None, max_size: int = 4) -> None:
        kwargs: dict[str, Any] = {
            "autocommit": True,
            "prepare_threshold": 0,
            "row_factory": dict_row,
        }
        if schema is not None:
            if not _SCHEMA.match(schema):
                raise ValueError(f"bad schema name: {schema!r}")
            kwargs["options"] = f"-c search_path={schema},public"
        self.pool: ConnectionPool[Any] = ConnectionPool(
            conninfo=database_url, kwargs=kwargs, min_size=1, max_size=max_size, open=True
        )
        self.saver = PostgresSaver(self.pool)
        self.saver.setup()

    def close(self) -> None:
        self.pool.close()
