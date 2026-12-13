"""Every table, declared once with SQLAlchemy Core. Alembic migrations must match these exactly
(``tests/integration/test_db_schema.py`` checks it)."""

from __future__ import annotations

from typing import Final

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Computed,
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
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.types import UserDefinedType

metadata: Final = MetaData(
    naming_convention={
        "pk": "pk_%(table_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "ix": "ix_%(table_name)s_%(column_0_name)s",
    }
)

EMBEDDING_DIM: Final = 384


class Vector(UserDefinedType[list[float]]):
    """pgvector's ``vector(n)`` column, declared without a client library."""

    cache_ok = True

    def __init__(self, dim: int) -> None:
        self.dim = dim

    def get_col_spec(self, **_kw: object) -> str:
        return f"vector({self.dim})"


JOB_STATUSES: Final = ("queued", "running", "succeeded", "failed", "dead", "cancelled")
TERMINAL_STATUSES: Final = frozenset({"succeeded", "failed", "dead", "cancelled"})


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
    Column("plan", Text, nullable=False, server_default="free"),
    CheckConstraint("plan IN ('free', 'creator', 'agency')", name="plan"),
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
        "status IN ('queued', 'running', 'succeeded', 'failed', 'dead', 'cancelled')",
        name="status",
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

surgeon_runs: Final = Table(
    "surgeon_runs",
    metadata,
    _id(),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("report_id", Uuid, ForeignKey("reports.id", ondelete="CASCADE"), nullable=False),
    Column("video_id", Uuid, ForeignKey("videos.id", ondelete="CASCADE"), nullable=False),
    Column("job_id", Uuid, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
    Column("result", JSONB),
    Column("export_variant", Text),
    Column("export_job_id", Uuid, ForeignKey("jobs.id", ondelete="SET NULL")),
    Column("export_key", Text),
    Column("cold_open_phrase", Text),
    Column("caption_fixes", JSONB),
    _created(),
    Index("ix_surgeon_runs_report", "workspace_id", "report_id", "created_at"),
    Index("ix_surgeon_runs_job", "job_id", unique=True),
)


# Caption review (research idea, M9): one heard word and how the creator writes it.
caption_terms: Final = Table(
    "caption_terms",
    metadata,
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("heard", Text, nullable=False),
    Column("write", Text, nullable=False),
    _created(),
    PrimaryKeyConstraint("workspace_id", "heard"),
)


# Script Doctor and Creator Voice (M10).
creator_voices: Final = Table(
    "creator_voices",
    metadata,
    _id(),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("name", Text, nullable=False),
    Column("profile", JSONB, nullable=False),
    _created(),
    Index("ix_creator_voices_workspace", "workspace_id", "created_at"),
)

voice_lines: Final = Table(
    "voice_lines",
    metadata,
    Column(
        "voice_id",
        Uuid,
        ForeignKey("creator_voices.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("idx", Integer, primary_key=True),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("text", Text, nullable=False),
    Column("embedding", Vector(EMBEDDING_DIM)),
)

script_runs: Final = Table(
    "script_runs",
    metadata,
    _id(),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("voice_id", Uuid, ForeignKey("creator_voices.id", ondelete="SET NULL")),
    Column("script", Text, nullable=False),
    Column("result", JSONB, nullable=False),
    _created(),
    Index("ix_script_runs_workspace", "workspace_id", "created_at"),
)

# The blind "which one sounds like me" test; the Arena (M12) reads these.
voice_tests: Final = Table(
    "voice_tests",
    metadata,
    _id(),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("run_id", Uuid, ForeignKey("script_runs.id", ondelete="CASCADE"), nullable=False),
    Column("voice_id", Uuid, ForeignKey("creator_voices.id", ondelete="SET NULL")),
    Column("options", JSONB, nullable=False),
    Column("voiced_index", Integer, nullable=False),
    Column("choice", Integer),
    Column("answered_at", DateTime(timezone=True)),
    _created(),
    Index("ix_voice_tests_workspace", "workspace_id", "created_at"),
)

# Agent layer (M8).

api_keys: Final = Table(
    "api_keys",
    metadata,
    _id(),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("user_id", Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("name", Text, nullable=False),
    Column("prefix", Text, nullable=False),
    Column("key_hash", Text, nullable=False, unique=True),
    _created(),
    Column("last_used_at", DateTime(timezone=True)),
    Column("revoked_at", DateTime(timezone=True)),
    Index("ix_api_keys_workspace_id", "workspace_id", "created_at"),
)

agent_threads: Final = Table(
    "agent_threads",
    metadata,
    _id(),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("report_id", Uuid, ForeignKey("reports.id", ondelete="CASCADE"), nullable=False),
    Column("kind", Text, nullable=False),
    Column("status", Text, nullable=False),
    _created(),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    CheckConstraint("kind IN ('analyze', 'chat')", name="kind"),
    CheckConstraint("status IN ('running', 'interrupted', 'done', 'failed')", name="status"),
    Index("ix_agent_threads_workspace_id", "workspace_id", "report_id", "created_at"),
)

tool_audit: Final = Table(
    "tool_audit",
    metadata,
    Column("id", BigInteger, Identity(always=True), primary_key=True),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("caller", Text, nullable=False),
    Column("run_id", Text),
    Column("node", Text),
    Column("tool", Text, nullable=False),
    Column("idempotency_key", Text, nullable=False),
    Column("status", Text, nullable=False),
    Column("duration_ms", Integer, nullable=False),
    Column("cost_inr", Double, nullable=False),
    Column("args", JSONB, nullable=False),
    Column("result", JSONB),
    _created(),
    CheckConstraint(
        "status IN ('ok', 'unavailable', 'error', 'forbidden', 'timeout')", name="status"
    ),
    Index("ix_tool_audit_workspace_id", "workspace_id", "idempotency_key"),
)

llm_calls: Final = Table(
    "llm_calls",
    metadata,
    Column("id", BigInteger, Identity(always=True), primary_key=True),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("run_id", Text, nullable=False),
    Column("task", Text, nullable=False),
    Column("model", Text, nullable=False),
    Column("input_tokens", Integer, nullable=False),
    Column("output_tokens", Integer, nullable=False),
    Column("cost_inr", Double, nullable=False),
    Column("cached", Boolean, nullable=False),
    Column("status", Text, nullable=False),
    _created(),
    CheckConstraint("status IN ('ok', 'error', 'budget')", name="status"),
    Index("ix_llm_calls_workspace_id", "workspace_id", "created_at"),
    Index("ix_llm_calls_run_id", "run_id"),
)

llm_cache: Final = Table(
    "llm_cache",
    metadata,
    Column("key_hash", Text, primary_key=True),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("task", Text, nullable=False),
    Column("model", Text, nullable=False),
    Column("prompt", Text, nullable=False),
    Column("embedding", Vector(EMBEDDING_DIM)),
    # SHA-256 of every message but the last (the report and the conversation so far). A semantic
    # hit must match it, so a similar question about another report never reuses an answer.
    Column("context_hash", Text),
    Column("response", Text, nullable=False),
    Column("input_tokens", Integer, nullable=False),
    Column("output_tokens", Integer, nullable=False),
    _created(),
    Index(
        "ix_llm_cache_embedding",
        "embedding",
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    ),
)

# Fixed-window request counters (M11). ``key`` is the SHA-256 of the IP, email, workspace or API
# key being limited, so no personal data is stored here.
rate_limits: Final = Table(
    "rate_limits",
    metadata,
    Column("bucket", Text, nullable=False),
    Column("key", Text, nullable=False),
    Column("window_start", DateTime(timezone=True), nullable=False),
    Column("hits", Integer, nullable=False),
    PrimaryKeyConstraint("bucket", "key", "window_start", name="pk_rate_limits"),
)


# The reference hook library (M7): labelled videos from the training data, global and read-only to
# users. ``hook_text`` comes from other people's videos and is untrusted data. ``tsv`` uses the
# ``simple`` configuration: no stemming, so Hinglish and Devanagari words stay whole.
hook_library: Final = Table(
    "hook_library",
    metadata,
    _id(),
    Column("source", Text, nullable=False),
    Column("source_id", Text, nullable=False),
    Column("split", Text, nullable=False),
    Column("label", Double, nullable=False),
    Column("label_percentile", Double, nullable=False, server_default="0"),
    Column("hook_text", Text, nullable=False),
    Column("language", Text, nullable=False),
    Column("features", JSONB, nullable=False),
    Column("embedding", Vector(EMBEDDING_DIM)),
    Column(
        "tsv",
        TSVECTOR,
        Computed("to_tsvector('simple'::regconfig, hook_text)", persisted=True),
    ),
    _created(),
    UniqueConstraint("source", "source_id", name="uq_hook_library_source"),
    CheckConstraint("split IN ('train', 'val', 'test')", name="split"),
    CheckConstraint("label >= 0 AND label <= 1", name="label"),
    Index("ix_hook_library_split", "split", "label_percentile"),
    Index(
        "ix_hook_library_embedding",
        "embedding",
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    ),
    Index("ix_hook_library_tsv", "tsv", postgresql_using="gin"),
)


# Tables owned by LangGraph's PostgresSaver (agent/checkpoint.py), created by its own setup() and
# migrated by LangGraph, not Alembic: autogenerate and the drift test leave them alone.
EXTERNAL_TABLES: Final = frozenset(
    {"checkpoints", "checkpoint_blobs", "checkpoint_writes", "checkpoint_migrations"}
)


def include_name(name: str | None, type_: str, _parent_names: object) -> bool:
    return not (type_ == "table" and name in EXTERNAL_TABLES)


share_links: Final = Table(
    "share_links",
    metadata,
    _id(),
    Column("token_hash", Text, nullable=False, unique=True),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("report_id", Uuid, ForeignKey("reports.id", ondelete="CASCADE"), nullable=False),
    _created(),
    Column("revoked_at", DateTime(timezone=True)),
    Index("ix_share_links_report", "workspace_id", "report_id"),
)

billing_orders: Final = Table(
    "billing_orders",
    metadata,
    _id(),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("provider", Text, nullable=False),
    Column("provider_order_id", Text, nullable=False, unique=True),
    Column("plan", Text, nullable=False),
    Column("amount_paise", BigInteger, nullable=False),
    Column("status", Text, nullable=False, server_default="created"),
    _created(),
    Column("paid_at", DateTime(timezone=True)),
    CheckConstraint("status IN ('created', 'paid')", name="status"),
    Index("ix_billing_orders_workspace", "workspace_id", "created_at"),
)

# Prediction Ledger and Hook Arena (M12).

# One Google connection per workspace. Tokens are sealed with AES-GCM (hooklab_core.crypto),
# bound to the workspace id; they never leave the database in plain text.
youtube_connections: Final = Table(
    "youtube_connections",
    metadata,
    _id(),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("user_id", Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("channel_id", Text, nullable=False),
    Column("channel_title", Text, nullable=False),
    Column("refresh_token_sealed", Text, nullable=False),
    Column("access_token_sealed", Text),
    Column("access_expires_at", DateTime(timezone=True)),
    Column("scopes", Text, nullable=False),
    _created(),
    UniqueConstraint("workspace_id", name="uq_youtube_connections_workspace_id"),
)

# A pending Google sign in: the state is stored hashed, the PKCE verifier sealed, used once.
oauth_states: Final = Table(
    "oauth_states",
    metadata,
    Column("state_hash", Text, primary_key=True),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("user_id", Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("verifier_sealed", Text, nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    _created(),
)

# The creator's own public channel handle, for public counts without Google sign in (ADR 0015).
ledger_handles: Final = Table(
    "ledger_handles",
    metadata,
    Column(
        "workspace_id",
        Uuid,
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("handle", Text, nullable=False),
    Column("channel_id", Text),
    _created(),
)

ledger_entries: Final = Table(
    "ledger_entries",
    metadata,
    _id(),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("report_id", Uuid, ForeignKey("reports.id", ondelete="CASCADE"), nullable=False),
    Column("youtube_video_id", Text, nullable=False),
    Column("title", Text, nullable=False),
    Column("published_at", DateTime(timezone=True), nullable=False),
    Column("duration_s", Double, nullable=False),
    Column("predicted_rank", Double),
    Column("predicted_low", Double),
    Column("predicted_high", Double),
    Column("model_version", Text),
    Column("pre_registered", Boolean, nullable=False),
    Column("retention_status", Text, nullable=False, server_default="pending"),
    Column("watch_ratio_5s", Double),
    Column("relative_retention_5s", Double),
    Column("curve", JSONB),
    Column("views", BigInteger),
    Column("likes", BigInteger),
    Column("comments", BigInteger),
    Column("counts_source", Text),
    Column("fetched_at", DateTime(timezone=True)),
    _created(),
    UniqueConstraint("workspace_id", "youtube_video_id", name="uq_ledger_entries_video"),
    UniqueConstraint("workspace_id", "report_id", name="uq_ledger_entries_report"),
    CheckConstraint(
        "retention_status IN ('pending', 'ok', 'not_enough_views', 'too_short', 'not_connected',"
        " 'error')",
        name="retention_status",
    ),
    CheckConstraint("counts_source IN ('youtube', 'monid')", name="counts_source"),
)

arena_polls: Final = Table(
    "arena_polls",
    metadata,
    _id(),
    Column("workspace_id", Uuid, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
    Column("token_hash", Text, nullable=False, unique=True),
    Column("kind", Text, nullable=False),
    Column("surgeon_run_id", Uuid, ForeignKey("surgeon_runs.id", ondelete="CASCADE")),
    Column("script_run_id", Uuid, ForeignKey("script_runs.id", ondelete="CASCADE")),
    Column("title", Text, nullable=False),
    Column("items", JSONB, nullable=False),
    _created(),
    Column("closed_at", DateTime(timezone=True)),
    CheckConstraint("kind IN ('surgeon', 'script')", name="kind"),
    CheckConstraint(
        "(kind = 'surgeon' AND surgeon_run_id IS NOT NULL AND script_run_id IS NULL)"
        " OR (kind = 'script' AND script_run_id IS NOT NULL AND surgeon_run_id IS NULL)",
        name="source",
    ),
    Index("ix_arena_polls_workspace", "workspace_id", "created_at"),
)

# One row per pair a voter was shown; winner is NULL when they skipped.
arena_votes: Final = Table(
    "arena_votes",
    metadata,
    _id(),
    Column("poll_id", Uuid, ForeignKey("arena_polls.id", ondelete="CASCADE"), nullable=False),
    Column("voter_hash", Text, nullable=False),
    Column("left_item", Integer, nullable=False),
    Column("right_item", Integer, nullable=False),
    Column("pair_lo", Integer, nullable=False),
    Column("pair_hi", Integer, nullable=False),
    Column("winner", Integer),
    _created(),
    UniqueConstraint(
        "poll_id", "voter_hash", "pair_lo", "pair_hi", name="uq_arena_votes_voter_pair"
    ),
    CheckConstraint("pair_lo < pair_hi", name="pair_order"),
    CheckConstraint("winner IS NULL OR winner IN (left_item, right_item)", name="winner"),
)
