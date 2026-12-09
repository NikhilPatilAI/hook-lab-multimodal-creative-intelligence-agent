"""Offline TTS for synthetic fixtures: Piper with the LibriTTS-R voice (CC BY 4.0).

piper-tts is GPL-3.0, so Hook Lab never imports it: it runs as a separate process, and it ships only
in the ``synth`` extra used for tests and red-team media, never in the product image. No Hindi Piper
voice has a licence that allows this use, so Hindi fixtures carry on-screen Devanagari instead.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

from hooklab_core.model_store import (
    PIPER_VOICE,
    PIPER_VOICE_CONFIG,
    ModelUnavailable,
    fetch_hf_file,
)


class TtsUnavailable(RuntimeError):
    """Piper or its voice is not available."""


def piper_available() -> bool:
    return importlib.util.find_spec("piper") is not None


class PiperTts:
    def __init__(self, cache_dir: Path, *, speaker: int = 0, allow_download: bool = True) -> None:
        self.cache_dir = cache_dir
        self.speaker = speaker
        self.allow_download = allow_download

    @property
    def version(self) -> str:
        return f"piper-libritts_r-medium-{PIPER_VOICE.revision[:7]}-s{self.speaker}"

    def synthesize(self, text: str, out_wav: Path, *, timeout_s: float = 180.0) -> None:
        if not piper_available():
            raise TtsUnavailable(
                "piper-tts is not installed (it ships in the hooklab-core[synth] extra)"
            )
        try:
            model = fetch_hf_file(PIPER_VOICE, self.cache_dir, allow_download=self.allow_download)
            config = fetch_hf_file(
                PIPER_VOICE_CONFIG, self.cache_dir, allow_download=self.allow_download
            )
        except ModelUnavailable as exc:
            raise TtsUnavailable(str(exc)) from exc
        cmd = [
            sys.executable,
            "-m",
            "piper",
            "-m",
            str(model),
            "-c",
            str(config),
            "-s",
            str(self.speaker),
            "-f",
            str(out_wav),
        ]
        try:
            proc = subprocess.run(
                cmd, input=text.encode("utf-8"), capture_output=True, timeout=timeout_s, check=False
            )
        except subprocess.TimeoutExpired as exc:
            raise TtsUnavailable(f"piper timed out after {timeout_s:.0f} s") from exc
        if proc.returncode != 0 or not out_wav.is_file():
            tail = proc.stderr.decode("utf-8", errors="replace")[-400:]
            raise TtsUnavailable(f"piper failed with exit code {proc.returncode}: {tail}")
