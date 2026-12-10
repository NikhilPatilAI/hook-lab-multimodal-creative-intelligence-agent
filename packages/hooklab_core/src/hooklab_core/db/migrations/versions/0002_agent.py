"""Agent layer: MCP API keys, agent threads, the tool audit log, the LLM call ledger and cache.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-10
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

from hooklab_core.db.tables import EMBEDDING_DIM, Vector

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def _id() -> sa.Column[object]:
    return sa.Column("id", sa.Uuid, server_default=sa.text("gen_random_uuid()"), nullable=False)


def _serial() -> sa.Column[object]:
    return sa.Column("id", sa.BigInteger, sa.Identity(always=True), nullable=False)


def _created() -> sa.Column[object]:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def _fk(table: str, column: str, target: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column], [f"{target}.id"], name=f"fk_{table}_{column}_{target}", ondelete="CASCADE"
    )


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "api_keys",
        _id(),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("user_id", sa.Uuid, nullable=False),
        sa.Column("name", sa.Text, nullable=False),
        sa.Column("prefix", sa.Text, nullable=False),
        sa.Column("key_hash", sa.Text, nullable=False),
        _created(),
        sa.Column("last_used_at", sa.DateTime(timezone=True)),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.PrimaryKeyConstraint("id", name="pk_api_keys"),
        sa.UniqueConstraint("key_hash", name="uq_api_keys_key_hash"),
        _fk("api_keys", "workspace_id", "workspaces"),
        _fk("api_keys", "user_id", "users"),
    )
    op.create_index("ix_api_keys_workspace_id", "api_keys", ["workspace_id", "created_at"])

    op.create_table(
        "agent_threads",
        _id(),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("report_id", sa.Uuid, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("status", sa.Text, nullable=False),
        _created(),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_agent_threads"),
        sa.CheckConstraint("kind IN ('analyze', 'chat')", name="ck_agent_threads_kind"),
        sa.CheckConstraint(
            "status IN ('running', 'interrupted', 'done', 'failed')",
            name="ck_agent_threads_status",
        ),
        _fk("agent_threads", "workspace_id", "workspaces"),
        _fk("agent_threads", "report_id", "reports"),
    )
    op.create_index(
        "ix_agent_threads_workspace_id",
        "agent_threads",
        ["workspace_id", "report_id", "created_at"],
    )

    op.create_table(
        "tool_audit",
        _serial(),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("caller", sa.Text, nullable=False),
        sa.Column("run_id", sa.Text),
        sa.Column("node", sa.Text),
        sa.Column("tool", sa.Text, nullable=False),
        sa.Column("idempotency_key", sa.Text, nullable=False),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("duration_ms", sa.Integer, nullable=False),
        sa.Column("cost_inr", sa.Double, nullable=False),
        sa.Column("args", JSONB, nullable=False),
        sa.Column("result", JSONB),
        _created(),
        sa.PrimaryKeyConstraint("id", name="pk_tool_audit"),
        sa.CheckConstraint(
            "status IN ('ok', 'unavailable', 'error', 'forbidden', 'timeout')",
            name="ck_tool_audit_status",
        ),
        _fk("tool_audit", "workspace_id", "workspaces"),
    )
    op.create_index("ix_tool_audit_workspace_id", "tool_audit", ["workspace_id", "idempotency_key"])

    op.create_table(
        "llm_calls",
        _serial(),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("run_id", sa.Text, nullable=False),
        sa.Column("task", sa.Text, nullable=False),
        sa.Column("model", sa.Text, nullable=False),
        sa.Column("input_tokens", sa.Integer, nullable=False),
        sa.Column("output_tokens", sa.Integer, nullable=False),
        sa.Column("cost_inr", sa.Double, nullable=False),
        sa.Column("cached", sa.Boolean, nullable=False),
        sa.Column("status", sa.Text, nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("id", name="pk_llm_calls"),
        sa.CheckConstraint("status IN ('ok', 'error', 'budget')", name="ck_llm_calls_status"),
        _fk("llm_calls", "workspace_id", "workspaces"),
    )
    op.create_index("ix_llm_calls_workspace_id", "llm_calls", ["workspace_id", "created_at"])
    op.create_index("ix_llm_calls_run_id", "llm_calls", ["run_id"])

    op.create_table(
        "llm_cache",
        sa.Column("key_hash", sa.Text, nullable=False),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("task", sa.Text, nullable=False),
        sa.Column("model", sa.Text, nullable=False),
        sa.Column("prompt", sa.Text, nullable=False),
        sa.Column("embedding", Vector(EMBEDDING_DIM)),
        sa.Column("response", sa.Text, nullable=False),
        sa.Column("input_tokens", sa.Integer, nullable=False),
        sa.Column("output_tokens", sa.Integer, nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("key_hash", name="pk_llm_cache"),
        _fk("llm_cache", "workspace_id", "workspaces"),
    )
    op.create_index(
        "ix_llm_cache_embedding",
        "llm_cache",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )


def downgrade() -> None:
    for table in ("llm_cache", "llm_calls", "tool_audit", "agent_threads", "api_keys"):
        op.drop_table(table)
