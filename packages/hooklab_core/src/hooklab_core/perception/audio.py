"""Audio signals from the normalized 16 kHz mono track: level, leading silence, loudness ramp.

Levels are RMS in dBFS (a full scale sine reads -3.01 dBFS). This is not LUFS loudness; the UI says
"level", never "LUFS".
"""

from __future__ import annotations

import math
import wave
from collections.abc import Sequence
from pathlib import Path
from typing import Final

import numpy as np
from numpy.typing import NDArray

from hooklab_core.perception.schema import AudioResult
from hooklab_core.perception.windows import WindowSpan, window_grid

SILENCE_FLOOR_DBFS: Final = -90.0
SILENCE_THRESHOLD_DBFS: Final = -45.0
FRAME_S: Final = 0.02
MIN_SOUND_S: Final = 0.1
VERSION: Final = "audio-1"


def _db(power: float) -> float:
    if power <= 0.0:
        return SILENCE_FLOOR_DBFS
    return max(SILENCE_FLOOR_DBFS, 10.0 * math.log10(power))


def frame_rms_dbfs(
    samples: NDArray[np.float32], sample_rate: int, frame_s: float = FRAME_S
) -> NDArray[np.float64]:
    """RMS level of consecutive frames in dBFS, floored at :data:`SILENCE_FLOOR_DBFS`."""
    n = max(1, round(sample_rate * frame_s))
    count = max(1, math.ceil(len(samples) / n))
    padded = np.zeros(count * n, dtype=np.float64)
    padded[: len(samples)] = samples
    power = np.mean(padded.reshape(count, n) ** 2, axis=1)
    with np.errstate(divide="ignore"):
        levels = 10.0 * np.log10(power)
    return np.asarray(
        np.maximum(
            np.nan_to_num(levels, nan=SILENCE_FLOOR_DBFS, neginf=SILENCE_FLOOR_DBFS),
            SILENCE_FLOOR_DBFS,
        )
    )


def leading_silence_s(
    samples: NDArray[np.float32],
    sample_rate: int,
    *,
    threshold_dbfs: float = SILENCE_THRESHOLD_DBFS,
    frame_s: float = FRAME_S,
    min_sound_s: float = MIN_SOUND_S,
) -> float:
    """Seconds before the first sustained sound (clicks under ``min_sound_s`` are ignored)."""
    duration = len(samples) / sample_rate
    if len(samples) == 0:
        return 0.0
    n = max(1, round(sample_rate * frame_s))
    step = n / sample_rate
    need = max(1, round(min_sound_s / step))
    run = 0
    for i, loud in enumerate(frame_rms_dbfs(samples, sample_rate, frame_s) > threshold_dbfs):
        run = run + 1 if loud else 0
        if run >= need:
            return min(duration, (i - need + 1) * step)
    return duration


def window_levels_dbfs(
    samples: NDArray[np.float32], sample_rate: int, spans: Sequence[WindowSpan]
) -> list[float]:
    """RMS level of each window in dBFS."""
    levels = []
    for span in spans:
        seg = samples[round(span.start * sample_rate) : round(span.end * sample_rate)]
        levels.append(
            _db(float(np.mean(seg.astype(np.float64) ** 2))) if seg.size else SILENCE_FLOOR_DBFS
        )
    return levels


def loudness_slope(levels_db: Sequence[float], centers_s: Sequence[float]) -> float:
    """Least squares slope of level against time, in dB per second (0 with fewer than 2 points)."""
    if len(levels_db) < 2 or len(set(centers_s)) < 2:
        return 0.0
    slope = np.polyfit(
        np.asarray(centers_s, dtype=np.float64), np.asarray(levels_db, dtype=np.float64), 1
    )[0]
    return float(slope)


def read_wav_mono(path: Path) -> tuple[NDArray[np.float32], int]:
    """Read PCM WAV (8, 16 or 32 bit) as mono float32 in ``[-1, 1]``."""
    with wave.open(str(path), "rb") as w:
        channels, width, rate = w.getnchannels(), w.getsampwidth(), w.getframerate()
        raw = w.readframes(w.getnframes())
    if width == 2:
        data = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif width == 4:
        data = (np.frombuffer(raw, dtype="<i4").astype(np.float64) / 2147483648.0).astype(
            np.float32
        )
    elif width == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        raise ValueError(f"unsupported WAV sample width: {width} bytes")
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1).astype(np.float32)
    return data, rate


def analyse_audio(wav: Path | None, duration_s: float) -> AudioResult:
    """Summarise the audio track; ``wav=None`` means the source had no audio stream."""
    spans = window_grid(duration_s)
    if wav is None:
        return AudioResult(
            has_audio=False,
            leading_silence_s=duration_s,
            window_dbfs=[],
            mean_dbfs=SILENCE_FLOOR_DBFS,
            peak_dbfs=SILENCE_FLOOR_DBFS,
            slope_db_per_s=0.0,
        )
    samples, rate = read_wav_mono(wav)
    levels = window_levels_dbfs(samples, rate, spans)
    peak = float(np.abs(samples).max()) if samples.size else 0.0
    return AudioResult(
        has_audio=True,
        leading_silence_s=min(duration_s, leading_silence_s(samples, rate)),
        window_dbfs=levels,
        mean_dbfs=_db(float(np.mean(samples.astype(np.float64) ** 2)))
        if samples.size
        else SILENCE_FLOOR_DBFS,
        peak_dbfs=max(SILENCE_FLOOR_DBFS, 20.0 * math.log10(peak))
        if peak > 0
        else SILENCE_FLOOR_DBFS,
        slope_db_per_s=loudness_slope(levels, [s.center for s in spans]),
    )
