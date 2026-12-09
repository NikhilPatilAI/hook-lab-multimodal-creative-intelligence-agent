"""Shared pytest configuration for every Python package in the repo."""

from __future__ import annotations

import os
import shutil

import pytest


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
