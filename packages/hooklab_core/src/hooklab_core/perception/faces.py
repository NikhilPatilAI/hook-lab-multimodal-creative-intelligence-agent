"""Face presence: how many faces are on screen and how large the biggest one is.

Presence only (AGENTS.md rule 6): boxes and a count, never landmarks, embeddings, identity,
age, gender or any other attribute. YuNet (MIT, pinned ONNX) runs through ``cv2.FaceDetectorYN``.
OpenCV 5 dropped the Haar ``CascadeClassifier`` from the main package, so there is no second engine:
when YuNet cannot load, face presence is reported as unavailable, never as "no face".
"""

from __future__ import annotations

import threading
from collections.abc import Sequence
from pathlib import Path
from typing import Final, Protocol, cast

import cv2
import numpy as np
from numpy.typing import NDArray

from hooklab_core.model_store import YUNET, fetch_hf_file
from hooklab_core.perception.geometry import BBox
from hooklab_core.perception.schema import FaceSample

DETECT_LONG_SIDE: Final = 640
YUNET_SCORE: Final = 0.7


def face_sample(t: float, boxes: Sequence[BBox]) -> FaceSample:
    return FaceSample(
        t=t,
        count=len(boxes),
        largest_area_frac=max((b.area for b in boxes), default=0.0),
        boxes=list(boxes),
    )


class FaceEngine(Protocol):
    name: str

    @property
    def version(self) -> str: ...

    def detect(self, rgb: NDArray[np.uint8]) -> list[BBox]: ...


def _downscale(rgb: NDArray[np.uint8]) -> NDArray[np.uint8]:
    h, w = rgb.shape[:2]
    scale = min(1.0, DETECT_LONG_SIDE / max(h, w))
    if scale >= 1.0:
        return rgb
    out = cv2.resize(rgb, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA)
    return np.asarray(out, dtype=np.uint8)


class YuNetFaces:
    name = "yunet"

    def __init__(self, cache_dir: Path, *, allow_download: bool = True) -> None:
        self.cache_dir = cache_dir
        self.allow_download = allow_download
        self._detector: cv2.FaceDetectorYN | None = None
        self._lock = threading.Lock()

    @property
    def version(self) -> str:
        return f"yunet-2023mar-{YUNET.revision[:7]}-s{YUNET_SCORE}"

    def detect(self, rgb: NDArray[np.uint8]) -> list[BBox]:
        small = _downscale(rgb)
        h, w = small.shape[:2]
        with self._lock:
            if self._detector is None:
                path = fetch_hf_file(YUNET, self.cache_dir, allow_download=self.allow_download)
                self._detector = cv2.FaceDetectorYN.create(
                    str(path), "", (w, h), YUNET_SCORE, 0.3, 50
                )
            self._detector.setInputSize((w, h))
            _, found = self._detector.detect(cv2.cvtColor(small, cv2.COLOR_RGB2BGR))
        # OpenCV returns None when it finds no face, although its type stubs say otherwise.
        faces = cast("NDArray[np.float32] | None", found)
        if faces is None:
            return []
        return [
            BBox.from_pixels(float(x), float(y), float(x + fw), float(y + fh), width=w, height=h)
            for x, y, fw, fh in np.asarray(faces)[:, :4]
        ]
