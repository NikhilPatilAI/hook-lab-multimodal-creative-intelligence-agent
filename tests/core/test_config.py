from __future__ import annotations

from pathlib import Path

import pytest

from hooklab_core.config import Settings


def test_defaults_run_in_demo_mode_without_any_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ("HOOKLAB_DEMO_MODE", "HOOKLAB_DATABASE_URL", "HOOKLAB_DATA_DIR"):
        monkeypatch.delenv(key, raising=False)
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.demo_mode is True
    assert settings.database_url is None
    assert settings.data_dir == Path("data")


def test_environment_overrides_defaults(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("HOOKLAB_DEMO_MODE", "false")
    monkeypatch.setenv("HOOKLAB_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("HOOKLAB_DATABASE_URL", "postgresql://u:secret@localhost/db")
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.demo_mode is False
    assert settings.data_dir == tmp_path
    assert settings.database_url is not None
    assert "secret" not in repr(settings), "secrets must never appear in reprs or logs"
