"""Tier 0 hook features: a fixed, named vector measured only from the timeline."""

from __future__ import annotations

import math

from tests.core.server.timeline_factory import make_timeline

from hooklab_core.modeling.features import (
    ABSENT_S,
    FEATURE_NAMES,
    feature_vector,
    tier0_features,
)
from hooklab_core.perception.geometry import BBox
from hooklab_core.perception.schema import FaceSample, OcrLine, Timeline, Transcript, Word


def _with(timeline: Timeline, **changes: object) -> Timeline:
    return timeline.model_copy(update=changes)


def _box() -> BBox:
    return BBox(x0=0.1, y0=0.1, x1=0.6, y1=0.2)


def test_feature_names_are_unique_and_about_forty() -> None:
    assert len(set(FEATURE_NAMES)) == len(FEATURE_NAMES)
    assert 38 <= len(FEATURE_NAMES) <= 48


def test_the_vector_follows_the_names() -> None:
    features = tier0_features(make_timeline())
    assert list(features) == list(FEATURE_NAMES)
    assert feature_vector(make_timeline()) == [features[name] for name in FEATURE_NAMES]


def test_measured_values_from_a_silent_dead_opening() -> None:
    f = tier0_features(make_timeline())
    assert f["leading_silence_s"] == 3.0
    assert f["dead_windows_5s"] == 1.0
    assert f["cuts_5s"] == 0.0
    assert f["t_first_cut"] == ABSENT_S
    assert f["has_audio"] == 1.0
    assert f["aspect_ratio"] == 1280 / 720
    assert f["motion_w0"] == 0.0


def test_a_signal_that_did_not_run_is_missing_not_absent() -> None:
    f = tier0_features(make_timeline())  # no transcript: speech recognition did not run
    assert math.isnan(f["t_first_word"])
    assert math.isnan(f["words_5s"])
    # a window the clip does not have is missing too
    assert math.isnan(f["motion_w9"])


def test_a_silent_video_has_no_speech_rather_than_missing_speech() -> None:
    base = make_timeline()
    silent = _with(base, video=base.video.model_copy(update={"has_audio": False}))
    f = tier0_features(silent)
    assert f["t_first_word"] == ABSENT_S
    assert f["words_5s"] == 0.0


def test_first_word_text_and_face_times() -> None:
    words = [
        Word(text="arre", start=1.2, end=1.5),
        Word(text="suno", start=1.6, end=2.0),
        Word(text="late", start=6.0, end=6.4),
    ]
    transcript = Transcript(
        engine="faster-whisper",
        model="small",
        language="hi",
        language_probability=0.9,
        text="arre suno late",
        romanized=None,
        words=words,
    )
    ocr = [
        OcrLine(
            t=2.5,
            text="WAIT",
            script="latin",
            confidence=0.95,
            bbox=_box(),
            text_height_frac=0.08,
            contrast_ratio=7.0,
            in_safe_zone=True,
        ),
        OcrLine(  # below the confidence floor: ignored, like the assembler does
            t=0.25,
            text="noise",
            script="latin",
            confidence=0.1,
            bbox=_box(),
            text_height_frac=0.5,
            contrast_ratio=21.0,
            in_safe_zone=False,
        ),
    ]
    faces = [
        FaceSample(t=0.0, count=0, largest_area_frac=0.0, boxes=[]),
        FaceSample(t=0.75, count=2, largest_area_frac=0.2, boxes=[_box(), _box()]),
    ]
    f = tier0_features(
        _with(make_timeline(), transcript=transcript, ocr=ocr, faces=faces, cuts=[0.4, 3.0, 7.0])
    )
    assert f["t_first_word"] == 1.2
    assert f["words_5s"] == 2.0
    assert f["lang_hi"] == 1.0
    assert f["t_first_text"] == 2.5
    assert f["max_text_height_5s"] == 0.08
    assert f["t_first_face"] == 0.75
    assert f["max_face_area_5s"] == 0.2
    assert f["cuts_5s"] == 2.0
    assert f["t_first_cut"] == 0.4
