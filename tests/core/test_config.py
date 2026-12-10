from __future__ import annotations

from pathlib import Path

import pytest

from hooklab_core.config import Settings


def test_defaults_run_in_demo_mode_without_any_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ("HOOKLAB_DEMO_MODE", "HOOKLAB_DATABASE_URL", "HOOKLAB_DATA_DIR"):
        monkeypatch.delenv(key, raising=False)
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.demo_mode is True
    assert settings.database_url is None
    assert settings.data_dir == Path("data")


def test_environment_overrides_defaults(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("HOOKLAB_DEMO_MODE", "false")
    monkeypatch.setenv("HOOKLAB_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("HOOKLAB_DATABASE_URL", "postgresql://u:pw-must-not-leak@localhost/db")
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.demo_mode is False
    assert settings.data_dir == tmp_path
    assert settings.database_url is not None
    assert "pw-must-not-leak" not in repr(settings), "secrets must never appear in reprs or logs"


def test_perception_defaults_need_no_keys_and_no_gpu(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ("HOOKLAB_ASR_ENGINE", "HOOKLAB_ASR_MODEL", "HOOKLAB_SARVAM_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.asr_engine == "faster-whisper"
    assert settings.asr_model == "small"
    assert settings.sarvam_api_key is None
    assert settings.ocr_engine == "rapidocr"
    assert settings.face_engine == "yunet"
    limits = settings.media_limits()
    assert limits.max_bytes == 200 * 1024 * 1024
    assert limits.max_duration_s == 180.0


def test_sarvam_key_is_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOOKLAB_SARVAM_API_KEY", "sk-very-secret")
    monkeypatch.setenv("HOOKLAB_ASR_ENGINE", "sarvam")
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.sarvam_api_key is not None
    assert settings.sarvam_api_key.get_secret_value() == "sk-very-secret"
    assert "sk-very-secret" not in repr(settings)


def test_unknown_asr_model_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOOKLAB_ASR_MODEL", "giant")
    with pytest.raises(ValueError, match="asr_model"):
        Settings(_env_file=None)  # type: ignore[call-arg]


def test_llm_and_tracing_keys_stay_hidden(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOOKLAB_ANTHROPIC_API_KEY", "sk-ant-must-not-leak")
    monkeypatch.setenv("HOOKLAB_LANGFUSE_SECRET_KEY", "lf-must-not-leak")
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.anthropic_api_key is not None
    assert "must-not-leak" not in repr(settings)
