"""The usage meter and the cost preview, both from measured rows only.

* Analyses and Hook Surgeon runs are counted from the job table, against the plan's quota.
* Rupees come from the LLM ledger (``llm_calls``): provider token counts times the model's price,
  written when each call returns. The analysis itself calls no paid API (``tier1.json``: CPU
  only), so it costs Rs 0 in this meter; server compute is not metered per video yet.
* The preview for an LLM run is the median rupee cost of that kind of run over the last 30 days,
  shown only when at least ``MIN_RUNS`` such runs exist. Otherwise only the hard cap is shown.
"""

from __future__ import annotations

import statistics
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Final, Literal

from sqlalchemy import Engine, func, select

from hooklab_core.billing.plans import Metric, Plan, billing_month
from hooklab_core.billing.quota import usage_counts, workspace_plan
from hooklab_core.db.tables import llm_calls

RunKind = Literal["agent", "chat", "script"]
RUN_KINDS: Final[tuple[RunKind, ...]] = ("agent", "chat", "script")
MIN_RUNS: Final = 5
WINDOW: Final = timedelta(days=30)


@dataclass(frozen=True, slots=True)
class Meter:
    metric: Metric
    used: int
    limit: int


@dataclass(frozen=True, slots=True)
class Preview:
    kind: RunKind
    median_inr: float | None  # None: fewer than MIN_RUNS measured runs
    runs: int
    cap_inr: float


@dataclass(frozen=True, slots=True)
class Usage:
    plan: Plan
    period_start: datetime
    period_end: datetime
    meters: list[Meter]
    llm_spent_inr: float
    llm_cap_inr: float
    llm_by_task: dict[str, float]
    previews: list[Preview]


def _kind(tasks: set[str]) -> RunKind | None:
    if "rewrite" in tasks:
        return "script"
    if "diagnose" in tasks or "ask_context" in tasks:
        return "agent"
    if "chat" in tasks:
        return "chat"
    return None


def previews(engine: Engine, *, run_cap_inr: float, now: datetime | None = None) -> list[Preview]:
    """Median cost per kind of LLM run, across all workspaces (an aggregate of costs only)."""
    since = (now or datetime.now(UTC)) - WINDOW
    with engine.connect() as conn:
        rows = conn.execute(
            select(llm_calls.c.run_id, llm_calls.c.task, llm_calls.c.cost_inr).where(
                llm_calls.c.created_at >= since
            )
        ).all()
    tasks: dict[str, set[str]] = defaultdict(set)
    cost: dict[str, float] = defaultdict(float)
    for run_id, task, inr in rows:
        tasks[run_id].add(task)
        cost[run_id] += float(inr)
    per_kind: dict[RunKind, list[float]] = defaultdict(list)
    for run_id, seen in tasks.items():
        kind = _kind(seen)
        if kind is not None:
            per_kind[kind].append(cost[run_id])
    out: list[Preview] = []
    for name in RUN_KINDS:
        runs = per_kind.get(name, [])
        median = round(statistics.median(runs), 2) if len(runs) >= MIN_RUNS else None
        out.append(Preview(name, median, len(runs), run_cap_inr))
    return out


def usage(
    engine: Engine,
    workspace_id: uuid.UUID,
    *,
    llm_cap_inr: float,
    run_cap_inr: float,
    now: datetime | None = None,
) -> Usage:
    plan = workspace_plan(engine, workspace_id)
    start, end = billing_month(now)
    counts = usage_counts(engine, workspace_id)
    with engine.connect() as conn:
        rows = conn.execute(
            select(llm_calls.c.task, func.coalesce(func.sum(llm_calls.c.cost_inr), 0.0))
            .where(llm_calls.c.workspace_id == workspace_id, llm_calls.c.created_at >= start)
            .group_by(llm_calls.c.task)
        ).all()
    by_task = {str(task): round(float(inr), 2) for task, inr in rows}
    return Usage(
        plan=plan,
        period_start=start,
        period_end=end,
        meters=[Meter(m, counts[m], plan.limit(m)) for m in ("analyses", "surgeon_runs")],
        llm_spent_inr=round(sum(by_task.values()), 2),
        llm_cap_inr=llm_cap_inr,
        llm_by_task=by_task,
        previews=previews(engine, run_cap_inr=run_cap_inr, now=now),
    )
