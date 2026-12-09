"""Keyframes: sampled frames at proxy resolution, run through face presence and OCR.

Sampling follows ``media.sampling``: 4 fps over the hook, 1 fps after. Faces run on every sample.
OCR is the expensive part, so it runs only where the picture changed: a frame that looks like the
last frame OCR ran on reuses that result, and samples after the hook are capped, evenly spread.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Final

import cv2
import numpy as np
from numpy.typing import NDArray

from hooklab_core.media.ffmpeg import QUIET, iter_raw_frames
from hooklab_core.media.sampling import DENSE_FPS, DENSE_UNTIL_S, SPARSE_FPS, sample_times
from hooklab_core.perception.faces import FaceEngine, face_sample
from hooklab_core.perception.ocr import OcrEngine, quad_bbox, script_of
from hooklab_core.perception.safezone import bbox_in_zone, zone_for
from hooklab_core.perception.schema import FaceSample, KeyframeResult, OcrLine
from hooklab_core.perception.text_metrics import patch_contrast
from hooklab_core.perception.windows import HOOK_HORIZON_S

VERSION: Final = "keyframes-2"
MAX_SPARSE_OCR: Final = 24
OCR_SAME_THRESHOLD: Final = 0.03  # mean absolute change inside one block of an 8 by 8 grid
_THUMB: Final = 64
_BLOCK: Final = 8


def thumb(rgb: NDArray[np.uint8]) -> NDArray[np.float32]:
    """A small grayscale signature used to tell whether the picture changed."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    small = cv2.resize(gray, (_THUMB, _THUMB), interpolation=cv2.INTER_AREA)
    out: NDArray[np.float32] = small.astype(np.float32) / 255.0
    return out


def frame_change(a: NDArray[np.float32], b: NDArray[np.float32]) -> float:
    """The largest mean absolute change in any block of an 8 by 8 grid. A frame wide mean would
    miss one new caption word (under 1% of the frame); the block maximum does not."""
    n = _THUMB // _BLOCK
    blocks = np.abs(a - b).reshape(_BLOCK, n, _BLOCK, n).mean(axis=(1, 3))
    return float(blocks.max())


class OcrScheduler:
    """Decides, frame by frame, whether OCR runs (returns its own index), reuses an earlier
    frame's result (returns that index) or skips a capped sparse frame (returns ``None``)."""

    def __init__(
        self,
        times: Sequence[float],
        *,
        horizon_s: float = HOOK_HORIZON_S,
        max_sparse: int = MAX_SPARSE_OCR,
        same_threshold: float = OCR_SAME_THRESHOLD,
    ) -> None:
        sparse = [i for i, t in enumerate(times) if t >= horizon_s]
        if len(sparse) <= max_sparse:
            keep = set(sparse)
        elif max_sparse <= 0:
            keep = set()
        else:
            keep = {sparse[int(k)] for k in np.linspace(0, len(sparse) - 1, max_sparse).round()}
        self._skip = set(sparse) - keep
        self._threshold = same_threshold
        self._ref: int | None = None
        self._ref_thumb: NDArray[np.float32] | None = None

    def decide(self, index: int, signature: NDArray[np.float32]) -> int | None:
        if index in self._skip:
            return None
        if (
            self._ref is not None
            and self._ref_thumb is not None
            and frame_change(signature, self._ref_thumb) < self._threshold
        ):
            return self._ref
        self._ref, self._ref_thumb = index, signature
        return index


def select_ocr_frames(
    times: Sequence[float],
    thumbs: Sequence[NDArray[np.float32]],
    *,
    horizon_s: float = HOOK_HORIZON_S,
    max_sparse: int = MAX_SPARSE_OCR,
    same_threshold: float = OCR_SAME_THRESHOLD,
) -> list[int | None]:
    if len(times) != len(thumbs):
        raise ValueError("times and thumbs must have the same length")
    scheduler = OcrScheduler(
        times, horizon_s=horizon_s, max_sparse=max_sparse, same_threshold=same_threshold
    )
    return [scheduler.decide(i, s) for i, s in enumerate(thumbs)]


def decode_samples(
    proxy: Path, width: int, height: int, duration_s: float, *, timeout_s: float
) -> Iterator[tuple[float, NDArray[np.uint8]]]:
    """Yield ``(t, rgb)`` at the sample times: one FFmpeg pass for the hook, one for the rest."""
    times = sample_times(duration_s)
    dense = [t for t in times if t < DENSE_UNTIL_S]
    sparse = [t for t in times if t >= DENSE_UNTIL_S]
    raw = ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    head = [
        *QUIET,
        "-i",
        str(proxy),
        "-t",
        f"{min(duration_s, DENSE_UNTIL_S)}",
        "-vf",
        f"fps={DENSE_FPS}",
        *raw,
    ]
    yield from zip(dense, iter_raw_frames(head, width, height, timeout_s=timeout_s), strict=False)
    if sparse:
        tail = [
            *QUIET,
            "-ss",
            f"{DENSE_UNTIL_S}",
            "-i",
            str(proxy),
            "-vf",
            f"fps={SPARSE_FPS}",
            *raw,
        ]
        yield from zip(
            sparse, iter_raw_frames(tail, width, height, timeout_s=timeout_s), strict=False
        )


def _ocr_lines(engine: OcrEngine, rgb: NDArray[np.uint8], t: float) -> list[OcrLine]:
    h, w = rgb.shape[:2]
    zone = zone_for(w, h)
    lines: list[OcrLine] = []
    for quad, text, score in engine.read(rgb):
        box = quad_bbox(quad, width=w, height=h)
        x0, y0, x1, y1 = (
            round(box.x0 * w),
            round(box.y0 * h),
            round(box.x1 * w),
            round(box.y1 * h),
        )
        patch = rgb[y0 : max(y1, y0 + 1), x0 : max(x1, x0 + 1)]
        lines.append(
            OcrLine(
                t=t,
                text=text,
                script=script_of(text),
                confidence=score,
                bbox=box,
                text_height_frac=box.height,
                contrast_ratio=min(21.0, max(1.0, patch_contrast(patch))),
                in_safe_zone=None if zone is None else bbox_in_zone(box, zone),
            )
        )
    return lines


def analyse_keyframes(
    proxy: Path,
    width: int,
    height: int,
    duration_s: float,
    *,
    ocr: OcrEngine | None,
    faces: FaceEngine | None,
    timeout_s: float,
) -> tuple[KeyframeResult, list[str]]:
    """Run faces and OCR over the sampled frames. An engine that fails is switched off for the
    whole video (partial results would read as absence) and the failure is returned as a note."""
    notes: list[str] = []
    scheduler = OcrScheduler(sample_times(duration_s))
    ocr_results: dict[int, list[OcrLine]] = {}
    face_samples: list[FaceSample] = []
    lines: list[OcrLine] = []
    sampled = 0
    for i, (t, rgb) in enumerate(
        decode_samples(proxy, width, height, duration_s, timeout_s=timeout_s)
    ):
        sampled += 1
        if faces is not None:
            try:
                face_samples.append(face_sample(t, faces.detect(rgb)))
            except Exception as exc:
                notes.append(f"face detection ({faces.name}) failed: {exc}")
                faces, face_samples = None, []
        if ocr is not None:
            source = scheduler.decide(i, thumb(rgb))
            if source is None:
                continue
            try:
                if source == i:
                    ocr_results[i] = _ocr_lines(ocr, rgb, t)
                lines.extend(line.model_copy(update={"t": t}) for line in ocr_results[source])
            except Exception as exc:
                notes.append(f"OCR ({ocr.name}) failed: {exc}")
                ocr, ocr_results, lines = None, {}, []
    result = KeyframeResult(
        sampled=sampled,
        ocr_frames=len(ocr_results),
        ocr_available=ocr is not None,
        faces_available=faces is not None,
        faces=face_samples,
        ocr=lines,
    )
    return result, notes
