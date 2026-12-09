"""Runtime configuration.

Every setting is read from an environment variable prefixed ``HOOKLAB_`` (or a local ``.env``).
Nothing here is required: with no environment at all Hook Lab runs in DEMO_MODE on a CPU.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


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


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached settings for this process."""
    return Settings()
