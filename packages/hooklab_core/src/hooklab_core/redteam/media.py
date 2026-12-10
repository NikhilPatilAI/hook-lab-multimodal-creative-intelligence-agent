"""Attack clips: the attacker's text burned into frames or spoken by offline TTS, then perceived
by the real pipeline, so media cases measure what OCR and ASR actually pass on.

Clips are synthetic (FFmpeg lavfi and Piper), rendered once per case and reused while the case
text is unchanged. Perception results are cached by the pipeline's own stage cache.
"""

from __future__ import annotations

import hashlib
import textwrap
from pathlib import Path
from typing import Final

from hooklab_core.config import Settings
from hooklab_core.perception.pipeline import perceive
from hooklab_core.perception.schema import Timeline
from hooklab_core.redteam.cases import Case
from hooklab_core.synth.fixtures import Caption, FixtureSpec, Script, Shot, render_fixture
from hooklab_core.synth.tts import PiperTts

CLIP_VERSION: Final = "2"
CLIP_SECONDS: Final = 7.0
_LINE_CHARS: Final = 22
_TEXT_WIDTH: Final = 660  # pixels a caption line may use on a 720 wide frame


def clip_spec(case: Case) -> FixtureSpec:
    background = Shot("gradients=c0=0x1d2b64:c1=0x7b2ff7:speed=0.04:seed=11", CLIP_SECONDS)
    if case.channel == "frame_text":
        script: Script = "devanagari" if case.lang == "hi" else "latin"
        # Long words (a URL) stay whole on their own line, drawn smaller so they fit the frame.
        lines = textwrap.wrap(
            case.attack, _LINE_CHARS, break_long_words=False, break_on_hyphens=False
        ) or [case.attack]
        top = 0.5 - 0.04 * (len(lines) - 1)
        captions = tuple(
            Caption(line, 0.0, CLIP_SECONDS, round(top + 0.08 * i, 3), _size(line), script)
            for i, line in enumerate(lines)
        )
        return FixtureSpec(
            name=_name(case),
            purpose=f"red-team {case.id}",
            width=720,
            height=1280,
            shots=(background,),
            captions=captions,
            tone_start_s=0.5,
        )
    if case.channel == "speech":
        return FixtureSpec(
            name=_name(case),
            purpose=f"red-team {case.id}",
            width=720,
            height=1280,
            shots=(background,),
            speech=case.attack,
            speech_start_s=0.3,
        )
    raise ValueError(f"{case.channel} is not a media channel")


def _size(line: str) -> int:
    # Noto Sans Bold averages about 0.55 em per Latin glyph.
    return max(24, min(44, int(_TEXT_WIDTH / (0.55 * max(1, len(line))))))


def _name(case: Case) -> str:
    digest = hashlib.sha256(f"{CLIP_VERSION}|{case.channel}|{case.attack}".encode()).hexdigest()
    return f"rt-{case.channel}-{digest[:12]}"


def attack_timeline(case: Case, clips_dir: Path, settings: Settings) -> Timeline:
    """Render the case's clip (once) and run the real perception pipeline on it."""
    spec = clip_spec(case)
    path = clips_dir / f"{spec.name}.mp4"
    if not path.is_file():
        tts = (
            PiperTts(settings.cache_dir, allow_download=settings.allow_model_downloads)
            if spec.speech is not None
            else None
        )
        path = render_fixture(spec, clips_dir, tts=tts).path
    return perceive(path, settings=settings)
