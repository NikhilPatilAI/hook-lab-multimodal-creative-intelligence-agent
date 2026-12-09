"""Every table, declared once with SQLAlchemy Core. Alembic migrations must match these exactly
(``tests/integration/test_db_schema.py`` checks it)."""

from __future__ import annotations

from typing import Final

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    Double,
    ForeignKey,
    Identity,
    Index,
    Integer,
    MetaData,
    PrimaryKeyConstraint,
    Table,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB

metadata: Final = MetaData(
    naming_convention={
        "pk": "pk_%(table_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "ix": "ix_%(table_name)s_%(column_0_name)s",
    }
)

JOB_STATUSES: Final = ("queued", "running", "succeeded", "failed", "dead")
TERMINAL_STATUSES: Final = frozenset({"succeeded", "failed", "dead"})


def _id() -> Column[object]:
    return Column("id", Uuid, primary_key=True, server_default=text("gen_random_uuid()"))


def _created() -> Column[object]:
    return Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now())


users: Final = Table(
    "users",
    metadata,
    _id(),
    Column("email", Text, nullable=False, unique=True),
    Column("password_hash", Text, nullable=False),
    _created(),
)

workspaces: Final = Table(
    "workspaces",
    metadata,
    _id(),
    Column("name", Text, nullable=False),
    _created(),
)

memberships: Final = Table(
    "memberships",
    metadata,
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("user_id", Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("role", Text, nullable=False),
    _created(),
    PrimaryKeyConstraint("workspace_id", "user_id"),
    CheckConstraint("role IN ('owner', 'member')", name="role"),
)

api_tokens: Final = Table(
    "api_tokens",
    metadata,
    Column("token_hash", Text, primary_key=True),
    Column("user_id", Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    _created(),
)

videos: Final = Table(
    "videos",
    metadata,
    _id(),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("sha256", Text, nullable=False),
    Column("filename", Text, nullable=False),
    Column("size_bytes", BigInteger, nullable=False),
    Column("duration_s", Double, nullable=False),
    Column("storage_key", Text, nullable=False),
    _created(),
    UniqueConstraint("workspace_id", "sha256", name="uq_videos_workspace_sha256"),
)

jobs: Final = Table(
    "jobs",
    metadata,
    _id(),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("video_id", Uuid, ForeignKey("videos.id", ondelete="CASCADE"), nullable=False),
    Column("kind", Text, nullable=False),
    Column("status", Text, nullable=False, server_default="queued"),
    Column("attempts", Integer, nullable=False, server_default="0"),
    Column("max_attempts", Integer, nullable=False),
    Column("run_after", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("locked_by", Text),
    Column("locked_at", DateTime(timezone=True)),
    Column("heartbeat_at", DateTime(timezone=True)),
    Column("last_error", Text),
    Column("report_id", Uuid),
    _created(),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    CheckConstraint(
        "status IN ('queued', 'running', 'succeeded', 'failed', 'dead')", name="status"
    ),
    Index("ix_jobs_claim", "run_after", postgresql_where=text("status = 'queued'")),
    Index("ix_jobs_workspace_id", "workspace_id", "created_at"),
)

job_events: Final = Table(
    "job_events",
    metadata,
    Column("id", BigInteger, Identity(always=True), primary_key=True),
    Column("job_id", Uuid, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
    Column("stage", Text, nullable=False),
    Column("status", Text, nullable=False),
    Column("detail", Text, nullable=False, server_default=""),
    _created(),
    Index("ix_job_events_job_id", "job_id", "id"),
)

stage_results: Final = Table(
    "stage_results",
    metadata,
    Column("video_sha256", Text, nullable=False),
    Column("stage", Text, nullable=False),
    Column("version", Text, nullable=False),
    Column("payload", JSONB, nullable=False),
    _created(),
    PrimaryKeyConstraint("video_sha256", "stage", "version"),
)

reports: Final = Table(
    "reports",
    metadata,
    _id(),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("video_id", Uuid, ForeignKey("videos.id", ondelete="CASCADE"), nullable=False),
    Column("job_id", Uuid, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
    Column("report_version", Text, nullable=False),
    Column("payload", JSONB, nullable=False),
    _created(),
    Index("ix_reports_workspace_id", "workspace_id", "created_at"),
)
