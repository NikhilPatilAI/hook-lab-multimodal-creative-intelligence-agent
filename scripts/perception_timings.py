"""Perception timings: how long each stage of ``hooklab perceive`` takes on a CPU.

Builds the synthetic fixtures (FFmpeg plus offline Piper TTS, no real people), loads the real
engines once (Whisper, RapidOCR, YuNet), warms them up on the first fixture, then runs every
fixture with the stage cache off and records the wall time of each stage.

Run: uv run python scripts/perception_timings.py
Writes evals/results/perception_timings.json and evals/results/perception_timings.md.
"""

from __future__ import annotations

import json
import os
import platform
import statistics
import sys
import time
from datetime import UTC, datetime
from importlib.metadata import version as package_version
from pathlib import Path
from typing import Any

from hooklab_core.config import Settings
from hooklab_core.perception.pipeline import build_engines, perceive
from hooklab_core.synth.fixtures import build_fixtures
from hooklab_core.synth.tts import PiperTts, piper_available

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "generated"
RESULTS = ROOT / "evals" / "results"
STAGES = ("validate", "normalize", "visual", "audio", "keyframes", "asr")


def to_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Perception timings",
        "",
        f"Measured {report['date']} on {report['machine']}. ASR model `{report['asr_model']}`.",
        "Every synthetic fixture, stage cache off, engines loaded and warmed up first.",
        "Stages after normalize run in parallel, so the total is less than their sum.",
        "",
        "| Fixture | Video s | " + " | ".join(STAGES) + " | Total s |",
        "|---|---" + "|---" * len(STAGES) + "|---|",
    ]
    for row in report["runs"]:
        cells = " | ".join(
            "skipped" if row["status"][s] == "skipped" else f"{row['seconds'][s]:.2f}"
            for s in STAGES
        )
        lines.append(
            f"| {row['fixture']} | {row['duration_s']:.1f} | {cells} | {row['total_s']:.2f} |"
        )
    lines += [
        "",
        f"Median total: {report['median_total_s']:.2f} s; "
        f"median seconds of processing per second of video: {report['median_s_per_video_s']:.2f}.",
        f"One time engine load and warm up: {report['warmup_s']:.2f} s.",
        "",
        "Versions: " + ", ".join(f"{k} {v}" for k, v in report["versions"].items()),
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    if not piper_available():
        raise SystemExit("piper-tts is not installed (uv sync --all-packages --all-extras)")
    settings = Settings()
    manifest = build_fixtures(FIXTURES, tts=PiperTts(settings.cache_dir))
    engines = build_engines(settings)
    if engines.asr is None or engines.ocr is None or engines.faces is None:
        raise SystemExit("the perception extra is not installed")

    start = time.perf_counter()
    perceive(manifest.fixtures[0].path, settings=settings, engines=engines, cache=None)
    warmup = time.perf_counter() - start

    runs = []
    for fx in manifest.fixtures:
        start = time.perf_counter()
        tl = perceive(fx.path, settings=settings, engines=engines, cache=None)
        total = time.perf_counter() - start
        stages = {s.name: s for s in tl.stages}
        runs.append(
            {
                "fixture": fx.name,
                "duration_s": tl.video.duration_s,
                "seconds": {name: round(stages[name].seconds, 3) for name in STAGES},
                "status": {name: stages[name].status for name in STAGES},
                "total_s": round(total, 3),
            }
        )
        print(f"{fx.name:<16} {total:6.2f} s", flush=True)

    report = {
        "date": datetime.now(UTC).strftime("%Y-%m-%d"),
        "machine": (
            f"{platform.system()} {platform.machine()}, {os.cpu_count()} logical CPUs, CPU only"
        ),
        "asr_model": settings.asr_model,
        "warmup_s": round(warmup, 3),
        "runs": runs,
        "median_total_s": round(statistics.median(r["total_s"] for r in runs), 3),
        "median_s_per_video_s": round(
            statistics.median(r["total_s"] / r["duration_s"] for r in runs), 3
        ),
        "versions": {
            "faster-whisper": package_version("faster-whisper"),
            "rapidocr": package_version("rapidocr"),
            "onnxruntime": package_version("onnxruntime"),
            "opencv-python-headless": package_version("opencv-python-headless"),
        },
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "perception_timings.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    (RESULTS / "perception_timings.md").write_text(to_markdown(report), encoding="utf-8")
    print(f"wrote {RESULTS / 'perception_timings.md'}")


if __name__ == "__main__":
    main()
