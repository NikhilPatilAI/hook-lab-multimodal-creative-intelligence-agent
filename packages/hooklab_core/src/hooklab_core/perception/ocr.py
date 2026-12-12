"""On-screen text: RapidOCR (ONNX Runtime, CPU) with one detector and two recognizers.

The PP-OCRv6 multilingual detector finds text lines; each line is then read by the PP-OCRv5 English
recognizer and the PP-OCRv5 Devanagari recognizer, and the better reading wins (PP-OCRv6 has no
Devanagari). RapidOCR verifies every model against the SHA-256 pinned in its own package data,
so the lock file pins the weights too. OCR text is untrusted data, never instructions.
"""

from __future__ import annotations

import threading
from importlib.metadata import version as package_version
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, Literal, Protocol

import cv2
import numpy as np
from numpy.typing import NDArray

from hooklab_core.model_store import ModelUnavailable
from hooklab_core.perception.geometry import BBox
from hooklab_core.perception.romanize import has_devanagari

if TYPE_CHECKING:
    from rapidocr import RapidOCR

Script = Literal["latin", "devanagari", "mixed", "other"]
Quad = NDArray[np.float32]
Reading = tuple[str, float]

DET_MODEL: Final = ("PP-OCRv6", "small", "en")  # routes to the multilingual PP-OCRv6 detector
MIN_SCORE: Final = 0.5
REC_MODELS: Final = {
    "latin": ("PP-OCRv5", "mobile", "en"),
    "devanagari": ("PP-OCRv5", "mobile", "devanagari"),
}


_DEVA_FIRST: Final = chr(0x0900)
_DEVA_SIGNS_LAST: Final = chr(0x0903)
_DEVA_LAST: Final = chr(0x097F)
_LATIN_EXT_FIRST: Final = chr(0x00C0)
_LATIN_EXT_LAST: Final = chr(0x024F)


def script_of(text: str) -> Script:
    # Devanagari block U+0900..U+097F; its signs U+0900..U+0903 are not alphabetic to Python.
    devanagari = any(
        (_DEVA_FIRST <= ch <= _DEVA_LAST and ch.isalpha()) or _DEVA_FIRST <= ch <= _DEVA_SIGNS_LAST
        for ch in text
    )
    latin = any(
        (ch.isascii() and ch.isalpha()) or _LATIN_EXT_FIRST <= ch <= _LATIN_EXT_LAST for ch in text
    )
    if devanagari and latin:
        return "mixed"
    if devanagari:
        return "devanagari"
    return "latin" if latin else "other"


def adds_devanagari_words(latin: str, devanagari: str) -> bool:
    """The Devanagari reading keeps every word of the Latin reading and adds Devanagari words.

    On a mixed line ("Exam से पहले") the English recognizer silently skips the Hindi words, so its
    confidence covers less of the line than the Devanagari recognizer's, which reads both scripts.
    """
    extra = devanagari.split()
    for word in latin.split():
        if word not in extra:
            return False
        extra.remove(word)
    return bool(latin.split()) and any(has_devanagari(word) for word in extra)


def choose_reading(latin: Reading, devanagari: Reading) -> Reading:
    """Prefer the Devanagari reading when it reads Devanagari at least as confidently, or when it
    is a confident superset of the Latin reading (a mixed Hinglish line)."""
    if has_devanagari(devanagari[0]) and (
        devanagari[1] >= latin[1]
        or (devanagari[1] >= MIN_SCORE and adds_devanagari_words(latin[0], devanagari[0]))
    ):
        return devanagari
    if latin[0].strip():
        return latin
    if devanagari[0].strip():
        return devanagari
    return ("", 0.0)


def keep_ocr_text(text: str, score: float) -> bool:
    """Drop readings no viewer would call text: punctuation only, or under RapidOCR's 0.5 cut."""
    return score >= MIN_SCORE and any(ch.isalnum() for ch in text)


def quad_bbox(quad: Quad, *, width: int, height: int) -> BBox:
    xs, ys = quad[:, 0], quad[:, 1]
    return BBox.from_pixels(
        float(xs.min()),
        float(ys.min()),
        float(xs.max()),
        float(ys.max()),
        width=width,
        height=height,
    )


class OcrEngine(Protocol):
    name: str

    @property
    def version(self) -> str: ...

    def read(self, rgb: NDArray[np.uint8]) -> list[tuple[Quad, str, float]]: ...


DET_LIMIT: Final = 800
"""The detector sees the frame with its long side at most this many pixels. RapidOCR's default
(short side up to 736, so 736 x 1308 for a 720 x 1280 proxy) spent about 1 s a frame on detection;
see ``docs/PERFORMANCE.md`` for the measured trade."""


def _params(
    root: Path,
    det: tuple[str, str, str],
    rec: tuple[str, str, str],
    threads: int,
    det_limit: int = DET_LIMIT,
) -> dict[str, Any]:
    """RapidOCR settings; it insists on its own enum types for the model fields."""
    from rapidocr import LangDet, LangRec, ModelType, OCRVersion

    return {
        "Global.model_root_dir": str(root),
        "Global.log_level": "error",
        "Global.use_cls": False,
        "Det.ocr_version": OCRVersion(det[0]),
        "Det.model_type": ModelType(det[1]),
        "Det.lang_type": LangDet(det[2]),
        "Det.limit_side_len": det_limit,
        "Det.limit_type": "max",
        "Rec.ocr_version": OCRVersion(rec[0]),
        "Rec.model_type": ModelType(rec[1]),
        "Rec.lang_type": LangRec(rec[2]),
        "EngineConfig.onnxruntime.intra_op_num_threads": threads or -1,
    }


class RapidOcrEngine:
    name = "rapidocr"

    def __init__(
        self,
        cache_dir: Path,
        *,
        allow_download: bool = True,
        threads: int = 0,
        det_limit: int = DET_LIMIT,
    ) -> None:
        rapidocr_version = package_version("rapidocr")
        self.root = cache_dir / "models" / f"rapidocr-{rapidocr_version}"
        self.allow_download = allow_download
        self.threads = threads
        self.det_limit = det_limit
        self._version = f"rapidocr-{rapidocr_version}-det6s{det_limit}-rec5m-en-deva-3"
        self._engines: dict[str, RapidOCR] = {}
        self._lock = threading.Lock()

    @property
    def version(self) -> str:
        return self._version

    def _load(self) -> dict[str, RapidOCR]:
        if not self._engines:
            if not self.allow_download and not any(self.root.rglob("*.onnx")):
                raise ModelUnavailable(
                    f"RapidOCR models are not cached in {self.root} and downloads are off"
                )
            from rapidocr import RapidOCR

            self.root.mkdir(parents=True, exist_ok=True)
            for key, rec in REC_MODELS.items():
                self._engines[key] = RapidOCR(
                    params=_params(self.root, DET_MODEL, rec, self.threads, self.det_limit)
                )
        return self._engines

    def read(self, rgb: NDArray[np.uint8]) -> list[tuple[Quad, str, float]]:
        from rapidocr.utils.process_img import get_rotate_crop_image

        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        with self._lock:
            engines = self._load()
            det = engines["latin"](bgr, use_det=True, use_cls=False, use_rec=False)
            boxes = getattr(det, "boxes", None)
            if boxes is None or len(boxes) == 0:
                return []
            lines: list[tuple[Quad, str, float]] = []
            for quad in np.asarray(boxes, dtype=np.float32):
                crop = get_rotate_crop_image(bgr, quad.copy())
                if crop.size == 0:
                    continue
                readings = {}
                for key, engine in engines.items():
                    rec = engine(crop, use_det=False, use_cls=False, use_rec=True)
                    txts, scores = getattr(rec, "txts", None), getattr(rec, "scores", None)
                    text = str(txts[0]).strip() if txts else ""
                    readings[key] = (text, float(scores[0]) if text and scores else 0.0)
                text, score = choose_reading(readings["latin"], readings["devanagari"])
                if keep_ocr_text(text, score):
                    lines.append((quad, text, min(1.0, max(0.0, score))))
            return lines
