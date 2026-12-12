"""Quotas, enforced in Postgres.

``reserve`` runs inside the transaction that inserts the job: it takes a per-workspace advisory
lock, counts this month's jobs of the metered kind and raises ``QuotaExceeded`` at the limit.
Two parallel uploads therefore queue on the lock and the second sees the first one's job, so the
count can never overshoot. A job that failed, died or was cancelled does not count.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Final

from sqlalchemy import Connection, Engine, func, select, text, update

from hooklab_core.billing.plans import IST, PLANS, Metric, Plan, billing_month, get_plan
from hooklab_core.db.tables import jobs, workspaces

KINDS: Final[dict[Metric, str]] = {"analyses": "analyse", "surgeon_runs": "surgeon"}
COUNTED: Final = ("queued", "running", "succeeded")


@dataclass
class QuotaExceeded(Exception):  # not frozen: Python sets __traceback__ on exceptions
    metric: Metric
    limit: int
    plan: str
    resets_at: datetime

    def __str__(self) -> str:
        what = "analyses" if self.metric == "analyses" else "Hook Surgeon runs"
        day = self.resets_at.astimezone(IST).strftime("%d %b").lstrip("0")
        return (
            f"You have used all {self.limit} {what} on the {self.plan} plan this month. "
            f"They reset on {day}."
        )


def _plan(conn: Connection, workspace_id: uuid.UUID) -> Plan:
    name = conn.execute(
        select(workspaces.c.plan).where(workspaces.c.id == workspace_id)
    ).scalar_one_or_none()
    return get_plan(name or "free")


def _count(conn: Connection, workspace_id: uuid.UUID, metric: Metric, start: datetime) -> int:
    return int(
        conn.execute(
            select(func.count())
            .select_from(jobs)
            .where(
                jobs.c.workspace_id == workspace_id,
                jobs.c.kind == KINDS[metric],
                jobs.c.status.in_(COUNTED),
                jobs.c.created_at >= start,
            )
        ).scalar_one()
    )


def reserve(conn: Connection, workspace_id: uuid.UUID, metric: Metric) -> None:
    """Raise ``QuotaExceeded`` if one more ``metric`` this month is over the plan's limit.
    Call it inside the transaction that inserts the job; the lock holds until it commits."""
    conn.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"),
        {"k": f"quota:{workspace_id}"},
    )
    plan = _plan(conn, workspace_id)
    start, end = billing_month()
    if _count(conn, workspace_id, metric, start) >= plan.limit(metric):
        raise QuotaExceeded(metric, plan.limit(metric), plan.label, end)


def check(engine: Engine, workspace_id: uuid.UUID, metric: Metric) -> None:
    """The same test without holding a lock: a cheap early answer before a large upload."""
    with engine.connect() as conn:
        plan = _plan(conn, workspace_id)
        start, end = billing_month()
        if _count(conn, workspace_id, metric, start) >= plan.limit(metric):
            raise QuotaExceeded(metric, plan.limit(metric), plan.label, end)


def workspace_plan(engine: Engine, workspace_id: uuid.UUID) -> Plan:
    with engine.connect() as conn:
        return _plan(conn, workspace_id)


def set_plan(engine: Engine, workspace_id: uuid.UUID, name: str) -> None:
    if name not in PLANS:
        raise ValueError(f"unknown plan {name!r}")
    with engine.begin() as conn:
        conn.execute(update(workspaces).where(workspaces.c.id == workspace_id).values(plan=name))


def usage_counts(engine: Engine, workspace_id: uuid.UUID) -> dict[Metric, int]:
    start, _ = billing_month()
    with engine.connect() as conn:
        return {m: _count(conn, workspace_id, m, start) for m in KINDS}
