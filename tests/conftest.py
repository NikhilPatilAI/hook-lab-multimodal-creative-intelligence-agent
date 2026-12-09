"""Shared pytest configuration for every Python package in the repo."""

from __future__ import annotations

import os
import shutil
import uuid
from collections.abc import Iterator
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from sqlalchemy import Engine


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Skip ``media`` tests when FFmpeg is not installed, instead of failing them."""
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        return
    skip = pytest.mark.skip(reason="FFmpeg is not installed")
    for item in items:
        if "media" in item.keywords:
            item.add_marker(skip)


@pytest.fixture
def database_url() -> str:
    """Postgres DSN for integration tests; skips the test when none is configured."""
    url = os.environ.get("HOOKLAB_DATABASE_URL")
    if not url:
        pytest.skip("HOOKLAB_DATABASE_URL is not set")
    return url


@pytest.fixture
def pg_engine(database_url: str) -> Iterator[Engine]:
    """A migrated, throwaway Postgres schema per test, dropped afterwards."""
    from sqlalchemy import text

    from hooklab_core.db.engine import make_engine
    from hooklab_core.db.migrate import upgrade

    schema = f"t_{uuid.uuid4().hex[:12]}"
    admin = make_engine(database_url)
    with admin.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = make_engine(database_url, schema=schema)
    try:
        upgrade(engine)
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as conn:
            conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()
