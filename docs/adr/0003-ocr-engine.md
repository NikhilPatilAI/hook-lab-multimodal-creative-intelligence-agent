# ADR 0003: OCR engine

* Status: accepted
* Date: 2026-12-09

## Context

The spec asks for on-screen text recognition with "PaddleOCR or a lighter ONNX OCR; measure and choose". Hook Lab reads text on keyframes (4 fps in the first 5 s), so speed on a CPU matters as much as accuracy. It must read Latin hooks, Devanagari, Roman Hinglish and mixed lines such as "Reels के 5 tips", because Hindi and English share one caption in Indian Reels.

## Measurement

`scripts/ocr_benchmark.py` renders 60 synthetic 720x1280 frames with known text: 15 each of Latin, Devanagari, Roman Hinglish and mixed lines, over dark, gradient, busy (fractal) and light backgrounds, at four sizes, with and without a text box. Results: [evals/results/ocr_benchmark.md](../../evals/results/ocr_benchmark.md) (CPU only, Nikhil's Windows laptop, 2026-12-09).

| Engine | CER all | Devanagari | Mixed | Exact | Median s per frame |
| --- | --- | --- | --- | --- | --- |
| RapidOCR, English and Devanagari recognizers (chosen) | 0.011 | 0.028 | 0.018 | 0.95 | 0.82 |
| RapidOCR, English recognizer only | 0.317 | 0.969 | 0.297 | 0.52 | 0.84 |
| PaddleOCR, same recognizers | 0.015 | 0.025 | 0.013 | 0.90 | 4.80 |

The comparison is like for like: PaddleOCR runs the same PP-OCRv5 mobile recognizers with Hook Lab's own per line rules (`scripts/ocr_paddle_runner.py`); the detector (PP-OCRv5 mobile against PP-OCRv6 small) and the runtime (PaddlePaddle against ONNX Runtime) are the differences.

Getting a fair benchmark took four fixes, each found by reading the failures, and each is recorded in the scripts:

* FFmpeg drawtext in our build does no Indic shaping: it drew "दिन" with the vowel sign after the next letter, so the image no longer showed the ground truth. The benchmark draws text with Pillow and raqm (HarfBuzz) instead, and fixture captions that need shaping are now refused (`drawtext_can_render`).
* Lines wider than the frame were cut off; the renderer now shrinks them to fit 90% of the width and records the size drawn.
* PaddlePaddle 3.3.1's oneDNN path crashes on this CPU, and PaddleOCR's default server detector took 80 to 140 s per frame without it; the benchmark uses the mobile detector with oneDNN off.
* Naming the detector made PaddleOCR's `lang="hi"` silently switch to a recognizer that cannot read Devanagari; both recognizers are now named explicitly.

## Decision

* **RapidOCR 3.10.1 on ONNX Runtime**: PP-OCRv6 small detector, then two PP-OCRv5 mobile recognizers (English and Devanagari) on every detected line. Pinned files and SHA-256s are in `docs/VERSIONS.md`.
* **Per line choice:** the Devanagari reading wins when it reads Devanagari at least as confidently, or when it keeps every word of the English reading and adds Devanagari words (the English recognizer silently skips Hindi words on a mixed line, so its confidence covers less of the line). Readings below 0.5 confidence or without a letter or digit are dropped.
* **PaddleOCR is not a dependency.** It runs only inside the benchmark's isolated environment.

## Why

* Accuracy is a near tie on 60 frames (character error 0.011 against 0.015), too few to call a winner. Speed is not: about 6 times faster per frame on this CPU.
* ONNX Runtime is already a dependency; PaddlePaddle would add a large framework and, on this machine, a crash on its default CPU path.
* The second recognizer is not optional: English only reads Devanagari at a character error of 0.969.

## Consequences

* Two recognizer passes per line cost little (0.82 s against 0.84 s median per frame), because detection dominates.
* Remaining errors are on nukta and conjunct forms on busy backgrounds ("राज़" read as "राज", "सिर्फ़" misspelt). Text height, contrast and safe zone evidence still work on such lines; the exact spelling only reaches the explanation layer.
* Synthetic text is cleaner than real captions (no motion blur, compression or stylised fonts). Accuracy on real uploads is `TBD (run make eval)` until the golden set (M8) has labelled frames.
