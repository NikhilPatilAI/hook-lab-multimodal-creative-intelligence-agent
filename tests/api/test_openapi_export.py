"""The web app's committed OpenAPI schema matches the API, so its typed client cannot drift."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_committed_openapi_matches_the_app() -> None:
    script = ROOT / "scripts/export_openapi.py"
    spec = importlib.util.spec_from_file_location("export_openapi", script)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    committed = (ROOT / "apps/web/openapi.json").read_text(encoding="utf-8")
    assert committed == module.render(), "run `make openapi` and `npm run gen:api` in apps/web"


def test_schema_documents_the_web_app_routes() -> None:
    import json

    paths = json.loads((ROOT / "apps/web/openapi.json").read_text(encoding="utf-8"))["paths"]
    for route in (
        "/v1/auth/signup",
        "/v1/auth/login",
        "/v1/videos",
        "/v1/videos/{video_id}/file",
        "/v1/jobs/{job_id}/events",
        "/v1/reports",
        "/v1/reports/{report_id}",
    ):
        assert route in paths, route
