# Perception timings

Measured 2026-12-09 on Windows AMD64, 8 logical CPUs, CPU only. ASR model `small`.
Every synthetic fixture, stage cache off, engines loaded and warmed up first.
Stages after normalize run in parallel, so the total is less than their sum.

| Fixture | Video s | validate | normalize | visual | audio | keyframes | asr | Total s |
|---|---|---|---|---|---|---|---|---|
| slow_start | 9.0 | 0.14 | 1.84 | 1.60 | 0.02 | 25.19 | 16.08 | 27.18 |
| strong_start | 8.0 | 0.12 | 1.83 | 1.31 | 0.01 | 32.67 | 12.58 | 34.64 |
| static_slide | 6.0 | 0.11 | 0.89 | 1.07 | 0.00 | 3.52 | skipped | 4.53 |
| hindi_text | 7.0 | 0.10 | 2.29 | 1.63 | 0.02 | 32.07 | 15.43 | 34.47 |
| short_landscape | 4.0 | 0.10 | 0.73 | 0.92 | 0.00 | 21.50 | 11.39 | 22.34 |

Median total: 27.18 s; median seconds of processing per second of video: 4.33.
One time engine load and warm up: 34.25 s.

Versions: faster-whisper 1.2.1, rapidocr 3.10.1, onnxruntime 1.32.0, opencv-python-headless 5.1.0.95
