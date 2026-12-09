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
    token_ttl_days: int = Field(default=30, ge=1, le=365)
    job_max_attempts: int = Field(default=3, ge=1, le=10)
    job_backoff_base_s: float = Field(default=10.0, gt=0.0)
    job_backoff_cap_s: float = Field(default=600.0, gt=0.0)
    job_stale_after_s: float = Field(
        default=120.0, gt=0.0, description="Requeue a running job with no heartbeat this long."
    )
    worker_heartbeat_s: float = Field(default=15.0, gt=0.0)
    worker_poll_s: float = Field(default=1.0, gt=0.0)

    def media_limits(self) -> MediaLimits:
        return MediaLimits(
            max_bytes=self.max_upload_mb * 1024 * 1024, max_duration_s=self.max_duration_s
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached settings for this process."""
    return Settings()
