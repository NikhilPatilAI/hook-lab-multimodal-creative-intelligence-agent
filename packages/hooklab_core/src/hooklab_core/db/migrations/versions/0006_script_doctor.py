"""Script Doctor and Creator Voice: voices, their lines (pgvector), runs and blind tests.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-12
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

from hooklab_core.db.tables import EMBEDDING_DIM, Vector

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def _created() -> sa.Column[object]:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def _id() -> sa.Column[object]:
    return sa.Column("id", sa.Uuid, server_default=sa.text("gen_random_uuid()"), nullable=False)


def upgrade() -> None:
    op.create_table(
        "creator_voices",
        _id(),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("profile", JSONB, nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_creator_voices_workspace", "creator_voices", ["workspace_id", "created_at"])
    op.create_table(
        "voice_lines",
        sa.Column("voice_id", sa.Uuid, nullable=False),
        sa.Column("idx", sa.Integer, nullable=False),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("embedding", Vector(EMBEDDING_DIM)),
        sa.PrimaryKeyConstraint("voice_id", "idx"),
        sa.ForeignKeyConstraint(["voice_id"], ["creator_voices.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
    )
    op.create_table(
        "script_runs",
        _id(),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("voice_id", sa.Uuid),
        sa.Column("script", sa.Text, nullable=False),
        sa.Column("result", JSONB, nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["voice_id"], ["creator_voices.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_script_runs_workspace", "script_runs", ["workspace_id", "created_at"])
    op.create_table(
        "voice_tests",
        _id(),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("run_id", sa.Uuid, nullable=False),
        sa.Column("voice_id", sa.Uuid),
        sa.Column("options", JSONB, nullable=False),
        sa.Column("voiced_index", sa.Integer, nullable=False),
        sa.Column("choice", sa.Integer),
        sa.Column("answered_at", sa.DateTime(timezone=True)),
        _created(),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["run_id"], ["script_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["voice_id"], ["creator_voices.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_voice_tests_workspace", "voice_tests", ["workspace_id", "created_at"])


def downgrade() -> None:
    op.drop_table("voice_tests")
    op.drop_table("script_runs")
    op.drop_table("voice_lines")
    op.drop_table("creator_voices")
