"""Tier 1 embedding helpers: frame times, pixels, audio pooling, hook text, compact storage."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from tests.core.server.timeline_factory import make_timeline

from hooklab_core.modeling.embeddings import (
    AUDIO_DIM,
    DECODE_FPS,
    N_FRAMES,
    TEXT_DIM,
    VISUAL_DIM,
    ClipEmbedder,
    ClipEmbedding,
    audio_pool_frames,
    frame_indices,
    frame_times,
    hook_text,
    siglip_pixels,
)
from hooklab_core.perception.geometry import BBox
from hooklab_core.perception.schema import OcrLine, Timeline, Transcript, Word


def test_frame_times_are_bin_centres_over_the_first_five_seconds() -> None:
    times = frame_times(10.0)
    assert len(times) == N_FRAMES
    assert times[0] == pytest.approx(0.3125)
    assert times[-1] == pytest.approx(4.6875)
    assert times == sorted(set(times))


def test_frame_times_shrink_to_a_short_video() -> None:
    times = frame_times(2.0)
    assert len(times) == N_FRAMES
    assert times[-1] < 2.0


def test_frame_indices_land_on_the_decode_grid_and_never_overrun() -> None:
    idx = frame_indices(frame_times(10.0), available=80)
    assert idx == [round(t * DECODE_FPS) for t in frame_times(10.0)]
    assert frame_indices(frame_times(10.0), available=3) == [2] * 8
    assert frame_indices(frame_times(0.5), available=9)[0] == 0


def test_siglip_pixels_rescale_to_minus_one_one_channels_first() -> None:
    frames = np.zeros((2, 224, 224, 3), dtype=np.uint8)
    frames[1] = 255
    x = siglip_pixels(frames)
    assert x.shape == (2, 3, 224, 224)
    assert x.dtype == np.float32
    assert float(x[0].min()) == -1.0
    assert float(x[1].max()) == 1.0


def test_audio_pool_frames_covers_only_real_audio_in_the_hook() -> None:
    assert audio_pool_frames(16000 * 10) == 250  # 5 s of 20 ms encoder frames
    assert audio_pool_frames(16000 * 2) == 100
    assert audio_pool_frames(0) == 0


def _with_text(words: list[Word], ocr: list[str]) -> Timeline:
    base = make_timeline()
    transcript = Transcript(
        engine="t",
        model="t",
        language="en",
        language_probability=None,
        text=" ".join(w.text for w in words),
        romanized=None,
        words=words,
    )
    lines = [
        OcrLine(
            t=1.0 + i,
            text=text,
            script="latin",
            confidence=0.9,
            bbox=BBox(x0=0.1, y0=0.1, x1=0.5, y1=0.2),
            text_height_frac=0.05,
            contrast_ratio=4.5,
            in_safe_zone=True,
        )
        for i, text in enumerate(ocr)
    ]
    return base.model_copy(update={"transcript": transcript, "ocr": lines})


def test_hook_text_keeps_the_first_five_seconds_and_dedupes_on_screen_text() -> None:
    timeline = _with_text(
        [Word(text="stop", start=0.2, end=0.5), Word(text="later", start=6.0, end=6.3)],
        ["SALE TODAY", "SALE TODAY", "after"],
    )
    timeline.ocr[2] = timeline.ocr[2].model_copy(update={"t": 7.0})
    text = hook_text(timeline)
    assert text is not None
    assert "stop" in text
    assert "later" not in text
    assert text.count("SALE TODAY") == 1
    assert "after" not in text


def test_hook_text_is_none_without_speech_or_text() -> None:
    assert hook_text(_with_text([], [])) is None


def test_clip_embedding_round_trips_through_the_timeline_field() -> None:
    rng = np.random.default_rng(0)
    clip = ClipEmbedding(
        version="emb-test",
        visual=rng.normal(size=(N_FRAMES, VISUAL_DIM)).astype(np.float32),
        audio=rng.normal(size=AUDIO_DIM).astype(np.float32),
        text=None,
    )
    back = ClipEmbedding.from_set(clip.to_set())
    assert back.version == "emb-test"
    assert back.text is None
    assert back.audio is not None
    np.testing.assert_allclose(back.visual, clip.visual, rtol=1e-3, atol=1e-3)
    np.testing.assert_allclose(back.audio, clip.audio, rtol=1e-3, atol=1e-3)
    assert len(clip.to_set().visual) < N_FRAMES * VISUAL_DIM * 3  # float16, base64


class _Vision:
    def embed(self, frames: np.ndarray) -> np.ndarray:
        return np.ones((frames.shape[0], VISUAL_DIM), dtype=np.float32)


class _Audio:
    def embed(self, audio: np.ndarray) -> np.ndarray | None:
        return np.full(AUDIO_DIM, 2.0, dtype=np.float32) if audio.size else None


class _Text:
    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        return [[0.5] * TEXT_DIM for _ in texts]


def test_clip_embedder_uses_each_modality_and_marks_missing_ones() -> None:
    embedder = ClipEmbedder(
        vision=_Vision(),
        audio=_Audio(),
        text=_Text(),
        read_frames=lambda _p, _f, _d, _t: np.zeros((80, 224, 224, 3), dtype=np.uint8),
        read_audio=lambda _p, _f, _t: np.zeros(0, dtype=np.float32),
    )
    timeline = _with_text([Word(text="hi", start=0.1, end=0.3)], [])
    clip = embedder.embed(Path("x.mp4"), "mp4", timeline, timeout_s=10)
    assert clip.visual.shape == (N_FRAMES, VISUAL_DIM)
    assert clip.audio is None  # silent decode: no audio track
    assert clip.text is not None
    assert clip.text.shape == (TEXT_DIM,)
    assert clip.version == embedder.version
