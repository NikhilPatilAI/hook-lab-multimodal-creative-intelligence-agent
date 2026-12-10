"""Reads and writes for accounts, videos, jobs and reports.

Every function that touches workspace data takes ``workspace_id`` and filters on it, so a token
for one workspace can never read another's rows (spec section 9, tested in tests/api).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import Connection, Engine, delete, insert, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError

from hooklab_core.db.tables import api_tokens, jobs, memberships, reports, users, videos, workspaces
from hooklab_core.report import Report


class EmailTaken(ValueError):
    """An account with this email already exists."""


@dataclass(frozen=True, slots=True)
class Principal:
    user_id: uuid.UUID
    workspace_id: uuid.UUID


@dataclass(frozen=True, slots=True)
class VideoRow:
    id: uuid.UUID
    workspace_id: uuid.UUID
    sha256: str
    filename: str
    size_bytes: int
    duration_s: float
    storage_key: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class JobView:
    id: uuid.UUID
    video_id: uuid.UUID
    kind: str
    status: str
    attempts: int
    max_attempts: int
    last_error: str | None
    report_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


def create_account(
    engine: Engine, *, email: str, password_hash: str, workspace_name: str
) -> Principal:
    """A user, their first workspace and an owner membership, in one transaction."""
    try:
        with engine.begin() as conn:
            user_id: uuid.UUID = conn.execute(
                insert(users).values(email=email, password_hash=password_hash).returning(users.c.id)
            ).scalar_one()
            workspace_id: uuid.UUID = conn.execute(
                insert(workspaces).values(name=workspace_name).returning(workspaces.c.id)
            ).scalar_one()
            conn.execute(
                insert(memberships).values(workspace_id=workspace_id, user_id=user_id, role="owner")
            )
    except IntegrityError as exc:
        raise EmailTaken(email) from exc
    return Principal(user_id=user_id, workspace_id=workspace_id)


def find_login(engine: Engine, email: str) -> tuple[uuid.UUID, str] | None:
    """The user id and password hash for an email, if the account exists."""
    with engine.connect() as conn:
        row = conn.execute(
            select(users.c.id, users.c.password_hash).where(users.c.email == email)
        ).one_or_none()
    return None if row is None else (row[0], row[1])


def primary_workspace(engine: Engine, user_id: uuid.UUID) -> uuid.UUID | None:
    with engine.connect() as conn:
        return conn.execute(
            select(memberships.c.workspace_id)
            .where(memberships.c.user_id == user_id)
            .order_by(memberships.c.created_at)
            .limit(1)
        ).scalar_one_or_none()


def store_token(engine: Engine, token_hash: str, principal: Principal, ttl_days: int) -> None:
    with engine.begin() as conn:
        conn.execute(
            insert(api_tokens).values(
                token_hash=token_hash,
                user_id=principal.user_id,
                workspace_id=principal.workspace_id,
                expires_at=text("now() + make_interval(days => :days)").bindparams(
                    days=int(ttl_days)
                ),
            )
        )


def principal_for_token(engine: Engine, token_hash: str) -> Principal | None:
    """The token's user and workspace, if it exists, has not expired and the user is still a
    member of that workspace."""
    with engine.connect() as conn:
        row = conn.execute(
            select(api_tokens.c.user_id, api_tokens.c.workspace_id)
            .join(
                memberships,
                (memberships.c.user_id == api_tokens.c.user_id)
                & (memberships.c.workspace_id == api_tokens.c.workspace_id),
            )
            .where(api_tokens.c.token_hash == token_hash, api_tokens.c.expires_at > text("now()"))
        ).one_or_none()
    return None if row is None else Principal(user_id=row[0], workspace_id=row[1])


def revoke_token(engine: Engine, token_hash: str) -> None:
    with engine.begin() as conn:
        conn.execute(delete(api_tokens).where(api_tokens.c.token_hash == token_hash))


def upsert_video(
    engine: Engine,
    workspace_id: uuid.UUID,
    *,
    sha256: str,
    filename: str,
    size_bytes: int,
    duration_s: float,
    storage_key: str,
) -> tuple[uuid.UUID, bool]:
    """The workspace's row for this file, created if new. Returns (video id, created)."""
    with engine.begin() as conn:
        created = conn.execute(
            pg_insert(videos)
            .values(
                workspace_id=workspace_id,
                sha256=sha256,
                filename=filename,
                size_bytes=size_bytes,
                duration_s=duration_s,
                storage_key=storage_key,
            )
            .on_conflict_do_nothing(constraint="uq_videos_workspace_sha256")
            .returning(videos.c.id)
        ).scalar_one_or_none()
        if created is not None:
            return created, True
        existing: uuid.UUID = conn.execute(
            select(videos.c.id).where(
                videos.c.workspace_id == workspace_id, videos.c.sha256 == sha256
            )
        ).scalar_one()
    return existing, False


def get_video(engine: Engine, workspace_id: uuid.UUID, video_id: uuid.UUID) -> VideoRow | None:
    with engine.connect() as conn:
        row = conn.execute(
            select(
                videos.c.id,
                videos.c.workspace_id,
                videos.c.sha256,
                videos.c.filename,
                videos.c.size_bytes,
                videos.c.duration_s,
                videos.c.storage_key,
                videos.c.created_at,
            ).where(videos.c.id == video_id, videos.c.workspace_id == workspace_id)
        ).one_or_none()
    return None if row is None else VideoRow(**row._mapping)


def get_job(engine: Engine, workspace_id: uuid.UUID, job_id: uuid.UUID) -> JobView | None:
    with engine.connect() as conn:
        row = conn.execute(
            select(
                jobs.c.id,
                jobs.c.video_id,
                jobs.c.kind,
                jobs.c.status,
                jobs.c.attempts,
                jobs.c.max_attempts,
                jobs.c.last_error,
                jobs.c.report_id,
                jobs.c.created_at,
                jobs.c.updated_at,
            ).where(jobs.c.id == job_id, jobs.c.workspace_id == workspace_id)
        ).one_or_none()
    return None if row is None else JobView(**row._mapping)


def insert_report(
    conn: Connection,
    *,
    workspace_id: uuid.UUID,
    video_id: uuid.UUID,
    job_id: uuid.UUID,
    report: Report,
) -> uuid.UUID:
    report_id: uuid.UUID = conn.execute(
        insert(reports)
        .values(
            workspace_id=workspace_id,
            video_id=video_id,
            job_id=job_id,
            report_version=report.report_version,
            payload=report.model_dump(mode="json"),
        )
        .returning(reports.c.id)
    ).scalar_one()
    return report_id


@dataclass(frozen=True, slots=True)
class ReportRow:
    id: uuid.UUID
    video_id: uuid.UUID
    job_id: uuid.UUID
    created_at: datetime
    payload: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ReportSummary:
    id: uuid.UUID
    video_id: uuid.UUID
    filename: str
    duration_s: float
    created_at: datetime
    score_status: str
    dead_windows: int


def get_report(engine: Engine, workspace_id: uuid.UUID, report_id: uuid.UUID) -> ReportRow | None:
    with engine.connect() as conn:
        row = conn.execute(
            select(
                reports.c.id,
                reports.c.video_id,
                reports.c.job_id,
                reports.c.created_at,
                reports.c.payload,
            ).where(reports.c.id == report_id, reports.c.workspace_id == workspace_id)
        ).one_or_none()
    if row is None:
        return None
    return ReportRow(
        id=row.id,
        video_id=row.video_id,
        job_id=row.job_id,
        created_at=row.created_at,
        payload=dict(row.payload),
    )


def list_reports(engine: Engine, workspace_id: uuid.UUID, limit: int = 50) -> list[ReportSummary]:
    """The workspace's newest reports first, with what a list row shows."""
    with engine.connect() as conn:
        rows = conn.execute(
            select(
                reports.c.id,
                reports.c.video_id,
                videos.c.filename,
                videos.c.duration_s,
                reports.c.created_at,
                reports.c.payload["score"]["status"].astext.label("score_status"),
                reports.c.payload["timeline"]["windows"].label("windows"),
            )
            .join(videos, videos.c.id == reports.c.video_id)
            .where(reports.c.workspace_id == workspace_id)
            .order_by(reports.c.created_at.desc())
            .limit(limit)
        ).all()
    return [
        ReportSummary(
            id=row.id,
            video_id=row.video_id,
            filename=row.filename,
            duration_s=row.duration_s,
            created_at=row.created_at,
            score_status=row.score_status or "unavailable",
            dead_windows=sum(1 for w in (row.windows or []) if w.get("dead")),
        )
        for row in rows
    ]
