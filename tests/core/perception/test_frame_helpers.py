"""Pure helpers of the keyframe stage: scripts, reading choice, boxes, OCR scheduling, faces."""

from __future__ import annotations

import numpy as np
import pytest

from hooklab_core.media.normalize import proxy_size
from hooklab_core.perception.faces import face_sample
from hooklab_core.perception.geometry import BBox
from hooklab_core.perception.keyframes import select_ocr_frames, thumb
from hooklab_core.perception.ocr import choose_reading, keep_ocr_text, quad_bbox, script_of


@pytest.mark.parametrize(
    ("text", "script"),
    [
        ("STOP SCROLLING", "latin"),
        ("आज हम सीखेंगे", "devanagari"),
        ("5 टिप्स", "devanagari"),
        ("Reels के 5 tips", "mixed"),
        ("12:30", "other"),
        ("", "other"),
    ],
)
def test_script_of(text: str, script: str) -> None:
    assert script_of(text) == script


@pytest.mark.parametrize(
    ("latin", "devanagari", "expected"),
    [
        (("STOP", 0.98), ("STOP", 0.95), ("STOP", 0.98)),
        (("aaj ham", 0.41), ("आज हम", 0.93), ("आज हम", 0.93)),
        (("STOP", 0.97), ("सटप", 0.62), ("STOP", 0.97)),
        (("", 0.0), ("", 0.0), ("", 0.0)),
        (("", 0.0), ("टिप्स", 0.8), ("टिप्स", 0.8)),
    ],
)
def test_choose_reading_prefers_devanagari_only_when_it_reads_devanagari_better(
    latin: tuple[str, float], devanagari: tuple[str, float], expected: tuple[str, float]
) -> None:
    assert choose_reading(latin, devanagari) == expected


@pytest.mark.parametrize(
    ("latin", "devanagari", "expected"),
    [
        # Mixed lines from the OCR benchmark: the English recognizer silently skips the Hindi
        # words, so its confidence covers less of the line than the Devanagari reading does.
        (("Exam", 0.979), ("Exam से पहले", 0.97), ("Exam से पहले", 0.97)),
        (("5 minute", 0.996), ("सिफ़्र 5 minute", 0.961), ("सिफ़्र 5 minute", 0.961)),
        # A stray vowel sign on a Latin word changes that word, so the Latin reading stays.
        (("STOP SCROLLING", 0.99), ("STOP SCROLLINGा", 0.9), ("STOP SCROLLING", 0.99)),
        # Extra Devanagari that drops one of the Latin words is not a superset.
        (("Reels tips", 0.95), ("Reels के", 0.8), ("Reels tips", 0.95)),
    ],
)
def test_choose_reading_keeps_the_hindi_words_of_a_mixed_line(
    latin: tuple[str, float], devanagari: tuple[str, float], expected: tuple[str, float]
) -> None:
    assert choose_reading(latin, devanagari) == expected


@pytest.mark.parametrize(
    ("text", "score", "keep"),
    [
        ("STOP", 0.98, True),
        ("आज", 1.0, True),
        ("-", 0.57, False),
        ("...", 0.9, False),
        ("Hello", 0.3, False),
    ],
)
def test_keep_ocr_text_needs_a_letter_or_digit_and_a_confident_reading(
    text: str, score: float, keep: bool
) -> None:
    assert keep_ocr_text(text, score) is keep


def test_quad_bbox_takes_the_bounding_rectangle_and_clips() -> None:
    quad = np.array([[10, 20], [110, 18], [112, 60], [8, 62]], dtype=np.float32)
    assert quad_bbox(quad, width=200, height=100) == BBox.from_pixels(
        8, 18, 112, 62, width=200, height=100
    )
    outside = np.array([[-5, -5], [250, -5], [250, 150], [-5, 150]], dtype=np.float32)
    assert quad_bbox(outside, width=200, height=100) == BBox(x0=0, y0=0, x1=1, y1=1)


def _frame(value: int) -> np.ndarray:
    return np.full((64, 36, 3), value, dtype=np.uint8)


def test_identical_frames_reuse_the_first_ocr_result() -> None:
    thumbs = [thumb(_frame(100)) for _ in range(4)]
    assert select_ocr_frames([0.0, 0.25, 0.5, 0.75], thumbs) == [0, 0, 0, 0]


def test_changing_frames_each_get_ocr() -> None:
    thumbs = [thumb(_frame(v)) for v in (0, 80, 160, 240)]
    assert select_ocr_frames([0.0, 0.25, 0.5, 0.75], thumbs) == [0, 1, 2, 3]


def test_sparse_frames_are_capped_evenly_and_the_hook_is_never_capped() -> None:
    times = [0.0, 0.5, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
    thumbs = [thumb(_frame(v)) for v in range(0, 240, 30)]
    plan = select_ocr_frames(times, thumbs, horizon_s=1.0, max_sparse=2)
    assert plan[:2] == [0, 1]
    assert plan[2] == 2
    assert plan[7] == 7
    assert plan[3:7] == [None, None, None, None]


def test_reuse_follows_the_frame_that_actually_ran() -> None:
    thumbs = [thumb(_frame(v)) for v in (0, 0, 200, 200)]
    assert select_ocr_frames([0.0, 0.25, 0.5, 0.75], thumbs) == [0, 0, 2, 2]


def test_a_small_local_change_such_as_a_new_caption_word_reruns_ocr() -> None:
    base = np.full((1280, 720, 3), 30, dtype=np.uint8)
    changed = base.copy()
    changed[600:660, 300:420] = 255  # one new word: about 0.8% of the frame
    assert select_ocr_frames([0.0, 0.25], [thumb(base), thumb(changed)]) == [0, 1]


def test_sensor_noise_does_not_rerun_ocr() -> None:
    rng = np.random.default_rng(7)
    base = np.full((1280, 720, 3), 120, dtype=np.uint8)
    noisy = np.clip(base.astype(int) + rng.integers(-4, 5, base.shape), 0, 255).astype(np.uint8)
    assert select_ocr_frames([0.0, 0.25], [thumb(base), thumb(noisy)]) == [0, 0]


def test_select_ocr_frames_checks_lengths() -> None:
    with pytest.raises(ValueError, match="same length"):
        select_ocr_frames([0.0], [])


def test_face_sample_counts_faces_and_keeps_the_largest_area() -> None:
    boxes = [BBox(x0=0.1, y0=0.1, x1=0.3, y1=0.2), BBox(x0=0.5, y0=0.5, x1=0.9, y1=0.9)]
    sample = face_sample(1.25, boxes)
    assert sample.count == 2
    assert sample.t == 1.25
    assert sample.largest_area_frac == pytest.approx(0.16)
    assert face_sample(0.0, []).largest_area_frac == 0.0


@pytest.mark.parametrize(
    ("size", "expected"),
    [
        ((1080, 1920), (720, 1280)),
        ((1920, 1080), (1280, 720)),
        ((360, 640), (360, 640)),
        ((721, 1283), (720, 1282)),
        ((1080, 1080), (720, 720)),
    ],
)
def test_proxy_size_scales_the_short_side_to_720_without_upscaling(
    size: tuple[int, int], expected: tuple[int, int]
) -> None:
    assert proxy_size(*size) == expected


def test_ocr_detector_resize_is_configurable() -> None:
    """The detector's input size is the main OCR cost (perf pass, 2026-12-12): it is a setting,
    and the engine version changes with it so cached stages are not reused across sizes."""
    pytest.importorskip("rapidocr")
    from pathlib import Path

    from hooklab_core.perception.ocr import DET_LIMIT, RapidOcrEngine, _params

    params = _params(Path("x"), ("PP-OCRv6", "small", "ch"), ("PP-OCRv5", "mobile", "en"), 2, 960)
    assert params["Det.limit_side_len"] == 960
    assert params["Det.limit_type"] == "max"
    default = RapidOcrEngine(Path("x"))
    smaller = RapidOcrEngine(Path("x"), det_limit=640)
    assert default.det_limit == DET_LIMIT
    assert default.version != smaller.version
