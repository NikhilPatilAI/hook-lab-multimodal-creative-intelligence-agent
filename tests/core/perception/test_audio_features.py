"""Audio features: RMS level in dBFS, leading silence, loudness ramp."""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from hooklab_core.perception.audio import (
    SILENCE_FLOOR_DBFS,
    frame_rms_dbfs,
    leading_silence_s,
    loudness_slope,
    read_wav_mono,
    window_levels_dbfs,
)
from hooklab_core.perception.windows import window_grid

SR = 16_000


def _tone(seconds: float, amp: float = 1.0, freq: float = 440.0) -> np.ndarray:
    t = np.arange(int(SR * seconds)) / SR
    return (amp * np.sin(2 * np.pi * freq * t)).astype(np.float32)


def _silence(seconds: float) -> np.ndarray:
    return np.zeros(int(SR * seconds), np.float32)


def test_silence_sits_on_the_floor() -> None:
    assert bool(np.all(frame_rms_dbfs(_silence(1.0), SR) == SILENCE_FLOOR_DBFS))


def test_full_scale_sine_is_minus_3_dbfs() -> None:
    assert np.allclose(frame_rms_dbfs(_tone(1.0), SR), -3.01, atol=0.1)


def test_leading_silence_before_a_tone() -> None:
    x = np.concatenate([_silence(0.5), _tone(1.0, amp=0.5)])
    assert leading_silence_s(x, SR) == pytest.approx(0.5, abs=0.02)


def test_all_silent_audio_is_silent_throughout() -> None:
    assert leading_silence_s(_silence(2.0), SR) == pytest.approx(2.0)


def test_sound_from_the_start_has_no_leading_silence() -> None:
    assert leading_silence_s(_tone(1.0), SR) == 0.0


def test_a_click_does_not_end_the_silence() -> None:
    x = np.concatenate([_silence(1.0), _tone(1.0, amp=0.5)])
    x[8000:8080] = 0.9
    assert leading_silence_s(x, SR) == pytest.approx(1.0, abs=0.02)


def test_ramp_up_has_a_positive_slope() -> None:
    centers = [0.25 + 0.5 * i for i in range(10)]
    levels = [-40.0 + 5.0 * i for i in range(10)]
    assert loudness_slope(levels, centers) == pytest.approx(10.0)


def test_flat_level_and_single_point_have_zero_slope() -> None:
    assert loudness_slope([-20.0] * 4, [0.25, 0.75, 1.25, 1.75]) == pytest.approx(0.0)
    assert loudness_slope([-20.0], [0.25]) == 0.0


def test_window_levels_follow_the_signal() -> None:
    x = np.concatenate([_silence(1.0), _tone(1.0)])
    levels = window_levels_dbfs(x, SR, window_grid(2.0))
    assert levels[:2] == [SILENCE_FLOOR_DBFS, SILENCE_FLOOR_DBFS]
    assert levels[2:] == [pytest.approx(-3.01, abs=0.1)] * 2


@settings(deadline=None)
@given(st.lists(st.floats(min_value=-1.0, max_value=1.0, width=32), min_size=1, max_size=4000))
def test_leading_silence_is_inside_the_clip(samples: list[float]) -> None:
    x = np.asarray(samples, np.float32)
    assert 0.0 <= leading_silence_s(x, SR) <= len(x) / SR + 1e-9


def test_wav_round_trip(tmp_path: Path) -> None:
    pcm = (_tone(0.25, amp=0.5) * 32767).astype("<i2")
    path = tmp_path / "a.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    samples, rate = read_wav_mono(path)
    assert rate == SR
    assert samples.dtype == np.float32
    assert len(samples) == len(pcm)
    assert float(np.abs(samples).max()) == pytest.approx(0.5, abs=1e-3)
