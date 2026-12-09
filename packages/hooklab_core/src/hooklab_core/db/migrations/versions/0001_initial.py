"""Accounts, videos, the job queue, job events, the stage cache and reports.

Revision ID: 0001
Revises:
Create Date: 2026-12-09
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def _id() -> sa.Column[object]:
    return sa.Column("id", sa.Uuid, server_default=sa.text("gen_random_uuid()"), nullable=False)


def _created() -> sa.Column[object]:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def _fk(table: str, column: str, target: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column], [f"{target}.id"], name=f"fk_{table}_{column}_{target}", ondelete="CASCADE"
    )


def upgrade() -> None:
    op.create_table(
        "users",
        _id(),
        sa.Column("email", sa.Text, nullable=False),
        sa.Column("password_hash", sa.Text, nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    op.create_table(
        "workspaces",
        _id(),
        sa.Column("name", sa.Text, nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("id", name="pk_workspaces"),
    )
    op.create_table(
        "memberships",
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("user_id", sa.Uuid, nullable=False),
        sa.Column("role", sa.Text, nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("workspace_id", "user_id", name="pk_memberships"),
        sa.CheckConstraint("role IN ('owner', 'member')", name="ck_memberships_role"),
        _fk("memberships", "workspace_id", "workspaces"),
        _fk("memberships", "user_id", "users"),
    )
    op.create_table(
        "api_tokens",
        sa.Column("token_hash", sa.Text, nullable=False),
        sa.Column("user_id", sa.Uuid, nullable=False),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("token_hash", name="pk_api_tokens"),
        _fk("api_tokens", "user_id", "users"),
        _fk("api_tokens", "workspace_id", "workspaces"),
    )
    op.create_table(
        "videos",
        _id(),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("sha256", sa.Text, nullable=False),
        sa.Column("filename", sa.Text, nullable=False),
        sa.Column("size_bytes", sa.BigInteger, nullable=False),
        sa.Column("duration_s", sa.Double, nullable=False),
        sa.Column("storage_key", sa.Text, nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("id", name="pk_videos"),
        sa.UniqueConstraint("workspace_id", "sha256", name="uq_videos_workspace_sha256"),
        _fk("videos", "workspace_id", "workspaces"),
    )
    op.create_table(
        "jobs",
        _id(),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("video_id", sa.Uuid, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("status", sa.Text, server_default="queued", nullable=False),
        sa.Column("attempts", sa.Integer, server_default="0", nullable=False),
        sa.Column("max_attempts", sa.Integer, nullable=False),
        sa.Column(
            "run_after", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("locked_by", sa.Text),
        sa.Column("locked_at", sa.DateTime(timezone=True)),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.Text),
        sa.Column("report_id", sa.Uuid),
        _created(),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_jobs"),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed', 'dead')",
            name="ck_jobs_status",
        ),
        _fk("jobs", "workspace_id", "workspaces"),
        _fk("jobs", "video_id", "videos"),
    )
    op.create_index(
        "ix_jobs_claim", "jobs", ["run_after"], postgresql_where=sa.text("status = 'queued'")
    )
    op.create_index("ix_jobs_workspace_id", "jobs", ["workspace_id", "created_at"])
    op.create_table(
        "job_events",
        sa.Column("id", sa.BigInteger, sa.Identity(always=True), nullable=False),
        sa.Column("job_id", sa.Uuid, nullable=False),
        sa.Column("stage", sa.Text, nullable=False),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("detail", sa.Text, server_default="", nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("id", name="pk_job_events"),
        _fk("job_events", "job_id", "jobs"),
    )
    op.create_index("ix_job_events_job_id", "job_events", ["job_id", "id"])
    op.create_table(
        "stage_results",
        sa.Column("video_sha256", sa.Text, nullable=False),
        sa.Column("stage", sa.Text, nullable=False),
        sa.Column("version", sa.Text, nullable=False),
        sa.Column("payload", JSONB, nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("video_sha256", "stage", "version", name="pk_stage_results"),
    )
    op.create_table(
        "reports",
        _id(),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("video_id", sa.Uuid, nullable=False),
        sa.Column("job_id", sa.Uuid, nullable=False),
        sa.Column("report_version", sa.Text, nullable=False),
        sa.Column("payload", JSONB, nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("id", name="pk_reports"),
        _fk("reports", "workspace_id", "workspaces"),
        _fk("reports", "video_id", "videos"),
        _fk("reports", "job_id", "jobs"),
    )
    op.create_index("ix_reports_workspace_id", "reports", ["workspace_id", "created_at"])


def downgrade() -> None:
    for table in (
        "reports",
        "stage_results",
        "job_events",
        "jobs",
        "videos",
        "api_tokens",
        "memberships",
        "workspaces",
        "users",
    ):
        op.drop_table(table)
