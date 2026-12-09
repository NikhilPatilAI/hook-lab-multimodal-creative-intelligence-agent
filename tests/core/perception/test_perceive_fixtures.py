"""M2 definition of done: the real perception stack produces a valid timeline for every fixture,
and what it reports matches what the fixture generator actually rendered.

Runs Whisper, RapidOCR and YuNet on a CPU (models are downloaded once, pinned and verified).
CI uses Whisper tiny through ``HOOKLAB_ASR_MODEL=tiny``.
"""

from __future__ import annotations

import difflib
import math
import re
from pathlib import Path

import pytest

from hooklab_core.config import Settings
from hooklab_core.perception.pipeline import build_engines, perceive
from hooklab_core.perception.schema import Timeline
from hooklab_core.synth.fixtures import FixtureFile, build_fixtures
from hooklab_core.synth.tts import PiperTts, piper_available

pytestmark = [pytest.mark.media, pytest.mark.slow]

FIXTURES_DIR = Path(__file__).resolve().parents[2] / "fixtures" / "generated"
CUT_TOLERANCE_S = 0.1
SPEECH_ONSET_TOLERANCE_S = 0.5


def _similar(a: str, b: str) -> float:
    def norm(s: str) -> str:
        return " ".join(re.sub(r"[^\w\s]", " ", s.casefold()).split())

    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()


@pytest.fixture(scope="module")
def settings() -> Settings:
    return Settings()


@pytest.fixture(scope="module")
def results(settings: Settings) -> dict[str, tuple[FixtureFile, Timeline]]:
    if not piper_available():
        pytest.skip("piper-tts is not installed (hooklab-core[synth])")
    manifest = build_fixtures(FIXTURES_DIR, tts=PiperTts(settings.cache_dir))
    engines = build_engines(settings)
    if engines.asr is None or engines.ocr is None or engines.faces is None:
        pytest.skip("the perception extra is not installed")
    return {
        f.name: (f, perceive(f.path, settings=settings, engines=engines, cache=None))
        for f in manifest.fixtures
    }


@pytest.fixture(
    params=["slow_start", "strong_start", "static_slide", "hindi_text", "short_landscape"]
)
def case(
    request: pytest.FixtureRequest, results: dict[str, tuple[FixtureFile, Timeline]]
) -> tuple[FixtureFile, Timeline]:
    return results[request.param]


def test_every_fixture_gives_a_valid_timeline_with_every_stage_ok(
    case: tuple[FixtureFile, Timeline],
) -> None:
    fx, tl = case
    Timeline.model_validate_json(tl.model_dump_json())
    assert tl.video.duration_s == pytest.approx(fx.duration_s, abs=0.1)
    assert (tl.video.width, tl.video.height) == (fx.width, fx.height)
    assert len(tl.windows) == math.ceil(min(fx.duration_s, 5.0) / 0.5)
    statuses = {s.name: s.status for s in tl.stages}
    assert all(v == "ok" for k, v in statuses.items() if k != "asr"), tl.stages
    assert statuses["asr"] == ("ok" if fx.has_audio else "skipped")
    assert tl.warnings == []


def test_cuts_match_the_rendered_shot_changes(case: tuple[FixtureFile, Timeline]) -> None:
    fx, tl = case
    assert len(tl.cuts) == len(fx.cut_times), (tl.cuts, fx.cut_times)
    for got, want in zip(sorted(tl.cuts), fx.cut_times, strict=True):
        assert got == pytest.approx(want, abs=CUT_TOLERANCE_S)


def _caption_reading(tl: Timeline, t: float, y: float) -> str:
    """OCR lines at time t that cross the caption's vertical centre, left to right."""
    row = [line for line in tl.ocr if line.t == t and line.bbox.y0 <= y <= line.bbox.y1]
    return " ".join(line.text for line in sorted(row, key=lambda line: line.bbox.x0))


def test_ocr_reads_every_caption_while_it_is_on_screen(case: tuple[FixtureFile, Timeline]) -> None:
    fx, tl = case
    sampled = sorted({line.t for line in tl.ocr} | {f.t for f in tl.faces})
    for cap in fx.captions:
        shown = [t for t in sampled if cap.start <= t < cap.end]
        good = [t for t in shown if _similar(_caption_reading(tl, t, cap.y), cap.text) >= 0.8]
        assert shown, cap.text
        assert len(good) >= 0.9 * len(shown), (
            cap.text,
            [_caption_reading(tl, t, cap.y) for t in shown],
        )
        assert good[0] - cap.start <= 0.25 + 1e-6


def test_speech_is_transcribed_with_the_right_onset(case: tuple[FixtureFile, Timeline]) -> None:
    fx, tl = case
    if fx.speech_text is None:
        assert tl.transcript is None or tl.transcript.words == [], tl.transcript
        return
    assert tl.transcript is not None
    assert _similar(tl.transcript.text, fx.speech_text) >= 0.8, tl.transcript.text
    assert fx.speech_onset_s is not None
    assert tl.transcript.words[0].start == pytest.approx(
        fx.speech_onset_s, abs=SPEECH_ONSET_TOLERANCE_S
    )


def test_no_faces_are_invented(case: tuple[FixtureFile, Timeline]) -> None:
    _, tl = case
    assert all(w.has_face is False for w in tl.windows)
    assert all(f.count == 0 for f in tl.faces)


def test_safe_zone_is_checked_only_for_vertical_video(
    results: dict[str, tuple[FixtureFile, Timeline]],
) -> None:
    _, slide = results["static_slide"]
    assert slide.ocr
    assert all(line.in_safe_zone is False for line in slide.ocr)
    assert {e.id: e for e in slide.evidence}["ev.safe_zone"].value == 1
    _, landscape = results["short_landscape"]
    assert all(line.in_safe_zone is None for line in landscape.ocr)


def test_dead_windows_mark_the_empty_opening_only(
    results: dict[str, tuple[FixtureFile, Timeline]],
) -> None:
    _, slow = results["slow_start"]
    assert [w.dead for w in slow.windows] == [True] * 5 + [False] * 5
    assert {e.id for e in slow.evidence} >= {f"ev.dead.w{i:02d}" for i in range(5)}
    _, strong = results["strong_start"]
    assert not any(w.dead for w in strong.windows)


def test_devanagari_text_is_read_as_devanagari(
    results: dict[str, tuple[FixtureFile, Timeline]],
) -> None:
    _, tl = results["hindi_text"]
    assert any(line.script == "devanagari" for line in tl.ocr)
    first = {e.id: e for e in tl.evidence}["ev.first_text"]
    assert first.t is not None
    assert 0.5 <= first.t <= 0.75
