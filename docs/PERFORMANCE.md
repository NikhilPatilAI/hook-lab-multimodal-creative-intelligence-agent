# Performance

Where perception spends its time, what changed, and how each change was measured. Every number here
comes from a run named on its row; none is estimated.

## How to measure

* `uv run python scripts/perception_timings.py` times every stage on the synthetic fixtures and
  writes `evals/results/perception_timings.{json,md}`.
* The **perf** workflow (`.github/workflows/perf.yml`, run by hand with a base commit) times the
  base and the head twice each, alternating, on the same GitHub runner, swapping only
  `hooklab_core/perception`, then `scripts/perf_compare.py` writes the median per fixture. Use it
  for any before and after claim: a laptop running other work gives noisy numbers (one local run
  here was off by a factor of two while npm installed in the background).

## Pass 1: the OCR detector size (2026-12-12)

**Finding.** Profiling `strong_start` (23 changed frames) on the Windows dev laptop: the text
detector took 23.7 s, recognition 6.5 s, faces 0.8 s. RapidOCR's default resizes the frame so its
*short* side is at least 736 px, so a 720 x 1280 proxy was detected at 736 x 1308.

**Trade measured.** 60 frames from the OCR benchmark, same laptop, mean character error rate (CER)
of the recognized text against the truth, and median detector seconds per frame:

| Detector input | Mean CER | Median s per frame |
|---|---|---|
| default (short side 736) | 1.15% | 0.909 |
| long side 1280 | 1.05% | 1.077 |
| long side 960 | 1.60% | 0.638 |
| **long side 800 (chosen)** | **1.05%** | **0.374** |
| long side 640 | 0.84% | 0.255 |

800 keeps accuracy at or better than the default at 41% of the time. 640 scored lower CER on this
set but sits closer to the size where small captions start to vanish, so it was not taken without a
larger benchmark. Old and new text compared on every third frame: `hindi_text` identical on 8 of 8;
`strong_start` differs on 3 of 8, where the new setting also reads small counter digits and once
reads "STOPSCROLLING" without its space.

**Result** (`evals/results/perf_ocr_detector/`). CI perf run 49006255373, base `8b6d97c` against head `2d2ab81`, Linux x86_64, 2 logical
CPUs, CPU only, ASR model `small`, 2 runs each, median per fixture, seconds:

| Fixture | Keyframes before | Keyframes after | ASR before | ASR after | Total before | Total after |
|---|---|---|---|---|---|---|
| slow_start | 18.03 | 10.71 | 18.62 | 14.08 | 21.11 | 16.57 |
| strong_start | 25.70 | 18.51 | 20.14 | 19.23 | 28.09 | 21.57 |
| static_slide | 1.62 | 1.40 | skipped | skipped | 2.65 | 2.41 |
| hindi_text | 21.30 | 14.20 | 17.36 | 15.81 | 23.82 | 18.40 |
| short_landscape | 19.94 | 11.64 | 19.68 | 14.24 | 21.39 | 15.59 |

Median total per fixture: **21.39 s before, 16.57 s after**. Stages run in parallel on two CPUs,
so ASR also got faster once OCR stopped holding a core; its code did not change.

## What is next

ASR is now the longest stage on every fixture with speech (14 to 19 s on 2 CPUs). Options worth
measuring before taking any: a smaller beam, `distil` or `turbo` Whisper variants against the ASR
word error rate eval, and checking how much of the transcript past the hook window the report really uses.
Each needs its accuracy eval rerun, not just a timer.
