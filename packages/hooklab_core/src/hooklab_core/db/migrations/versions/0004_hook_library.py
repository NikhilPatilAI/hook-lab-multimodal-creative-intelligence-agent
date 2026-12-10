"""Hook library (hybrid search) and report-scoped semantic cache entries.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-10
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR

from hooklab_core.db.tables import EMBEDDING_DIM, Vector

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hook_library",
        sa.Column("id", sa.Uuid, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("source", sa.Text, nullable=False),
        sa.Column("source_id", sa.Text, nullable=False),
        sa.Column("split", sa.Text, nullable=False),
        sa.Column("label", sa.Double, nullable=False),
        sa.Column("label_percentile", sa.Double, server_default="0", nullable=False),
        sa.Column("hook_text", sa.Text, nullable=False),
        sa.Column("language", sa.Text, nullable=False),
        sa.Column("features", JSONB, nullable=False),
        sa.Column("embedding", Vector(EMBEDDING_DIM)),
        sa.Column(
            "tsv",
            TSVECTOR,
            sa.Computed("to_tsvector('simple'::regconfig, hook_text)", persisted=True),
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_hook_library"),
        sa.UniqueConstraint("source", "source_id", name="uq_hook_library_source"),
        sa.CheckConstraint("split IN ('train', 'val', 'test')", name="ck_hook_library_split"),
        sa.CheckConstraint("label >= 0 AND label <= 1", name="ck_hook_library_label"),
    )
    op.create_index("ix_hook_library_split", "hook_library", ["split", "label_percentile"])
    op.create_index(
        "ix_hook_library_embedding",
        "hook_library",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )
    op.create_index("ix_hook_library_tsv", "hook_library", ["tsv"], postgresql_using="gin")
    op.add_column("llm_cache", sa.Column("context_hash", sa.Text))


def downgrade() -> None:
    op.drop_column("llm_cache", "context_hash")
    op.drop_table("hook_library")
