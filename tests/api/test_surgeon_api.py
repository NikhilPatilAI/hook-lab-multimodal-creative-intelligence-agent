"""Hook Surgeon over HTTP on Postgres: start a search on a report, the worker runs it, files are
served only by recorded names (with Range), exports need a real variant, and the run is scoped to
its workspace. Without a trained model the search says so instead of guessing."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select

from hooklab_api.main import create_app
from hooklab_core.config import Settings
from hooklab_core.db.tables import surgeon_runs
from hooklab_core.jobs import AnalysisRunner
from hooklab_core.perception.pipeline import Engines
from hooklab_core.queue import Queue
from hooklab_core.scoring import NoModelScorer
from hooklab_core.storage import LocalStorage
from hooklab_core.surgeon import store
from hooklab_core.synth.fixtures import FIXTURES, render_fixture
from hooklab_worker.main import Worker

from ..integration.helpers import StubAsr, StubOcr

pytestmark = [pytest.mark.integration, pytest.mark.media]


@pytest.fixture(scope="module")
def clip(tmp_path_factory: pytest.TempPathFactory) -> Path:
    spec = next(f for f in FIXTURES if f.name == "slow_start")
    return render_fixture(spec, tmp_path_factory.mktemp("fx"), tts=None).path


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        cache_dir=tmp_path / "cache",
        storage_dir=tmp_path / "storage",
        allow_model_downloads=False,
        max_upload_mb=5,
        auto_migrate=False,
    )


@pytest.fixture
def client(settings: Settings, pg_engine: Engine) -> Iterator[TestClient]:
    with TestClient(create_app(settings, engine=pg_engine)) as test_client:
        yield test_client


@pytest.fixture
def worker(settings: Settings, pg_engine: Engine) -> Worker:
    runner = AnalysisRunner(
        engine=pg_engine,
        storage=LocalStorage(settings.storage_dir),
        settings=settings,
        engines=Engines(asr=StubAsr(), ocr=StubOcr(), faces=None),
        scorer=NoModelScorer(),
        queue=Queue(pg_engine),
    )
    return Worker(runner, worker_id="surgeon-test", poll_s=0.05, heartbeat_s=0.5)


def _signup(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/v1/auth/signup",
        json={"email": email, "password": "a long passphrase", "workspace_name": "Studio"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


def _report(client: TestClient, worker: Worker, auth: dict[str, str], clip: Path) -> str:
    upload = client.post(
        "/v1/videos",
        params={"filename": "hook.mp4"},
        content=clip.read_bytes(),
        headers={**auth, "Content-Type": "application/octet-stream"},
    )
    assert upload.status_code == 202, upload.text
    assert worker.run_once()
    job = client.get(f"/v1/jobs/{upload.json()['job_id']}", headers=auth).json()
    assert job["status"] == "succeeded", job
    return str(job["report_id"])


def test_a_search_runs_through_the_worker_and_says_when_it_cannot_prove_anything(
    client: TestClient, worker: Worker, clip: Path
) -> None:
    auth = _signup(client, "surgeon@example.com")
    report_id = _report(client, worker, auth, clip)
    assert client.get(f"/v1/reports/{report_id}/surgeon", headers=auth).status_code == 404

    started = client.post(f"/v1/reports/{report_id}/surgeon", headers=auth)
    assert started.status_code == 202, started.text
    run = started.json()
    assert run["status"] == "queued"
    assert run["result"] is None
    again = client.post(f"/v1/reports/{report_id}/surgeon", headers=auth).json()
    assert again["id"] == run["id"]  # a search already queued is reused, not doubled

    assert worker.run_once()
    done = client.get(f"/v1/surgeon/{run['id']}", headers=auth).json()
    assert done["status"] == "succeeded", done
    assert done["result"]["status"] == "unavailable"
    assert "trained score model" in done["result"]["reason"]
    assert done["result"]["variants"] == []
    latest = client.get(f"/v1/reports/{report_id}/surgeon", headers=auth).json()
    assert latest["id"] == run["id"]
    missing = client.post(
        f"/v1/surgeon/{run['id']}/export", json={"variant_id": "var1"}, headers=auth
    )
    assert missing.status_code == 404


def test_a_named_cold_open_moment_is_kept_with_the_run(
    client: TestClient, worker: Worker, clip: Path
) -> None:
    auth = _signup(client, "coldopen@example.com")
    report_id = _report(client, worker, auth, clip)
    too_long = client.post(
        f"/v1/reports/{report_id}/surgeon", json={"cold_open": "x" * 121}, headers=auth
    )
    assert too_long.status_code == 422
    started = client.post(
        f"/v1/reports/{report_id}/surgeon",
        json={"cold_open": "  when the   cake explodes "},
        headers=auth,
    )
    assert started.status_code == 202, started.text
    assert started.json()["cold_open_phrase"] == "when the cake explodes"
    assert worker.run_once()
    done = client.get(f"/v1/surgeon/{started.json()['id']}", headers=auth).json()
    assert done["cold_open_phrase"] == "when the cake explodes"


def test_files_are_served_by_recorded_name_only(
    client: TestClient, worker: Worker, clip: Path, pg_engine: Engine, settings: Settings
) -> None:
    auth = _signup(client, "files@example.com")
    report_id = _report(client, worker, auth, clip)
    run_id = uuid.UUID(client.post(f"/v1/reports/{report_id}/surgeon", headers=auth).json()["id"])
    LocalStorage(settings.storage_dir).put_file(store.run_key(run_id, "v1.mp4"), clip)
    with pg_engine.begin() as conn:
        store.save_result(
            conn,
            run_id,
            {
                "status": "ok",
                "reason": "",
                "noise_margin": 0.5,
                "original": None,
                "variants": [
                    {
                        "id": "var1",
                        "edits": [{"kind": "punch_in"}],
                        "labels": ["Punch-in zoom"],
                        "descriptions": ["Zoom in"],
                        "score": 51.0,
                        "gain": {"mean": 1.0, "low": -0.5, "high": 2.0},
                        "out_of_distribution": False,
                        "proven": False,
                        "file": "v1.mp4",
                    }
                ],
            },
        )
    with pg_engine.connect() as conn:
        ws, rid = conn.execute(
            select(surgeon_runs.c.workspace_id, surgeon_runs.c.report_id).where(
                surgeon_runs.c.id == run_id
            )
        ).one()
    assert store.latest_result(pg_engine, ws, rid) is not None
    assert store.latest_result(pg_engine, uuid.uuid4(), rid) is None
    url = f"/v1/surgeon/{run_id}/files"
    whole = client.get(f"{url}/v1", headers=auth)
    assert whole.status_code == 200
    assert whole.headers["content-type"] == "video/mp4"
    part = client.get(f"{url}/v1", headers={**auth, "Range": "bytes=0-99"})
    assert part.status_code == 206
    assert len(part.content) == 100
    for name in ("v2", "original", "v1.mp4", "..%2Fsecrets", "export-var1"):
        assert client.get(f"{url}/{name}", headers=auth).status_code == 404, name

    export = client.post(f"/v1/surgeon/{run_id}/export", json={"variant_id": "var1"}, headers=auth)
    assert export.status_code == 202, export.text
    assert export.json()["export"]["status"] == "queued"
    bad = client.post(f"/v1/surgeon/{run_id}/export", json={"variant_id": "../x"}, headers=auth)
    assert bad.status_code == 422


def test_caption_review_lists_words_keeps_a_dictionary_and_sends_fixes(
    client: TestClient, worker: Worker, clip: Path, pg_engine: Engine
) -> None:
    auth = _signup(client, "captions@example.com")
    report_id = _report(client, worker, auth, clip)
    assert client.get("/v1/captions/dictionary", headers=auth).json() == {"terms": []}
    saved = client.put(
        "/v1/captions/dictionary",
        json={
            "terms": [
                {"heard": " Hook  lab", "write": "Hook Lab"},
                {"heard": "hook lab", "write": "dup"},
            ]
        },
        headers=auth,
    )
    assert saved.status_code == 200, saved.text
    assert saved.json() == {"terms": [{"heard": "hook lab", "write": "Hook Lab"}]}
    too_many = [{"heard": f"w{i}", "write": "v"} for i in range(201)]
    assert (
        client.put("/v1/captions/dictionary", json={"terms": too_many}, headers=auth).status_code
        == 422
    )

    other = _signup(client, "captions-other@example.com")
    assert client.get("/v1/captions/dictionary", headers=other).json() == {"terms": []}
    assert client.get(f"/v1/reports/{report_id}/captions", headers=other).status_code == 404

    body = client.get(f"/v1/reports/{report_id}/captions", headers=auth).json()
    assert body["low_confidence_below"] == 0.6
    for word in body["words"]:
        assert set(word) >= {
            "index",
            "start",
            "end",
            "heard",
            "text",
            "low_confidence",
            "from_dictionary",
        }

    started = client.post(
        f"/v1/reports/{report_id}/surgeon",
        json={"caption_fixes": [{"index": 0, "text": "Hello"}]},
        headers=auth,
    )
    assert started.status_code == 202, started.text
    with pg_engine.connect() as conn:
        fixes = conn.execute(
            select(surgeon_runs.c.caption_fixes).where(
                surgeon_runs.c.id == uuid.UUID(started.json()["id"])
            )
        ).scalar_one()
    assert fixes == {"0": "Hello"}
    assert worker.run_once()
    assert (
        client.get(f"/v1/surgeon/{started.json()['id']}", headers=auth).json()["status"]
        == "succeeded"
    )
