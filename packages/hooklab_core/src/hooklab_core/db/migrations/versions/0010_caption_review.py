"""Caption review: a creator dictionary per workspace, and the caption fixes sent with a Hook
Surgeon run.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-13
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "caption_terms",
        sa.Column(
            "workspace_id",
            sa.Uuid,
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("heard", sa.Text, nullable=False),
        sa.Column("write", sa.Text, nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("workspace_id", "heard"),
    )
    op.add_column("surgeon_runs", sa.Column("caption_fixes", JSONB, nullable=True))


def downgrade() -> None:
    op.drop_column("surgeon_runs", "caption_fixes")
    op.drop_table("caption_terms")
