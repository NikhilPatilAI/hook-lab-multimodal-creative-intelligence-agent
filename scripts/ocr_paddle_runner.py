"""PaddleOCR side of scripts/ocr_benchmark.py. Runs inside an isolated uv environment only.

Usage: python ocr_paddle_runner.py cases.json out.json
Reads each frame with an English and a Devanagari PP-OCRv5 mobile pipeline and applies Hook Lab's
own rules per text line: the Devanagari reading wins when it reads Devanagari at least as
confidently, and readings below 0.5 confidence or without a letter or digit are dropped. The
only differences from Hook Lab's engine are the detector (PP-OCRv5 mobile here, PP-OCRv6 small
there) and the runtime (PaddlePaddle here, ONNX Runtime there). The public pipeline API runs the
detector once per pipeline, so latency includes two detections per frame.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

MIN_SCORE = 0.5
Line = tuple[list[tuple[float, float]], str, float]


def _has_devanagari(text: str) -> bool:
    return any(chr(0x0900) <= ch <= chr(0x097F) for ch in text)


def _keep(text: str, score: float) -> bool:
    return score >= MIN_SCORE and any(ch.isalnum() for ch in text)


def _join(lines: list[Line]) -> str:
    """Reading order exactly as the benchmark joins RapidOCR's lines: rows by vertical centre
    (same row when the centres are within half a line height), then left to right."""
    boxes = []
    for poly, text, _ in lines:
        ys = [p[1] for p in poly]
        boxes.append((sum(ys) / len(ys), max(ys) - min(ys), min(p[0] for p in poly), text))
    boxes.sort()
    rows: list[list[tuple[float, float, float, str]]] = []
    for b in boxes:
        if rows and abs(b[0] - rows[-1][0][0]) < 0.5 * max(b[1], rows[-1][0][1]):
            rows[-1].append(b)
        else:
            rows.append([b])
    return " ".join(" ".join(t for *_, t in sorted(row, key=lambda r: r[2])) for row in rows)


def _lines(ocr: Any, image: str) -> list[Line]:
    result = ocr.predict(image)[0]
    return [
        ([(float(x), float(y)) for x, y in poly], str(text), float(score))
        for poly, text, score in zip(
            result["rec_polys"], result["rec_texts"], result["rec_scores"], strict=True
        )
    ]


def _adds_devanagari_words(latin: str, devanagari: str) -> bool:
    extra = devanagari.split()
    for word in latin.split():
        if word not in extra:
            return False
        extra.remove(word)
    return bool(latin.split()) and any(_has_devanagari(word) for word in extra)


def _choose(latin: Line, deva: Line) -> Line:
    """Hook Lab's choose_reading, line for line."""
    if _has_devanagari(deva[1]) and (
        deva[2] >= latin[2] or (deva[2] >= MIN_SCORE and _adds_devanagari_words(latin[1], deva[1]))
    ):
        return deva
    return latin if latin[1].strip() else deva


def _read(english: Any, hindi: Any, image: str) -> str:
    latin, deva = _lines(english, image), _lines(hindi, image)
    if len(latin) == len(deva):
        # Same detector model, same frame: the boxes come back in the same order.
        chosen = [_choose(a, b) for a, b in zip(latin, deva, strict=True)]
    else:
        chosen = deva if any(_has_devanagari(t) for _, t, _ in deva) else latin
    return _join([line for line in chosen if _keep(line[1], line[2])])


def main() -> None:
    # python -I ignores PYTHONIOENCODING, and PaddleOCR can misread text as CJK characters.
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    from paddleocr import PaddleOCR

    cases = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    opts = {
        "use_doc_orientation_classify": False,
        "use_doc_unwarping": False,
        "use_textline_orientation": False,
        # PaddlePaddle 3.3.1's oneDNN CPU path fails in the text detector on Windows
        # ("ConvertPirAttribute2RuntimeAttribute not support"); plain CPU kernels work.
        "enable_mkldnn": False,
        # The default server detector took 80 to 140 s per frame on this CPU; the mobile one is
        # the same size class as Hook Lab's RapidOCR detector, so the comparison is like for like.
        "text_detection_model_name": "PP-OCRv5_mobile_det",
    }
    # Name the recognizers: once the detector is named, lang="hi" silently falls back to the
    # multilingual PP-OCRv6 medium recognizer, which cannot read Devanagari. These are the same
    # PP-OCRv5 mobile recognizers Hook Lab runs through RapidOCR.
    english = PaddleOCR(text_recognition_model_name="en_PP-OCRv5_mobile_rec", **opts)
    hindi = PaddleOCR(text_recognition_model_name="devanagari_PP-OCRv5_mobile_rec", **opts)
    _read(english, hindi, cases[0]["image"])  # warm up
    rows = []
    for case in cases:
        start = time.perf_counter()
        text = _read(english, hindi, case["image"])
        elapsed = time.perf_counter() - start
        rows.append({"id": case["id"], "pred": text, "seconds": elapsed})
        print(f"  paddleocr      {case['id']:<14} {text}", flush=True)
    Path(sys.argv[2]).write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
