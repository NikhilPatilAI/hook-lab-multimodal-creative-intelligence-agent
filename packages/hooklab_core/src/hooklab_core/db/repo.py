"""Reads and writes for accounts, videos, jobs and reports.

Every function that touches workspace data takes ``workspace_id`` and filters on it, so a token
for one workspace can never read another's rows (spec section 9, tested in tests/api).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import Connection, Engine, delete, insert, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError

from hooklab_core.db.tables import (
    agent_threads,
    api_keys,
    api_tokens,
    jobs,
    memberships,
    reports,
    users,
    videos,
    workspaces,
)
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


def user_login(engine: Engine, user_id: uuid.UUID) -> tuple[str, str] | None:
    """The email and password hash of a user, for re-confirming the password."""
    with engine.connect() as conn:
        row = conn.execute(
            select(users.c.email, users.c.password_hash).where(users.c.id == user_id)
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


def finished_analysis(
    engine: Engine, workspace_id: uuid.UUID, video_id: uuid.UUID
) -> uuid.UUID | None:
    """The newest succeeded analysis job of this video, so a re-upload opens its report instead
    of spending another analysis."""
    with engine.connect() as conn:
        found: uuid.UUID | None = conn.execute(
            select(jobs.c.id)
            .where(
                jobs.c.workspace_id == workspace_id,
                jobs.c.video_id == video_id,
                jobs.c.kind == "analyse",
                jobs.c.status == "succeeded",
                jobs.c.report_id.is_not(None),
            )
            .order_by(jobs.c.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
    return found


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


# MCP API keys (F9).


@dataclass(frozen=True, slots=True)
class ApiKeyRow:
    id: uuid.UUID
    name: str
    prefix: str
    created_at: datetime
    last_used_at: datetime | None


def create_api_key(
    engine: Engine, principal: Principal, name: str, key_hash: str, prefix: str
) -> ApiKeyRow:
    with engine.begin() as conn:
        row = conn.execute(
            insert(api_keys)
            .values(
                workspace_id=principal.workspace_id,
                user_id=principal.user_id,
                name=name,
                prefix=prefix,
                key_hash=key_hash,
            )
            .returning(
                api_keys.c.id,
                api_keys.c.name,
                api_keys.c.prefix,
                api_keys.c.created_at,
                api_keys.c.last_used_at,
            )
        ).one()
    return ApiKeyRow(*row)


def list_api_keys(engine: Engine, workspace_id: uuid.UUID) -> list[ApiKeyRow]:
    with engine.connect() as conn:
        rows = conn.execute(
            select(
                api_keys.c.id,
                api_keys.c.name,
                api_keys.c.prefix,
                api_keys.c.created_at,
                api_keys.c.last_used_at,
            )
            .where(api_keys.c.workspace_id == workspace_id, api_keys.c.revoked_at.is_(None))
            .order_by(api_keys.c.created_at.desc())
        ).all()
    return [ApiKeyRow(*row) for row in rows]


def revoke_api_key(engine: Engine, workspace_id: uuid.UUID, key_id: uuid.UUID) -> bool:
    with engine.begin() as conn:
        result = conn.execute(
            update(api_keys)
            .where(
                api_keys.c.id == key_id,
                api_keys.c.workspace_id == workspace_id,
                api_keys.c.revoked_at.is_(None),
            )
            .values(revoked_at=text("now()"))
        )
    return result.rowcount == 1


def principal_for_api_key(engine: Engine, key_hash: str) -> Principal | None:
    """The key's user and workspace if the key is live and the user is still a member. Marks the
    key as used."""
    with engine.begin() as conn:
        row = conn.execute(
            update(api_keys)
            .where(
                api_keys.c.key_hash == key_hash,
                api_keys.c.revoked_at.is_(None),
                select(memberships.c.user_id)
                .where(
                    memberships.c.user_id == api_keys.c.user_id,
                    memberships.c.workspace_id == api_keys.c.workspace_id,
                )
                .exists(),
            )
            .values(last_used_at=text("now()"))
            .returning(api_keys.c.user_id, api_keys.c.workspace_id)
        ).one_or_none()
    return None if row is None else Principal(user_id=row[0], workspace_id=row[1])


# Agent threads (F8): one row per analyze run or chat conversation, for workspace scoping.


@dataclass(frozen=True, slots=True)
class AgentThreadRow:
    id: uuid.UUID
    report_id: uuid.UUID
    kind: str
    status: str
    created_at: datetime
    updated_at: datetime


def create_agent_thread(
    engine: Engine, workspace_id: uuid.UUID, report_id: uuid.UUID, kind: str
) -> uuid.UUID:
    with engine.begin() as conn:
        thread_id: uuid.UUID = conn.execute(
            insert(agent_threads)
            .values(workspace_id=workspace_id, report_id=report_id, kind=kind, status="running")
            .returning(agent_threads.c.id)
        ).scalar_one()
    return thread_id


def get_agent_thread(
    engine: Engine, workspace_id: uuid.UUID, thread_id: uuid.UUID
) -> AgentThreadRow | None:
    with engine.connect() as conn:
        row = conn.execute(
            select(
                agent_threads.c.id,
                agent_threads.c.report_id,
                agent_threads.c.kind,
                agent_threads.c.status,
                agent_threads.c.created_at,
                agent_threads.c.updated_at,
            ).where(agent_threads.c.id == thread_id, agent_threads.c.workspace_id == workspace_id)
        ).one_or_none()
    return None if row is None else AgentThreadRow(*row)


def claim_agent_thread(
    engine: Engine, workspace_id: uuid.UUID, thread_id: uuid.UUID, expected: str
) -> bool:
    """Atomically move a thread from ``expected`` to running. False when another request got
    there first (or the thread is not in that state), so a run is never driven twice at once."""
    with engine.begin() as conn:
        claimed = conn.execute(
            update(agent_threads)
            .where(
                agent_threads.c.id == thread_id,
                agent_threads.c.workspace_id == workspace_id,
                agent_threads.c.status == expected,
            )
            .values(status="running", updated_at=text("now()"))
            .returning(agent_threads.c.id)
        ).first()
    return claimed is not None


def set_agent_thread_status(engine: Engine, thread_id: uuid.UUID, status: str) -> None:
    with engine.begin() as conn:
        conn.execute(
            update(agent_threads)
            .where(agent_threads.c.id == thread_id)
            .values(status=status, updated_at=text("now()"))
        )


def list_agent_threads(
    engine: Engine, workspace_id: uuid.UUID, report_id: uuid.UUID
) -> list[AgentThreadRow]:
    with engine.connect() as conn:
        rows = conn.execute(
            select(
                agent_threads.c.id,
                agent_threads.c.report_id,
                agent_threads.c.kind,
                agent_threads.c.status,
                agent_threads.c.created_at,
                agent_threads.c.updated_at,
            )
            .where(
                agent_threads.c.workspace_id == workspace_id,
                agent_threads.c.report_id == report_id,
            )
            .order_by(agent_threads.c.created_at.desc())
            .limit(20)
        ).all()
    return [AgentThreadRow(*row) for row in rows]
