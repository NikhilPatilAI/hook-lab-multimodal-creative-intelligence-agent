"""Startup layer: workspace plans, cancelled jobs, share links and billing orders.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-12
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

_OLD_STATUS = "status IN ('queued', 'running', 'succeeded', 'failed', 'dead')"
_NEW_STATUS = "status IN ('queued', 'running', 'succeeded', 'failed', 'dead', 'cancelled')"


def _created() -> sa.Column[object]:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def _id() -> sa.Column[object]:
    return sa.Column("id", sa.Uuid, server_default=sa.text("gen_random_uuid()"), nullable=False)


def upgrade() -> None:
    op.add_column("workspaces", sa.Column("plan", sa.Text, server_default="free", nullable=False))
    op.create_check_constraint(
        "ck_workspaces_plan", "workspaces", "plan IN ('free', 'creator', 'agency')"
    )
    op.drop_constraint("ck_jobs_status", "jobs", type_="check")
    op.create_check_constraint("ck_jobs_status", "jobs", _NEW_STATUS)
    op.create_table(
        "share_links",
        _id(),
        sa.Column("token_hash", sa.Text, nullable=False),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("report_id", sa.Uuid, nullable=False),
        _created(),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash", name="uq_share_links_token_hash"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["report_id"], ["reports.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_share_links_report", "share_links", ["workspace_id", "report_id"])
    op.create_table(
        "billing_orders",
        _id(),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("provider", sa.Text, nullable=False),
        sa.Column("provider_order_id", sa.Text, nullable=False),
        sa.Column("plan", sa.Text, nullable=False),
        sa.Column("amount_paise", sa.BigInteger, nullable=False),
        sa.Column("status", sa.Text, server_default="created", nullable=False),
        _created(),
        sa.Column("paid_at", sa.DateTime(timezone=True)),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider_order_id", name="uq_billing_orders_provider_order_id"),
        sa.CheckConstraint("status IN ('created', 'paid')", name="ck_billing_orders_status"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_billing_orders_workspace", "billing_orders", ["workspace_id", "created_at"])


def downgrade() -> None:
    op.drop_table("billing_orders")
    op.drop_table("share_links")
    op.execute("UPDATE jobs SET status = 'failed' WHERE status = 'cancelled'")
    op.drop_constraint("ck_jobs_status", "jobs", type_="check")
    op.create_check_constraint("ck_jobs_status", "jobs", _OLD_STATUS)
    op.drop_constraint("ck_workspaces_plan", "workspaces", type_="check")
    op.drop_column("workspaces", "plan")
