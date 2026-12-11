"""The make demo seed: the demo login survives re-runs and an existing account is reused."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def seed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.delenv("HOOKLAB_DEMO_PASSWORD", raising=False)
    spec = importlib.util.spec_from_file_location("seed_demo", ROOT / "scripts" / "seed_demo.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "STATE", tmp_path)
    return module


def test_password_is_generated_once_and_reused(seed: ModuleType, tmp_path: Path) -> None:
    first = seed.demo_password()
    assert len(first) >= 16
    assert seed.demo_password() == first
    assert (tmp_path / "demo_password.txt").read_text(encoding="utf-8").strip() == first


def test_password_from_the_environment_wins(
    seed: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOOKLAB_DEMO_PASSWORD", "chosen-by-the-owner")
    assert seed.demo_password() == "chosen-by-the-owner"
    assert not (tmp_path / "demo_password.txt").exists()


def test_existing_account_logs_in_instead(
    seed: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    def fake_call(method: str, path: str, **_: Any) -> dict[str, str]:
        calls.append(path)
        if path == "/v1/auth/signup":
            raise seed.ApiError(409, "An account with this email already exists.")
        return {"token": "from-login"}

    monkeypatch.setattr(seed, "call", fake_call)
    assert seed.sign_in("pw") == "from-login"
    assert calls == ["/v1/auth/signup", "/v1/auth/login"]


def test_wrong_saved_password_stops_with_a_way_out(
    seed: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_call(method: str, path: str, **_: Any) -> dict[str, str]:
        status = 409 if path == "/v1/auth/signup" else 401
        raise seed.ApiError(status, "no")

    monkeypatch.setattr(seed, "call", fake_call)
    with pytest.raises(SystemExit, match="demo-reset"):
        seed.sign_in("stale")


def test_only_http_urls_are_opened(seed: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(seed, "API", "file:///etc")
    with pytest.raises(ValueError, match="not an HTTP URL"):
        seed.call("GET", "/passwd")
