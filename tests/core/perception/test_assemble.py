"""Timeline assembly: window flags, dead windows, evidence chips and the JSON Schema."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from hooklab_core.perception.assemble import (
    LOW_MOTION,
    OCR_MIN_CONFIDENCE,
    build_timeline,
    timeline_json_schema,
)
from hooklab_core.perception.geometry import BBox
from hooklab_core.perception.schema import (
    AudioResult,
    FaceSample,
    KeyframeResult,
    OcrLine,
    Timeline,
    Transcript,
    VideoInfo,
    VisualResult,
    VisualWindow,
    Word,
)
from hooklab_core.perception.windows import window_grid

SCHEMA_FILE = Path(__file__).resolve().parents[3] / "docs" / "schemas" / "timeline.schema.json"
unit = st.floats(min_value=0.0, max_value=1.0, allow_nan=False)


def _video(
    duration: float, width: int = 720, height: int = 1280, has_audio: bool = True
) -> VideoInfo:
    orientation = "portrait" if height > width else "landscape" if width > height else "square"
    return VideoInfo(
        sha256="0" * 64,
        filename="clip.mp4",
        duration_s=duration,
        width=width,
        height=height,
        fps=30.0,
        has_audio=has_audio,
        orientation=orientation,
        container="isobmff",
        video_codec="h264",
        audio_codec="aac" if has_audio else None,
    )


@st.composite
def bboxes(draw: st.DrawFn) -> BBox:
    x0, x1 = sorted((draw(unit), draw(unit)))
    y0, y1 = sorted((draw(unit), draw(unit)))
    return BBox(x0=x0, y0=y0, x1=x1, y1=y1)


@st.composite
def parts(draw: st.DrawFn) -> dict[str, Any]:
    duration = draw(st.floats(min_value=0.5, max_value=60.0, allow_nan=False))
    n = len(window_grid(duration))
    width, height = draw(st.sampled_from([(720, 1280), (1280, 720), (720, 720)]))
    has_audio = draw(st.booleans())
    t = st.floats(min_value=0.0, max_value=duration, exclude_max=True, allow_nan=False)
    visual = VisualResult(
        analysed_fps=30.0,
        windows=[
            VisualWindow(
                motion=draw(unit), brightness=draw(unit), colorfulness=draw(st.floats(0, 200))
            )
            for _ in range(n)
        ],
        cuts=sorted(set(draw(st.lists(t, max_size=8)))),
        mean_motion=draw(unit),
    )
    faces = sorted(
        (
            FaceSample(
                t=draw(t),
                count=c,
                largest_area_frac=draw(unit),
                boxes=[draw(bboxes()) for _ in range(c)],
            )
            for c in draw(st.lists(st.integers(0, 3), max_size=12))
        ),
        key=lambda f: f.t,
    )
    ocr = sorted(
        (
            OcrLine(
                t=draw(t),
                text=draw(st.text(min_size=1, max_size=12)),
                script="latin",
                confidence=draw(unit),
                bbox=draw(bboxes()),
                text_height_frac=draw(unit),
                contrast_ratio=draw(st.floats(min_value=1.0, max_value=21.0)),
                in_safe_zone=draw(st.none() | st.booleans()),
            )
            for _ in range(draw(st.integers(0, 10)))
        ),
        key=lambda line: line.t,
    )
    keyframes = KeyframeResult(
        sampled=20,
        ocr_frames=len(ocr),
        ocr_available=draw(st.booleans()),
        faces_available=draw(st.booleans()),
        faces=faces,
        ocr=ocr,
    )
    words = []
    for start in sorted(draw(st.lists(t, max_size=15))):
        end = min(start + draw(st.floats(min_value=0.05, max_value=0.6)), duration)
        if end > start:
            words.append(Word(text="w", start=start, end=end, probability=draw(unit)))
    transcript = draw(
        st.none()
        | st.just(
            Transcript(
                engine="test",
                model="test",
                language="en",
                language_probability=0.9,
                text=" ".join(w.text for w in words),
                romanized=None,
                words=words,
            )
        )
    )
    audio = AudioResult(
        has_audio=has_audio,
        leading_silence_s=draw(st.floats(min_value=0.0, max_value=duration)),
        window_dbfs=[draw(st.floats(min_value=-90.0, max_value=0.0)) for _ in range(n)]
        if has_audio
        else [],
        mean_dbfs=-20.0 if has_audio else -90.0,
        peak_dbfs=-3.0 if has_audio else -90.0,
        slope_db_per_s=draw(st.floats(min_value=-30.0, max_value=30.0)),
    )
    return {
        "video": _video(duration, width, height, has_audio),
        "visual": visual,
        "keyframes": keyframes,
        "audio": audio,
        "transcript": transcript,
    }


@settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(parts())
def test_timeline_invariants(p: dict[str, Any]) -> None:
    tl = build_timeline(**p)
    duration = p["video"].duration_s
    kf: KeyframeResult = p["keyframes"]
    transcript: Transcript | None = p["transcript"]
    assert [(w.start, w.end) for w in tl.windows] == [
        (s.start, s.end) for s in window_grid(duration)
    ]
    for w in tl.windows:
        if transcript is None:
            assert w.has_speech is None
        else:
            assert w.has_speech == any(
                x.start < w.end and x.end > w.start for x in transcript.words
            )
        if kf.ocr_available:
            assert w.has_text == any(
                w.start <= line.t < w.end and line.confidence >= OCR_MIN_CONFIDENCE
                for line in kf.ocr
            )
        else:
            assert w.has_text is None
        if kf.faces_available:
            assert w.has_face == any(w.start <= f.t < w.end and f.count > 0 for f in kf.faces)
        else:
            assert w.has_face is None
        assert w.cut_count == sum(w.start <= c < w.end for c in p["visual"].cuts)
        signals = (w.has_speech, w.has_text, w.has_face)
        if w.motion >= LOW_MOTION or True in signals:
            assert w.dead is False
        elif None in signals:
            assert w.dead is None
        else:
            assert w.dead is True
        if not p["audio"].has_audio:
            assert w.loudness_dbfs is None
    ids = [e.id for e in tl.evidence]
    assert len(ids) == len(set(ids))
    assert all(e.t is None or 0.0 <= e.t <= duration for e in tl.evidence)
    assert {f"ev.dead.w{w.index:02d}" for w in tl.windows if w.dead} <= set(ids)
    data = tl.model_dump(mode="json")
    assert Timeline.model_validate(data) == tl
    jsonschema.Draft202012Validator(timeline_json_schema()).validate(data)


def _simple_parts() -> dict[str, Any]:
    duration = 8.0
    n = len(window_grid(duration))
    words = [
        Word(text=t, start=s, end=s + 0.3, probability=0.9)
        for t, s in [("stop", 1.2), ("now", 1.6), ("ok", 2.0)]
    ]
    return {
        "video": _video(duration),
        "visual": VisualResult(
            analysed_fps=30.0,
            windows=[
                VisualWindow(motion=0.0 if i < 2 else 0.05, brightness=0.5, colorfulness=10.0)
                for i in range(n)
            ],
            cuts=[1.0, 3.0, 6.0],
            mean_motion=0.04,
        ),
        "keyframes": KeyframeResult(
            sampled=23,
            ocr_frames=3,
            ocr_available=True,
            faces_available=True,
            faces=[
                FaceSample(
                    t=2.0,
                    count=1,
                    largest_area_frac=0.1,
                    boxes=[BBox(x0=0.3, y0=0.3, x1=0.6, y1=0.5)],
                )
            ],
            ocr=[
                OcrLine(
                    t=0.5,
                    text="Stop scrolling",
                    script="latin",
                    confidence=0.95,
                    bbox=BBox(x0=0.1, y0=0.8, x1=0.9, y1=0.85),
                    text_height_frac=0.05,
                    contrast_ratio=4.5,
                    in_safe_zone=False,
                )
            ],
        ),
        "audio": AudioResult(
            has_audio=True,
            leading_silence_s=1.1,
            window_dbfs=[-90.0, -90.0] + [-20.0] * (n - 2),
            mean_dbfs=-22.0,
            peak_dbfs=-6.0,
            slope_db_per_s=2.5,
        ),
        "transcript": Transcript(
            engine="test",
            model="test",
            language="en",
            language_probability=0.99,
            text="stop now ok",
            romanized=None,
            words=words,
        ),
    }


def test_evidence_chips_for_a_known_clip() -> None:
    tl = build_timeline(**_simple_parts())
    ev = {e.id: e for e in tl.evidence}
    assert (ev["ev.first_word"].t, ev["ev.first_word"].value) == (1.2, 1.2)
    assert ev["ev.first_text"].t == 0.5
    assert ev["ev.first_face"].t == 2.0
    assert ev["ev.leading_silence"].value == pytest.approx(1.1)
    assert ev["ev.cuts_5s"].value == 2
    assert ev["ev.loudness_ramp"].value == pytest.approx(2.5)
    assert ev["ev.text_size"].value == pytest.approx(5.0)
    assert ev["ev.text_contrast"].value == pytest.approx(4.5)
    assert ev["ev.safe_zone"].value == 1
    assert ev["ev.speech_rate"].value == pytest.approx(3 / (2.3 - 1.2))
    assert ev["ev.motion_5s"].unit == "0-1"
    # Window 0 is still, silent and empty; window 1 has the text; window 2 moves.
    assert [w.dead for w in tl.windows[:3]] == [True, False, False]
    assert "ev.dead.w00" in ev
    assert all(e.label and e.detail for e in tl.evidence)


def test_dead_windows_are_evidence() -> None:
    p = _simple_parts()
    p["keyframes"] = p["keyframes"].model_copy(update={"ocr": [], "faces": []})
    p["transcript"] = p["transcript"].model_copy(update={"words": [], "text": ""})
    tl = build_timeline(**p)
    assert [w.dead for w in tl.windows[:3]] == [True, True, False]
    ids = {e.id for e in tl.evidence}
    assert {"ev.dead.w00", "ev.dead.w01"} <= ids
    ev = {e.id: e for e in tl.evidence}
    assert ev["ev.first_word"].value is None
    assert "no speech" in ev["ev.first_word"].detail


def test_unavailable_stages_give_unknown_not_absent() -> None:
    p = _simple_parts()
    p["transcript"] = None
    p["keyframes"] = p["keyframes"].model_copy(
        update={"ocr_available": False, "faces_available": False, "ocr": [], "faces": []}
    )
    tl = build_timeline(**p)
    assert all(
        w.has_speech is None and w.has_text is None and w.has_face is None for w in tl.windows
    )
    ev = {e.id: e for e in tl.evidence}
    assert ev["ev.first_word"].value is None
    assert "unavailable" in ev["ev.first_word"].detail


def test_window_count_must_match_the_video() -> None:
    p = _simple_parts()
    p["visual"] = p["visual"].model_copy(update={"windows": p["visual"].windows[:3]})
    with pytest.raises(ValueError, match="windows"):
        build_timeline(**p)


def test_committed_json_schema_is_current() -> None:
    expected = (
        json.dumps(timeline_json_schema(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    )
    assert SCHEMA_FILE.read_text(encoding="utf-8") == expected, "run: uv run hooklab schema --write"


def test_safe_zone_counts_distinct_text_lines_not_frame_samples() -> None:
    p = _simple_parts()
    line = p["keyframes"].ocr[0]
    repeated = [line.model_copy(update={"t": t}) for t in (0.5, 0.75, 1.0, 1.25)]
    repeated.append(line.model_copy(update={"t": 1.5, "text": "STOP  scrolling!"}))
    inside = line.model_copy(update={"t": 2.0, "text": "Part 2", "in_safe_zone": True})
    p["keyframes"] = p["keyframes"].model_copy(update={"ocr": [*repeated, inside]})
    ev = {e.id: e for e in build_timeline(**p).evidence}
    assert ev["ev.safe_zone"].value == 1
    assert ev["ev.safe_zone"].t == 0.5
    assert "1 of 2 text lines" in ev["ev.safe_zone"].detail
