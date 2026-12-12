"""Runtime configuration.

Every setting is read from an environment variable prefixed ``HOOKLAB_`` (or a local ``.env``).
Nothing here is required: with no environment at all Hook Lab runs in DEMO_MODE on a CPU.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from hooklab_core.media.validate import MediaLimits


def _default_cache_dir() -> Path:
    """Where downloaded model weights and generated fixtures are cached."""
    base = os.environ.get("XDG_CACHE_HOME") or os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / ".cache"
    return root / "hooklab"


class Settings(BaseSettings):
    """Process wide settings. Construct directly in tests, use :func:`get_settings` elsewhere."""

    model_config = SettingsConfigDict(
        env_prefix="HOOKLAB_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    demo_mode: bool = Field(
        default=True,
        description="CPU only, local models, zero paid API keys. Keys unlock higher tiers.",
    )
    data_dir: Path = Field(default=Path("data"), description="Datasets and job artifacts.")
    cache_dir: Path = Field(default_factory=_default_cache_dir, description="Model cache.")
    database_url: SecretStr | None = Field(default=None, description="Postgres DSN.")
    log_level: str = Field(default="INFO")

    # Perception (M2). Every engine runs on a CPU with no key; Sarvam is the one paid option.
    asr_engine: Literal["faster-whisper", "sarvam", "none"] = Field(
        default="faster-whisper", description="Speech recognition engine."
    )
    asr_model: Literal["tiny", "base", "small"] = Field(
        default="small", description="Whisper size (pinned)."
    )
    asr_compute_type: Literal["int8", "int8_float32", "float32"] = Field(default="int8")
    sarvam_api_key: SecretStr | None = Field(
        default=None, description="Optional Sarvam speech to text key."
    )
    ocr_engine: Literal["rapidocr", "none"] = Field(default="rapidocr")
    face_engine: Literal["yunet", "none"] = Field(
        default="yunet", description="Face presence only."
    )
    allow_model_downloads: bool = Field(
        default=True, description="Fetch pinned model files when missing."
    )
    cpu_threads: int = Field(default=0, ge=0, description="0 lets each runtime choose.")
    max_upload_mb: int = Field(default=200, ge=1, le=2048)
    max_duration_s: float = Field(default=180.0, gt=0.0, le=600.0)
    ffmpeg_timeout_s: float = Field(default=300.0, gt=0.0)
    stage_timeout_s: float = Field(default=900.0, gt=0.0)

    # API, worker and storage (M4).
    storage_dir: Path = Field(
        default=Path("data/storage"), description="Local object storage root (dev)."
    )
    auto_migrate: bool = Field(
        default=True, description="Run database migrations when the API or a worker starts."
    )
    # Trained scoring models (M3), written by ``make eval``; never committed.
    tier0_model_dir: Path = Field(
        default=Path("data/models/tier0"),
        description="Tier 0 models: LATEST names the version folder to load.",
    )
    tier1_model_dir: Path = Field(
        default=Path("data/models/tier1"),
        description="Tier 1 fusion models, stacked on Tier 0; when present, perception also "
        "computes the embeddings Tier 1 needs.",
    )
    token_ttl_days: int = Field(default=30, ge=1, le=365)
    job_max_attempts: int = Field(default=3, ge=1, le=10)
    job_backoff_base_s: float = Field(default=10.0, gt=0.0)
    job_backoff_cap_s: float = Field(default=600.0, gt=0.0)
    job_stale_after_s: float = Field(
        default=120.0, gt=0.0, description="Requeue a running job with no heartbeat this long."
    )
    worker_heartbeat_s: float = Field(default=15.0, gt=0.0)
    worker_poll_s: float = Field(default=1.0, gt=0.0)

    # MCP server and agent (M8).
    mcp_host: str = Field(default="127.0.0.1", description="MCP server bind address.")
    mcp_port: int = Field(default=8001, ge=1, le=65535)
    mcp_public_url: str = Field(
        default="http://127.0.0.1:8001", description="Base URL MCP clients use."
    )
    anthropic_api_key: SecretStr | None = Field(
        default=None, description="Optional: unlocks live LLM calls through LiteLLM."
    )
    gemini_api_key: SecretStr | None = Field(default=None, description="Optional Gemini key.")
    azure_api_key: SecretStr | None = Field(
        default=None, description="Optional Azure AI Foundry key; needs azure_api_base too."
    )
    azure_api_base: str | None = Field(
        default=None,
        description="Azure AI Foundry resource endpoint, for example https://x.cognitiveservices.azure.com/.",
    )
    azure_api_version: str = Field(default="2024-10-21", description="Azure OpenAI API version.")
    llm_cheap_models: list[str] = Field(
        default_factory=lambda: ["azure/gpt-6-sol", "anthropic/claude-haiku-5-5"],
        description="Cheap tier (classification, short checks), first that has a key wins. "
        "An azure/ name is the deployment name on the Foundry resource.",
    )
    llm_strong_models: list[str] = Field(
        default_factory=lambda: ["azure/gpt-6-sol", "anthropic/claude-sonnet-5-5"],
        description="Strong tier (diagnosis, chat answers, rewrites).",
    )
    usd_inr: float = Field(default=85.0, gt=0.0, description="FX rate for the rupee ledger.")
    agent_run_budget_inr: float = Field(
        default=5.0, ge=0.0, description="Most one agent run may spend on LLM calls."
    )
    workspace_monthly_budget_inr: float = Field(
        default=500.0, ge=0.0, description="Most one workspace may spend on LLM calls a month."
    )
    agent_interval_width_max: float = Field(
        default=30.0,
        gt=0.0,
        description="A 90% interval wider than this (points) makes the agent ask for context.",
    )
    agent_surgeon_percentile: float = Field(
        default=40.0, ge=0.0, le=100.0, description="Below this library percentile, try edits."
    )
    agent_max_surgeon_iterations: int = Field(default=3, ge=1, le=3)
    surgeon_noise_margin: float = Field(
        default=3.8,
        ge=0.0,
        description="Rank points a Hook Surgeon gain must clear with every ensemble member: the "
        "largest null-edit change measured by ml/eval/surgeon.py (evals/results/surgeon.json), "
        "3.747 on 2026-12-12, rounded up. Re-measure after a model change.",
    )
    library_min_percentile: float = Field(
        default=60.0,
        ge=0.0,
        le=100.0,
        description="Similar examples come only from library videos at or above this percentile.",
    )
    rate_signup_per_ip_hour: int = Field(default=20, ge=0, description="0 turns the limit off.")
    rate_login_per_ip_15min: int = Field(default=30, ge=0)
    rate_login_per_email_15min: int = Field(default=10, ge=0)
    rate_upload_per_workspace_hour: int = Field(default=30, ge=0)
    rate_surgeon_per_workspace_hour: int = Field(
        default=10, ge=0, description="Hook Surgeon searches and exports (each renders video)."
    )
    rate_script_per_workspace_hour: int = Field(
        default=30,
        ge=0,
        description="Script Doctor runs and blind tests (each may call the language model).",
    )
    rate_voices_per_workspace_day: int = Field(
        default=20, ge=0, description="Creator Voice uploads (each embeds up to 500 lines)."
    )
    rate_agent_per_workspace_hour: int = Field(
        default=120, ge=0, description="Diagnosis runs, resumes and chat turns together."
    )
    rate_api_keys_per_workspace_day: int = Field(default=20, ge=0)
    rate_share_per_ip_minute: int = Field(
        default=60, ge=0, description="Public share page and card views per IP."
    )
    rate_account_per_workspace_day: int = Field(
        default=10, ge=0, description="Data exports, share links and billing checkouts."
    )
    billing_stub_grants: bool = Field(
        default=False,
        description=(
            "Let the Razorpay stub switch a workspace to a paid plan without payment. For the "
            "local demo only: a deployed stub must never hand out paid plans."
        ),
    )
    rate_mcp_per_key_minute: int = Field(default=120, ge=0)

    # Prediction Ledger and Hook Arena (M12). With no Google client the Ledger offers public
    # counts only; with no token key, connecting Google is refused (tokens are never stored
    # in plain text).
    web_public_url: str = Field(
        default="http://127.0.0.1:3000", description="Base URL of the web app (OAuth callback)."
    )
    google_client_id: str | None = Field(default=None, description="Google OAuth client id.")
    google_client_secret: SecretStr | None = Field(default=None)
    google_auth_url: str = Field(default="https://accounts.google.com/o/oauth2/v2/auth")
    google_token_url: str = Field(default="https://oauth2.googleapis.com/token")
    google_revoke_url: str = Field(default="https://oauth2.googleapis.com/revoke")
    youtube_data_url: str = Field(default="https://www.googleapis.com/youtube/v3")
    youtube_analytics_url: str = Field(default="https://youtubeanalytics.googleapis.com/v2")
    token_key: SecretStr | None = Field(
        default=None, description="32 random bytes, base64: seals OAuth tokens at rest."
    )
    monid_api_key: SecretStr | None = Field(
        default=None, description="monid.ai key for public channel counts (free endpoint)."
    )
    monid_url: str = Field(default="https://api.monid.ai")
    rate_arena_votes_per_ip_minute: int = Field(
        default=60, ge=0, description="Public Arena page loads and votes per IP."
    )
    rate_ledger_per_workspace_hour: int = Field(
        default=60, ge=0, description="Google and monid fetches started by a workspace."
    )
    trusted_proxies: list[str] = Field(
        default_factory=lambda: ["127.0.0.1", "::1"],
        description="Peers whose X-Forwarded-For is believed (the web app, a load balancer): "
        "addresses or subnets in CIDR form.",
    )
    langfuse_public_key: SecretStr | None = Field(default=None)
    langfuse_secret_key: SecretStr | None = Field(default=None)
    langfuse_host: str | None = Field(default=None)

    def media_limits(self) -> MediaLimits:
        return MediaLimits(
            max_bytes=self.max_upload_mb * 1024 * 1024, max_duration_s=self.max_duration_s
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached settings for this process."""
    return Settings()
