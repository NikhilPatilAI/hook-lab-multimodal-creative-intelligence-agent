from __future__ import annotations

from fastapi.testclient import TestClient

from hooklab_api.main import create_app
from hooklab_core import __version__
from hooklab_core.config import Settings


def test_healthz_reports_ok_and_version() -> None:
    client = TestClient(create_app(Settings(database_url=None)))
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": __version__}


def test_readyz_is_not_ready_without_a_database() -> None:
    client = TestClient(create_app(Settings(database_url=None, auto_migrate=False)))
    response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json()["checks"]["database"] == "not configured"


def test_data_routes_say_the_database_is_missing() -> None:
    client = TestClient(create_app(Settings(database_url=None, auto_migrate=False)))
    response = client.post("/v1/auth/login", json={"email": "a@b.co", "password": "x" * 12})
    assert response.status_code == 503


def test_openapi_schema_is_served() -> None:
    client = TestClient(create_app(Settings(database_url=None)))
    schema = client.get("/openapi.json").json()
    assert schema["info"]["title"] == "Hook Lab API"
    assert {"/healthz", "/v1/videos", "/v1/jobs/{job_id}/events"} <= set(schema["paths"])
