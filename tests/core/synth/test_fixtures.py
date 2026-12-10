"""Synthetic fixture videos: specs are consistent, and FFmpeg renders them as described."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from hooklab_core.media.ffmpeg import QUIET, input_args, run_tool
from hooklab_core.media.probe import probe
from hooklab_core.synth.fixtures import (
    FIXTURES,
    Caption,
    FixtureSpec,
    Shot,
    build_fixtures,
    caption_png,
    drawtext_can_render,
    lavfi_source,
    render_fixture,
    spec_hash,
)


def test_fixture_names_are_unique_and_cover_the_spec() -> None:
    names = [f.name for f in FIXTURES]
    assert len(names) == len(set(names))
    assert {"slow_start", "strong_start", "static_slide", "hindi_text"} <= set(names)


@pytest.mark.parametrize("spec", FIXTURES, ids=lambda s: s.name)
def test_specs_are_self_consistent(spec) -> None:  # type: ignore[no-untyped-def]
    assert spec.duration_s > 0
    assert all(0 < c < spec.duration_s for c in spec.cut_times)
    for cap in spec.captions:
        assert 0 <= cap.start < cap.end <= spec.duration_s
        assert cap.text
        assert "\n" not in cap.text
    if spec.speech is not None:
        assert spec.has_audio
        assert 0 <= spec.speech_start_s < spec.duration_s


@pytest.mark.parametrize(
    ("text", "ok"),
    [
        ("STOP SCROLLING", True),
        ("आज हम सीखेंगे", True),  # the hindi_text caption: no reordering, no conjuncts
        ("दिन १ से ३०", False),  # the i sign is drawn before its consonant
        ("सिर्फ़", False),  # reph and a pre-base vowel sign
        ("क्या", False),  # a conjunct through the virama
    ],
)
def test_drawtext_can_render_only_text_that_needs_no_indic_shaping(text: str, ok: bool) -> None:
    assert drawtext_can_render(text) is ok


def test_captions_that_need_shaping_are_drawn_by_pillow(tmp_path: Path) -> None:
    caption = Caption(text="दिन १ से ३० क्या", start=0.0, end=1.0, y=0.5, script="devanagari")
    assert not caption.drawtext_ok
    png = caption_png(caption, tmp_path / "cap.png", max_width=720)
    with Image.open(png) as image:
        assert image.mode == "RGBA"
        width, height = image.size
        assert 0 < width <= 720
        assert height > caption.size
        # The text is drawn: the box holds white pixels, not only the translucent background.
        assert max(px[0] for px in image.get_flattened_data()) == 255


def test_a_shaped_caption_is_burned_into_the_frame(tmp_path: Path) -> None:
    spec = FixtureSpec(
        name="shaped",
        purpose="test",
        width=360,
        height=640,
        shots=(Shot("color=c=0x000000", 1.0),),
        captions=(Caption("क्या दिन है", 0.0, 1.0, 0.5, 40, "devanagari"),),
        has_audio=False,
    )
    out = render_fixture(spec, tmp_path, tts=None)
    frame = tmp_path / "frame.png"
    run_tool(
        "ffmpeg",
        [*QUIET, "-y", *input_args(out.path), "-frames:v", "1", str(frame)],
        timeout_s=60,
    )
    with Image.open(frame) as image:
        middle = image.convert("L").crop((0, 280, 360, 360))
        assert max(middle.get_flattened_data()) > 200  # white glyphs on a black frame


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("testsrc2", "testsrc2=s=720x1280:r=30:d=1.5"),
        ("color=c=0x0b1020", "color=c=0x0b1020:s=720x1280:r=30:d=1.5"),
    ],
)
def test_lavfi_source_adds_size_rate_and_duration(source: str, expected: str) -> None:
    assert lavfi_source(Shot(source, 1.5), 720, 1280) == expected


def test_hindi_fixture_has_devanagari_text() -> None:
    hindi = next(f for f in FIXTURES if f.name == "hindi_text")
    assert any(c.script == "devanagari" for c in hindi.captions)


def test_spec_hash_is_stable_and_sensitive() -> None:
    assert spec_hash(FIXTURES, "tts-a") == spec_hash(FIXTURES, "tts-a")
    assert spec_hash(FIXTURES, "tts-a") != spec_hash(FIXTURES, "tts-b")
    assert spec_hash(FIXTURES[:1], "tts-a") != spec_hash(FIXTURES, "tts-a")


@pytest.mark.media
def test_renders_a_silent_slide(tmp_path: Path) -> None:
    spec = next(f for f in FIXTURES if f.name == "static_slide")
    out = render_fixture(spec, tmp_path, tts=None)
    info = probe(out.path)
    assert (info.width, info.height) == (spec.width, spec.height)
    assert info.duration_s == pytest.approx(spec.duration_s, abs=0.1)
    assert not info.has_audio
    assert out.speech_onset_s is None


@pytest.mark.media
def test_build_skips_up_to_date_fixtures(tmp_path: Path) -> None:
    specs = tuple(f for f in FIXTURES if f.name == "static_slide")
    first = build_fixtures(tmp_path, specs=specs, tts=None)
    mtime = (tmp_path / first.fixtures[0].file).stat().st_mtime_ns
    second = build_fixtures(tmp_path, specs=specs, tts=None)
    assert second == first
    assert (tmp_path / second.fixtures[0].file).stat().st_mtime_ns == mtime
