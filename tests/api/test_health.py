from __future__ import annotations

from fastapi.testclient import TestClient

from hooklab_api.main import create_app
from hooklab_core import __version__


def test_healthz_reports_ok_and_version() -> None:
    client = TestClient(create_app())
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": __version__}


def test_readyz_reports_ready() -> None:
    client = TestClient(create_app())
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_openapi_schema_is_served() -> None:
    client = TestClient(create_app())
    schema = client.get("/openapi.json").json()
    assert schema["info"]["title"] == "Hook Lab API"
    assert "/healthz" in schema["paths"]
