"""Prediction Ledger and Hook Arena: Google connections, OAuth states, the creator's public
handle, ledger entries, arena polls and votes.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-12
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def _created() -> sa.Column[object]:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def _id() -> sa.Column[object]:
    return sa.Column("id", sa.Uuid, server_default=sa.text("gen_random_uuid()"), nullable=False)


def _workspace_fk(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["workspace_id"],
        ["workspaces.id"],
        name=f"fk_{table}_workspace_id_workspaces",
        ondelete="CASCADE",
    )


def upgrade() -> None:
    op.create_table(
        "youtube_connections",
        _id(),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("user_id", sa.Uuid, nullable=False),
        sa.Column("channel_id", sa.Text, nullable=False),
        sa.Column("channel_title", sa.Text, nullable=False),
        sa.Column("refresh_token_sealed", sa.Text, nullable=False),
        sa.Column("access_token_sealed", sa.Text),
        sa.Column("access_expires_at", sa.DateTime(timezone=True)),
        sa.Column("scopes", sa.Text, nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("id", name="pk_youtube_connections"),
        sa.UniqueConstraint("workspace_id", name="uq_youtube_connections_workspace_id"),
        _workspace_fk("youtube_connections"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_youtube_connections_user_id_users",
            ondelete="CASCADE",
        ),
    )
    op.create_table(
        "oauth_states",
        sa.Column("state_hash", sa.Text, nullable=False),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("user_id", sa.Uuid, nullable=False),
        sa.Column("verifier_sealed", sa.Text, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        _created(),
        sa.PrimaryKeyConstraint("state_hash", name="pk_oauth_states"),
        _workspace_fk("oauth_states"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_oauth_states_user_id_users", ondelete="CASCADE"
        ),
    )
    op.create_table(
        "ledger_handles",
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("handle", sa.Text, nullable=False),
        sa.Column("channel_id", sa.Text),
        _created(),
        sa.PrimaryKeyConstraint("workspace_id", name="pk_ledger_handles"),
        _workspace_fk("ledger_handles"),
    )
    op.create_table(
        "ledger_entries",
        _id(),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("report_id", sa.Uuid, nullable=False),
        sa.Column("youtube_video_id", sa.Text, nullable=False),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_s", sa.Double, nullable=False),
        sa.Column("predicted_rank", sa.Double),
        sa.Column("predicted_low", sa.Double),
        sa.Column("predicted_high", sa.Double),
        sa.Column("model_version", sa.Text),
        sa.Column("pre_registered", sa.Boolean, nullable=False),
        sa.Column("retention_status", sa.Text, server_default="pending", nullable=False),
        sa.Column("watch_ratio_5s", sa.Double),
        sa.Column("relative_retention_5s", sa.Double),
        sa.Column("curve", JSONB),
        sa.Column("views", sa.BigInteger),
        sa.Column("likes", sa.BigInteger),
        sa.Column("comments", sa.BigInteger),
        sa.Column("counts_source", sa.Text),
        sa.Column("fetched_at", sa.DateTime(timezone=True)),
        _created(),
        sa.PrimaryKeyConstraint("id", name="pk_ledger_entries"),
        sa.UniqueConstraint("workspace_id", "youtube_video_id", name="uq_ledger_entries_video"),
        sa.UniqueConstraint("workspace_id", "report_id", name="uq_ledger_entries_report"),
        sa.CheckConstraint(
            "retention_status IN ('pending', 'ok', 'not_enough_views', 'too_short',"
            " 'not_connected', 'error')",
            name="ck_ledger_entries_retention_status",
        ),
        sa.CheckConstraint(
            "counts_source IN ('youtube', 'monid')", name="ck_ledger_entries_counts_source"
        ),
        _workspace_fk("ledger_entries"),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["reports.id"],
            name="fk_ledger_entries_report_id_reports",
            ondelete="CASCADE",
        ),
    )
    op.create_table(
        "arena_polls",
        _id(),
        sa.Column("workspace_id", sa.Uuid, nullable=False),
        sa.Column("token_hash", sa.Text, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("surgeon_run_id", sa.Uuid),
        sa.Column("script_run_id", sa.Uuid),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("items", JSONB, nullable=False),
        _created(),
        sa.Column("closed_at", sa.DateTime(timezone=True)),
        sa.PrimaryKeyConstraint("id", name="pk_arena_polls"),
        sa.UniqueConstraint("token_hash", name="uq_arena_polls_token_hash"),
        sa.CheckConstraint("kind IN ('surgeon', 'script')", name="ck_arena_polls_kind"),
        sa.CheckConstraint(
            "(kind = 'surgeon' AND surgeon_run_id IS NOT NULL AND script_run_id IS NULL)"
            " OR (kind = 'script' AND script_run_id IS NOT NULL AND surgeon_run_id IS NULL)",
            name="ck_arena_polls_source",
        ),
        _workspace_fk("arena_polls"),
        sa.ForeignKeyConstraint(
            ["surgeon_run_id"],
            ["surgeon_runs.id"],
            name="fk_arena_polls_surgeon_run_id_surgeon_runs",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["script_run_id"],
            ["script_runs.id"],
            name="fk_arena_polls_script_run_id_script_runs",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_arena_polls_workspace", "arena_polls", ["workspace_id", "created_at"])
    op.create_table(
        "arena_votes",
        _id(),
        sa.Column("poll_id", sa.Uuid, nullable=False),
        sa.Column("voter_hash", sa.Text, nullable=False),
        sa.Column("left_item", sa.Integer, nullable=False),
        sa.Column("right_item", sa.Integer, nullable=False),
        sa.Column("pair_lo", sa.Integer, nullable=False),
        sa.Column("pair_hi", sa.Integer, nullable=False),
        sa.Column("winner", sa.Integer),
        _created(),
        sa.PrimaryKeyConstraint("id", name="pk_arena_votes"),
        sa.UniqueConstraint(
            "poll_id", "voter_hash", "pair_lo", "pair_hi", name="uq_arena_votes_voter_pair"
        ),
        sa.CheckConstraint("pair_lo < pair_hi", name="ck_arena_votes_pair_order"),
        sa.CheckConstraint(
            "winner IS NULL OR winner IN (left_item, right_item)", name="ck_arena_votes_winner"
        ),
        sa.ForeignKeyConstraint(
            ["poll_id"],
            ["arena_polls.id"],
            name="fk_arena_votes_poll_id_arena_polls",
            ondelete="CASCADE",
        ),
    )


def downgrade() -> None:
    op.drop_table("arena_votes")
    op.drop_table("arena_polls")
    op.drop_table("ledger_entries")
    op.drop_table("ledger_handles")
    op.drop_table("oauth_states")
    op.drop_table("youtube_connections")
