"""Hook Surgeon runs: one search per request on a report, its result, and an optional export.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-12
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "surgeon_runs",
        sa.Column("id", sa.Uuid, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("report_id", sa.Uuid, nullable=False),
        sa.Column("video_id", sa.Uuid, nullable=False),
        sa.Column("job_id", sa.Uuid, nullable=False),
        sa.Column("result", JSONB),
        sa.Column("export_variant", sa.Text),
        sa.Column("export_job_id", sa.Uuid),
        sa.Column("export_key", sa.Text),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["report_id"], ["reports.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["video_id"], ["videos.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["export_job_id"], ["jobs.id"], ondelete="SET NULL"),
    )
    op.create_index(
        "ix_surgeon_runs_report", "surgeon_runs", ["workspace_id", "report_id", "created_at"]
    )
    op.create_index("ix_surgeon_runs_job", "surgeon_runs", ["job_id"], unique=True)


def downgrade() -> None:
    op.drop_table("surgeon_runs")
