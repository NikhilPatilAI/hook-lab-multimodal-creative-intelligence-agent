"""The usage meter adds up the rupee ledger for this month and workspace only, and the cost
preview shows a median only once enough runs were measured."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import Engine, insert

from hooklab_core.billing.usage import MIN_RUNS, usage
from hooklab_core.db.tables import llm_calls
from hooklab_core.queue import Queue

from .helpers import make_video, make_workspace

pytestmark = pytest.mark.integration


def _call(
    engine: Engine,
    ws: uuid.UUID,
    run_id: str,
    task: str,
    inr: float,
    when: datetime | None = None,
) -> None:
    values: dict[str, object] = {
        "workspace_id": ws,
        "run_id": run_id,
        "task": task,
        "model": "test/model",
        "input_tokens": 10,
        "output_tokens": 10,
        "cost_inr": inr,
        "cached": False,
        "status": "ok",
    }
    if when is not None:
        values["created_at"] = when
    with engine.begin() as conn:
        conn.execute(insert(llm_calls).values(**values))


def test_the_meter_counts_this_workspace_and_this_month(pg_engine: Engine) -> None:
    ws, other = make_workspace(pg_engine), make_workspace(pg_engine, "other")
    _call(pg_engine, ws, "r1", "diagnose", 1.25)
    _call(pg_engine, ws, "r1", "ask_context", 0.25)
    _call(pg_engine, ws, "r2", "rewrite", 0.5)
    _call(pg_engine, ws, "old", "chat", 9.0, datetime.now(UTC) - timedelta(days=45))
    _call(pg_engine, other, "x", "chat", 7.0)
    Queue(pg_engine).enqueue_analysis(ws, make_video(pg_engine, ws))

    got = usage(pg_engine, ws, llm_cap_inr=500.0, run_cap_inr=5.0)
    assert got.plan.name == "free"
    assert got.llm_spent_inr == 2.0
    assert got.llm_by_task == {"diagnose": 1.25, "ask_context": 0.25, "rewrite": 0.5}
    assert got.llm_cap_inr == 500.0
    meters = {m.metric: (m.used, m.limit) for m in got.meters}
    assert meters == {"analyses": (1, 5), "surgeon_runs": (0, 3)}


def test_a_preview_appears_only_with_enough_measured_runs(pg_engine: Engine) -> None:
    ws = make_workspace(pg_engine)
    for i in range(MIN_RUNS - 1):
        _call(pg_engine, ws, f"s{i}", "rewrite", 0.4 + i * 0.1)
    by_kind = {p.kind: p for p in usage(pg_engine, ws, llm_cap_inr=1.0, run_cap_inr=5.0).previews}
    assert by_kind["script"].median_inr is None
    assert by_kind["script"].runs == MIN_RUNS - 1
    assert by_kind["script"].cap_inr == 5.0

    _call(pg_engine, ws, "s-last", "rewrite", 2.0)
    by_kind = {p.kind: p for p in usage(pg_engine, ws, llm_cap_inr=1.0, run_cap_inr=5.0).previews}
    # runs cost 0.4, 0.5, 0.6, 0.7, 2.0: the median is 0.6
    assert by_kind["script"].median_inr == 0.6
    assert by_kind["agent"].median_inr is None
