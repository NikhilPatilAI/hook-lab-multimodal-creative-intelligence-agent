"""Hook Arena: polls from Hook Surgeon and Script Doctor runs, blind pairwise votes, results,
the Goodhart check and preference pairs."""

from __future__ import annotations

import dataclasses
import json
import uuid
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, select, update

from hooklab_core.arena import service as arena
from hooklab_core.db import repo
from hooklab_core.db.tables import arena_polls, surgeon_runs
from hooklab_core.queue import Queue
from hooklab_core.report import Report
from hooklab_core.script import store as script_store

from .helpers import make_video, make_workspace

pytestmark = pytest.mark.integration

BASE = Path(__file__).resolve().parents[2] / "evals" / "agent_scenarios" / "base_report.json"


def _variant(vid: str, score: float, *, proven: bool, file: str | None) -> dict[str, Any]:
    return {
        "id": vid,
        "edits": [],
        "labels": [f"Edit {vid}"],
        "descriptions": ["secret description"],
        "score": score,
        "gain": None,
        "out_of_distribution": False,
        "proven": proven,
        "error": None,
        "file": file,
    }


def _surgeon_run(engine: Engine, ws: uuid.UUID) -> uuid.UUID:
    report = Report.model_validate(json.loads(BASE.read_text(encoding="utf-8")))
    video = make_video(engine, ws, uuid.uuid4().hex)
    job = Queue(engine).enqueue(ws, video)
    with engine.begin() as conn:
        rid = repo.insert_report(conn, workspace_id=ws, video_id=video, job_id=job, report=report)
        run_id: uuid.UUID = conn.execute(
            surgeon_runs.insert()
            .values(
                workspace_id=ws,
                report_id=rid,
                video_id=video,
                job_id=job,
                result={
                    "version": "surgeon-1",
                    "status": "ok",
                    "reason": "",
                    "noise_margin": 3.8,
                    "original": {"score": 46.2, "interval_90": [20, 70], "file": "original.mp4"},
                    "variants": [
                        _variant("v1", 50.0, proven=False, file="v1.mp4"),
                        _variant("v2", 63.9, proven=True, file="v2.mp4"),
                        _variant("v3", 55.0, proven=False, file=None),  # no proxy: skipped
                        _variant("v4", 52.0, proven=False, file="v4.mp4"),
                        _variant("v5", 51.0, proven=False, file="v5.mp4"),
                    ],
                    "recommended": "v2",
                },
            )
            .returning(surgeon_runs.c.id)
        ).scalar_one()
    return run_id


def _script_run(engine: Engine, ws: uuid.UUID) -> uuid.UUID:
    result = {
        "hook": "Aaj main aapko ek trick bataunga",
        "rewrites": [
            {"text": "Ye trick 90% log nahi jaante", "beats_original": True},
            {"text": "Ruko, ye galti mat karna", "beats_original": False},
            {"text": "Ek second mein seekh lo", "beats_original": True},
            {"text": "Sabse aasaan tareeka", "beats_original": False},
        ],
    }
    return script_store.save_run(engine, ws, None, "script", result)


def test_a_surgeon_poll_keeps_the_original_and_the_best_variants_with_proxies(
    pg_engine: Engine,
) -> None:
    ws = make_workspace(pg_engine)
    token, poll = arena.create_from_surgeon(pg_engine, ws, _surgeon_run(pg_engine, ws))
    assert len(token) >= 32
    assert [i.role for i in poll.items] == ["original", "variant", "variant", "variant"]
    assert poll.items[1].file == "v2.mp4"  # the proven edit comes first
    assert poll.items[1].proven
    assert [i.file for i in poll.items] == ["original.mp4", "v2.mp4", "v4.mp4", "v5.mp4"]
    with pg_engine.connect() as conn:
        stored = conn.execute(select(arena_polls.c.token_hash)).scalar_one()
    assert token not in stored


def test_the_public_poll_is_blind(pg_engine: Engine) -> None:
    ws = make_workspace(pg_engine)
    token, _ = arena.create_from_surgeon(pg_engine, ws, _surgeon_run(pg_engine, ws))
    public = arena.public_poll(pg_engine, token)
    assert public is not None
    dumped = json.dumps([dataclasses.asdict(i) for i in public.items])
    for leak in ("Edit v2", "secret description", "63.9", "proven", "original", "v2"):
        assert leak not in dumped
    assert [i.kind for i in public.items] == ["video"] * 4
    assert arena.public_poll(pg_engine, "nope" * 10) is None


def test_voting_walks_every_pair_once_per_voter(pg_engine: Engine) -> None:
    ws = make_workspace(pg_engine)
    token, poll = arena.create_from_script(pg_engine, ws, _script_run(pg_engine, ws))
    assert [i.role for i in poll.items] == ["original", "rewrite", "rewrite", "rewrite"]
    assert poll.items[1].text == "Ye trick 90% log nahi jaante"  # beats_original first
    seen = set()
    while (pair := arena.next_pair(pg_engine, token, "voter-a")) is not None:
        left, right = pair
        assert (min(left, right), max(left, right)) not in seen
        seen.add((min(left, right), max(left, right)))
        arena.vote(pg_engine, token, "voter-a", left, right, max(left, right))
    assert len(seen) == 6  # 4 items, 6 pairs
    with pytest.raises(arena.VoteError, match="already"):
        arena.vote(pg_engine, token, "voter-a", 0, 1, 1)
    with pytest.raises(arena.VoteError):
        arena.vote(pg_engine, token, "voter-b", 0, 9, 0)
    with pytest.raises(arena.VoteError):
        arena.vote(pg_engine, token, "voter-b", 0, 1, 2)


def test_results_rank_items_and_measure_agreement(pg_engine: Engine) -> None:
    ws = make_workspace(pg_engine)
    token, poll = arena.create_from_script(pg_engine, ws, _script_run(pg_engine, ws))
    for voter in ("a", "b", "c", "d"):
        arena.vote(pg_engine, token, voter, 0, 1, 1)
        arena.vote(pg_engine, token, voter, 1, 2, 1)
    arena.vote(pg_engine, token, "e", 0, 1, 0)
    arena.vote(pg_engine, token, "e", 2, 3, None)  # a skip is not a vote
    result = arena.results(pg_engine, ws, poll.id, resamples=200)
    assert result is not None
    assert result.votes == 9
    assert result.skips == 1
    assert result.voters == 5
    by_item = {row.item: row for row in result.beat_original}
    assert by_item[1].chance > 0.5
    assert by_item[1].votes == 5
    assert result.alpha_units == 2
    assert result.votes_needed_60_40 == 97
    assert arena.results(pg_engine, make_workspace(pg_engine), poll.id) is None


def test_a_closed_poll_takes_no_votes_and_others_cannot_close_it(pg_engine: Engine) -> None:
    ws = make_workspace(pg_engine)
    token, poll = arena.create_from_script(pg_engine, ws, _script_run(pg_engine, ws))
    assert not arena.close_poll(pg_engine, make_workspace(pg_engine), poll.id)
    assert arena.close_poll(pg_engine, ws, poll.id)
    with pytest.raises(arena.VoteError, match="closed"):
        arena.vote(pg_engine, token, "a", 0, 1, 1)
    assert arena.next_pair(pg_engine, token, "a") is None


def test_polls_need_a_finished_run_of_this_workspace(pg_engine: Engine) -> None:
    ws = make_workspace(pg_engine)
    other = make_workspace(pg_engine)
    run = _surgeon_run(pg_engine, ws)
    with pytest.raises(LookupError):
        arena.create_from_surgeon(pg_engine, other, run)
    with pytest.raises(LookupError):
        arena.create_from_script(pg_engine, other, _script_run(pg_engine, ws))
    with pg_engine.begin() as conn:
        conn.execute(update(surgeon_runs).values(result=None))
    with pytest.raises(ValueError, match="finished"):
        arena.create_from_surgeon(pg_engine, ws, run)


def test_media_names_only_resolve_inside_their_poll(pg_engine: Engine) -> None:
    ws = make_workspace(pg_engine)
    run = _surgeon_run(pg_engine, ws)
    token, _ = arena.create_from_surgeon(pg_engine, ws, run)
    assert arena.public_media(pg_engine, token, 1) == (run, "v2.mp4")
    assert arena.public_media(pg_engine, token, 9) is None
    script_token, _ = arena.create_from_script(pg_engine, ws, _script_run(pg_engine, ws))
    assert arena.public_media(pg_engine, script_token, 0) is None


def test_goodhart_summary_and_preference_pairs(pg_engine: Engine) -> None:
    ws = make_workspace(pg_engine)
    token, _ = arena.create_from_surgeon(pg_engine, ws, _surgeon_run(pg_engine, ws))
    for voter, winner in (("a", 1), ("b", 1), ("c", 0)):
        arena.vote(pg_engine, token, voter, 0, 1, winner)
    summary = arena.goodhart_summary(pg_engine)
    assert summary["proven_edit"]["votes"] == 3
    assert summary["proven_edit"]["preferred"] == 2
    assert summary["proven_edit"]["polls"] == 1
    assert 0.0 <= summary["proven_edit"]["ci_low"] <= 2 / 3 <= summary["proven_edit"]["ci_high"]

    stoken, _ = arena.create_from_script(pg_engine, ws, _script_run(pg_engine, ws))
    arena.vote(pg_engine, stoken, "a", 0, 1, 1)
    arena.vote(pg_engine, stoken, "b", 1, 0, 1)
    arena.vote(pg_engine, stoken, "c", 0, 2, 0)
    arena.vote(pg_engine, stoken, "d", 0, 2, 2)  # a tie: no pair
    pairs = arena.preferences(pg_engine, ws)
    assert pairs == [
        {
            "prompt": "Rewrite the opening line of a short video: Aaj main aapko ek trick bataunga",
            "chosen": "Ye trick 90% log nahi jaante",
            "rejected": "Aaj main aapko ek trick bataunga",
            "votes": "2-0",
            "source": "arena",
        }
    ]
    assert arena.preferences(pg_engine, make_workspace(pg_engine)) == []
