"""Turning a perceived SnapUGC video into a library row: text from the first seconds, the label as
given, and nothing when the video says and shows no text."""

from __future__ import annotations

import pytest
from tests.core.server.timeline_factory import make_timeline

from hooklab_core.perception.geometry import BBox
from hooklab_core.perception.schema import OcrLine
from hooklab_core.retrieval.build import library_item


def _line(text: str, confidence: float = 0.9) -> OcrLine:
    return OcrLine(
        t=0.5,
        text=text,
        script="latin",
        confidence=confidence,
        bbox=BBox(x0=0.1, y0=0.1, x1=0.6, y1=0.2),
        text_height_frac=0.05,
        contrast_ratio=7.0,
        in_safe_zone=True,
    )


def test_a_video_with_on_screen_text_becomes_an_item() -> None:
    timeline = make_timeline().model_copy(
        update={"ocr": [_line("3 mistakes every beginner makes")]}
    )
    item = library_item("abc123", "train", 0.83, timeline)
    assert item is not None
    assert item.source == "snapugc"
    assert item.source_id == "abc123"
    assert item.split == "train"
    assert item.label == pytest.approx(0.83)
    assert item.hook_text == "3 mistakes every beginner makes"
    assert item.language == "und"
    assert item.features.leading_silence_s == pytest.approx(3.0)


def test_a_video_without_text_in_its_first_seconds_is_left_out() -> None:
    assert library_item("abc123", "train", 0.5, make_timeline()) is None


def test_the_test_split_never_enters_the_library() -> None:
    timeline = make_timeline().model_copy(update={"ocr": [_line("hello")]})
    with pytest.raises(ValueError, match="test"):
        library_item("abc123", "test", 0.5, timeline)


def test_low_confidence_ocr_never_becomes_library_text() -> None:
    timeline = make_timeline().model_copy(
        update={"ocr": [_line("pghelcbei.e llki", 0.55), _line("Watch till the end", 0.97)]}
    )
    item = library_item("abc123", "train", 0.5, timeline)
    assert item is not None
    assert item.hook_text == "Watch till the end"
    only_noise = make_timeline().model_copy(update={"ocr": [_line("p-gheltbei:c", 0.52)]})
    assert library_item("abc123", "train", 0.5, only_noise) is None
