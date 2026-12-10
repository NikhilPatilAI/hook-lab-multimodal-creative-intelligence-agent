"""SQLAlchemy engine for Postgres through psycopg 3."""

from __future__ import annotations

import re
from typing import Final

from sqlalchemy import Engine, create_engine

_SCHEMA: Final = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def sqlalchemy_url(url: str) -> str:
    """Accept a plain ``postgresql://`` DSN and pick the psycopg 3 driver."""
    for prefix in ("postgresql+psycopg://", "postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    raise ValueError("database URL must start with postgresql://")


def make_engine(url: str, *, schema: str | None = None, pool_size: int = 5) -> Engine:
    """Engine with health checked connections. ``schema`` pins the search path (tests use a
    throwaway schema per test)."""
    connect_args: dict[str, object] = {}
    if schema is not None:
        if not _SCHEMA.match(schema):
            raise ValueError(f"bad schema name: {schema!r}")
        # public stays on the path for extension types such as pgvector's ``vector``.
        connect_args["options"] = f"-c search_path={schema},public"
    return create_engine(
        sqlalchemy_url(url),
        pool_pre_ping=True,
        pool_size=pool_size,
        max_overflow=pool_size,
        connect_args=connect_args,
    )
