"""Shared pytest configuration for every Python package in the repo."""

from __future__ import annotations

import os

import pytest


@pytest.fixture
def database_url() -> str:
    """Postgres DSN for integration tests; skips the test when none is configured."""
    url = os.environ.get("HOOKLAB_DATABASE_URL")
    if not url:
        pytest.skip("HOOKLAB_DATABASE_URL is not set")
    return url
