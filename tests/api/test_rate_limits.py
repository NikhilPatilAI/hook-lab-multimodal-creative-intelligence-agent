"""The API answers 429 with Retry-After once a limit is used up, per IP, email or workspace."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from hooklab_api.limits import client_ip
from hooklab_api.main import create_app
from hooklab_core.config import Settings

pytestmark = pytest.mark.integration


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        cache_dir=tmp_path / "cache",
        storage_dir=tmp_path / "storage",
        allow_model_downloads=False,
        auto_migrate=False,
        rate_signup_per_ip_hour=2,
        rate_login_per_email_15min=2,
        rate_login_per_ip_15min=50,
        rate_agent_per_workspace_hour=1,
        rate_api_keys_per_workspace_day=1,
    )


@pytest.fixture
def client(settings: Settings, pg_engine: Engine) -> Iterator[TestClient]:
    with TestClient(create_app(settings, engine=pg_engine)) as test_client:
        yield test_client


def _signup(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/v1/auth/signup",
        json={"email": email, "password": "a long passphrase", "workspace_name": "Studio"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


def test_signups_from_one_ip_are_limited(client: TestClient) -> None:
    _signup(client, "a@example.com")
    _signup(client, "b@example.com")
    third = client.post(
        "/v1/auth/signup",
        json={"email": "c@example.com", "password": "a long passphrase", "workspace_name": "S"},
    )
    assert third.status_code == 429
    assert int(third.headers["Retry-After"]) > 0
    assert "Too many" in third.json()["detail"]


def test_password_guessing_on_one_email_is_limited(client: TestClient) -> None:
    _signup(client, "victim@example.com")
    codes = [
        client.post(
            "/v1/auth/login", json={"email": "Victim@Example.com", "password": f"wrong {i}"}
        ).status_code
        for i in range(3)
    ]
    assert codes == [401, 401, 429]
    # Even the right password waits out the window: the limit counts attempts, not failures.
    right = client.post(
        "/v1/auth/login", json={"email": "victim@example.com", "password": "a long passphrase"}
    )
    assert right.status_code == 429


def test_api_key_creation_is_limited_per_workspace(client: TestClient) -> None:
    auth = _signup(client, "keys@example.com")
    assert client.post("/v1/api-keys", json={"name": "one"}, headers=auth).status_code == 201
    second = client.post("/v1/api-keys", json={"name": "two"}, headers=auth)
    assert second.status_code == 429


def test_agent_calls_are_limited_per_workspace(client: TestClient) -> None:
    auth = _signup(client, "agent@example.com")
    missing = "00000000-0000-0000-0000-000000000000"
    first = client.post(f"/v1/reports/{missing}/chat", json={"question": "hi"}, headers=auth)
    assert first.status_code == 404
    second = client.post(f"/v1/reports/{missing}/chat", json={"question": "hi"}, headers=auth)
    assert second.status_code == 429


def test_forwarded_for_is_trusted_only_from_a_trusted_proxy() -> None:
    trusted = ["127.0.0.1"]
    assert client_ip("127.0.0.1", "203.0.113.9, 127.0.0.1", trusted) == "203.0.113.9"
    assert client_ip("127.0.0.1", "198.51.100.1, 203.0.113.9", trusted) == "203.0.113.9"
    assert client_ip("198.51.100.7", "203.0.113.9", trusted) == "198.51.100.7"
    assert client_ip("127.0.0.1", None, trusted) == "127.0.0.1"
    assert client_ip("127.0.0.1", "not an ip", trusted) == "127.0.0.1"
    assert client_ip(None, None, trusted) == "unknown"


def test_a_trusted_proxy_can_be_a_subnet() -> None:
    # Azure Container Apps: the ingress proxy's address changes, its subnet does not.
    trusted = ["10.40.0.0/23", "::1"]
    assert client_ip("10.40.1.17", "203.0.113.9, 10.40.0.4", trusted) == "203.0.113.9"
    assert client_ip("10.40.2.1", "203.0.113.9", trusted) == "10.40.2.1"
    assert client_ip("::1", "2001:db8::5", trusted) == "2001:db8::5"
    # A malformed entry trusts nobody rather than everybody.
    assert client_ip("10.40.0.9", "203.0.113.9", ["10.40.0.0/99"]) == "10.40.0.9"
