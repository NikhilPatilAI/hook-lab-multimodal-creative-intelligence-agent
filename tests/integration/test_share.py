"""Share links: unguessable, stored hashed, revocable, scoped, and the public view never carries
the creator's words."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import pytest
from sqlalchemy import Engine, select

from hooklab_core import share
from hooklab_core.db import repo
from hooklab_core.db.tables import share_links
from hooklab_core.queue import Queue
from hooklab_core.report import Report

from .helpers import make_video, make_workspace

pytestmark = pytest.mark.integration

BASE = Path(__file__).resolve().parents[2] / "evals" / "agent_scenarios" / "base_report.json"


def _report(engine: Engine, ws: uuid.UUID) -> tuple[uuid.UUID, Report]:
    report = Report.model_validate(json.loads(BASE.read_text(encoding="utf-8")))
    video = make_video(engine, ws, uuid.uuid4().hex)
    job = Queue(engine).enqueue(ws, video)
    with engine.begin() as conn:
        rid = repo.insert_report(conn, workspace_id=ws, video_id=video, job_id=job, report=report)
    return rid, report


def test_a_link_opens_the_public_view_and_stores_only_a_hash(pg_engine: Engine) -> None:
    ws = make_workspace(pg_engine)
    rid, report = _report(pg_engine, ws)
    token, link = share.create(pg_engine, ws, rid)
    assert len(token) >= 32
    with pg_engine.connect() as conn:
        stored = conn.execute(select(share_links.c.token_hash)).scalar_one()
    assert token not in stored

    view = share.public_report(pg_engine, token)
    assert view is not None
    assert view.score_status == report.score.status
    assert view.duration_s == report.timeline.video.duration_s
    assert view.dead_windows == sum(1 for e in report.timeline.evidence if e.kind == "dead_window")
    assert link.report_id == rid


def test_the_public_view_carries_no_transcript_or_on_screen_text(pg_engine: Engine) -> None:
    ws = make_workspace(pg_engine)
    rid, report = _report(pg_engine, ws)
    token, _ = share.create(pg_engine, ws, rid)
    view = share.public_report(pg_engine, token)
    assert view is not None
    dumped = json.dumps(
        [m.label + " " + m.detail for m in view.moments + view.timings] + [view.reason]
    )
    private = []
    if report.timeline.transcript is not None:
        private += [w.text for w in report.timeline.transcript.words if len(w.text) > 3]
    private += [line.text for line in report.timeline.ocr if len(line.text) > 3]
    assert private, "the base report should carry words to test with"
    assert not [p for p in private if p in dumped]


def test_revoked_and_unknown_tokens_look_the_same(pg_engine: Engine) -> None:
    ws = make_workspace(pg_engine)
    rid, _ = _report(pg_engine, ws)
    token, link = share.create(pg_engine, ws, rid)
    assert share.revoke(pg_engine, ws, link.id) is True
    assert share.public_report(pg_engine, token) is None
    assert share.public_report(pg_engine, "not-a-token") is None
    assert share.public_report(pg_engine, "x" * 500) is None
    assert share.list_links(pg_engine, ws, rid)[0].revoked_at is not None


def test_links_are_scoped_to_the_workspace(pg_engine: Engine) -> None:
    ws, other = make_workspace(pg_engine), make_workspace(pg_engine, "other")
    rid, _ = _report(pg_engine, ws)
    with pytest.raises(LookupError):
        share.create(pg_engine, other, rid)
    _, link = share.create(pg_engine, ws, rid)
    assert share.revoke(pg_engine, other, link.id) is False
    with pytest.raises(LookupError):
        share.list_links(pg_engine, other, rid)
