"""Public, read-only share links for a report (F10).

A link is an unguessable token (``secrets.token_urlsafe(24)``, 192 bits). Only its SHA-256 is
stored, like API keys, so the URL is shown once. A link can be revoked; a revoked or unknown
token looks the same to the public: not found.

The public view is a projection, not the report. It carries the score with its interval, the
model version, the out-of-distribution flag and the report's timestamped moments, whose labels
and details are written by code. It never carries the filename, the video, the transcript or
on-screen text: the creator's own words stay private unless they post them.
"""

from __future__ import annotations

import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from sqlalchemy import Engine, insert, select, update

from hooklab_core.auth import hash_token
from hooklab_core.db.tables import reports, share_links

MAX_MOMENTS: Final = 4
TIMING_KINDS: Final = ("first_word", "first_face", "first_text", "leading_silence")


@dataclass(frozen=True, slots=True)
class ShareLink:
    id: uuid.UUID
    report_id: uuid.UUID
    created_at: datetime
    revoked_at: datetime | None


@dataclass(frozen=True, slots=True)
class Moment:
    label: str
    t: float | None
    detail: str


@dataclass(frozen=True, slots=True)
class PublicReport:
    created_at: datetime
    score_status: str
    model_version: str | None
    value: float | None
    value_kind: str  # "hold_rate" or "percentile"
    interval_90: tuple[float, float] | None
    out_of_distribution: bool | None
    reason: str
    duration_s: float
    dead_windows: int
    moments: list[Moment]
    timings: list[Moment]


def new_share_token() -> tuple[str, str]:
    token = secrets.token_urlsafe(24)
    return token, hash_token(token)


def create(engine: Engine, workspace_id: uuid.UUID, report_id: uuid.UUID) -> tuple[str, ShareLink]:
    """A new link for a report of this workspace. Returns the token (shown once) and the row.
    Raises ``LookupError`` when the workspace has no such report."""
    token, digest = new_share_token()
    with engine.begin() as conn:
        owned = conn.execute(
            select(reports.c.id).where(
                reports.c.id == report_id, reports.c.workspace_id == workspace_id
            )
        ).one_or_none()
        if owned is None:
            raise LookupError("no such report")
        row = conn.execute(
            insert(share_links)
            .values(token_hash=digest, workspace_id=workspace_id, report_id=report_id)
            .returning(
                share_links.c.id,
                share_links.c.report_id,
                share_links.c.created_at,
                share_links.c.revoked_at,
            )
        ).one()
    return token, ShareLink(*row)


def list_links(engine: Engine, workspace_id: uuid.UUID, report_id: uuid.UUID) -> list[ShareLink]:
    """The report's links, newest first. Raises ``LookupError`` when the workspace has no such
    report, so another workspace's id is a 404 and not an empty list."""
    with engine.connect() as conn:
        owned = conn.execute(
            select(reports.c.id).where(
                reports.c.id == report_id, reports.c.workspace_id == workspace_id
            )
        ).one_or_none()
        if owned is None:
            raise LookupError("no such report")
        rows = conn.execute(
            select(
                share_links.c.id,
                share_links.c.report_id,
                share_links.c.created_at,
                share_links.c.revoked_at,
            )
            .where(share_links.c.workspace_id == workspace_id, share_links.c.report_id == report_id)
            .order_by(share_links.c.created_at.desc())
        ).all()
    return [ShareLink(*r) for r in rows]


def revoke(engine: Engine, workspace_id: uuid.UUID, link_id: uuid.UUID) -> bool:
    """Revoke a link of this workspace. False when there is no such link."""
    with engine.begin() as conn:
        found = conn.execute(
            select(share_links.c.revoked_at).where(
                share_links.c.id == link_id, share_links.c.workspace_id == workspace_id
            )
        ).one_or_none()
        if found is None:
            return False
        if found[0] is None:
            conn.execute(
                update(share_links)
                .where(share_links.c.id == link_id)
                .values(revoked_at=datetime.now().astimezone())
            )
    return True


def _moment(ev: dict[str, Any]) -> Moment:
    t = ev.get("t")
    return Moment(str(ev["label"]), None if t is None else float(t), str(ev["detail"]))


def _dead_stretches(dead: list[dict[str, Any]], window_s: float) -> list[Moment]:
    """Back-to-back dead windows as one stretch each, in time order. The text is generated here,
    never taken from the video, so it is safe on a public page."""
    starts = sorted(float(ev["t"]) for ev in dead if ev.get("t") is not None)
    spans: list[list[float]] = []
    for t in starts:
        if spans and t <= spans[-1][1] + 1e-6:
            spans[-1][1] = max(spans[-1][1], t + window_s)
        else:
            spans.append([t, t + window_s])
    return [
        Moment(
            "Nothing happens",
            start,
            f"No speech, no on-screen text, no face and almost no motion from {start:.1f} to "
            f"{end:.1f} s.",
        )
        for start, end in spans
    ]


def project(payload: dict[str, Any], created_at: datetime) -> PublicReport:
    """The public projection of a stored report payload."""
    score = payload["score"]
    timeline = payload["timeline"]
    evidence: list[dict[str, Any]] = timeline.get("evidence", [])
    dead = [ev for ev in evidence if ev["kind"] == "dead_window"]
    timings = [ev for ev in evidence if ev["kind"] in TIMING_KINDS]
    hold = score.get("hold_rate_5s")
    interval = score.get("interval_90")
    return PublicReport(
        created_at=created_at,
        score_status=score["status"],
        model_version=score.get("model_version"),
        value=hold if hold is not None else score.get("percentile"),
        value_kind="hold_rate" if hold is not None else "percentile",
        interval_90=None if interval is None else (float(interval[0]), float(interval[1])),
        out_of_distribution=score.get("out_of_distribution"),
        reason=score.get("reason", ""),
        duration_s=float(timeline["video"]["duration_s"]),
        dead_windows=len(dead),
        moments=_dead_stretches(dead, float(timeline.get("window_s", 0.5)))[:MAX_MOMENTS],
        timings=[_moment(ev) for ev in timings],
    )


def public_report(engine: Engine, token: str) -> PublicReport | None:
    """The projection behind a live link, or None for an unknown or revoked token."""
    if not token or len(token) > 64:
        return None
    with engine.connect() as conn:
        row = conn.execute(
            select(reports.c.payload, reports.c.created_at)
            .select_from(share_links.join(reports, reports.c.id == share_links.c.report_id))
            .where(
                share_links.c.token_hash == hash_token(token),
                share_links.c.revoked_at.is_(None),
            )
        ).one_or_none()
    return None if row is None else project(row[0], row[1])
