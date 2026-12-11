"""Memory one analysis needs: resident and peak memory after each stage of the worker's pipeline.

Run where the worker runs (Linux, it reads /proc), for example in the make demo stack:

    docker compose --profile core run --rm --no-deps -v ./scripts:/app/scripts:ro \
        -v ./evals/results:/app/out -v hooklab_seed:/seed:ro worker \
        python scripts/worker_memory.py /seed/fixtures/strong_start.mp4 --out out/worker_memory.json

(the mounted results folder must be writable by the image's user, uid 10001).

The stages run in the worker's order with the worker's engines, then the similar-examples text
model (E5) loads as it does when a report is built. Models stay loaded for the next video, as in
the worker, so the last peak is what one worker process needs.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def memory_mb() -> tuple[int, int]:
    """(resident, peak resident) of this process in MB, from /proc/self/status."""
    fields = dict(
        line.split(":", 1)
        for line in Path("/proc/self/status").read_text().splitlines()
        if ":" in line
    )
    return int(fields["VmRSS"].split()[0]) // 1024, int(fields["VmHWM"].split()[0]) // 1024


def machine_mb() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemTotal:"):
            return int(line.split()[1]) // 1024
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("video", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not Path("/proc/self/status").exists():
        print("needs Linux (/proc); run it in the worker container", file=sys.stderr)
        return 2

    from hooklab_core.config import get_settings
    from hooklab_core.perception import pipeline
    from hooklab_core.retrieval.embed import load_embedder

    rows: list[dict[str, Any]] = []

    def mark(step: str) -> None:
        rss, peak = memory_mb()
        rows.append({"after": step, "rss_mb": rss, "peak_mb": peak})
        print(f"{step:<28} rss {rss:>5} MB  peak {peak:>5} MB", flush=True)

    def progress(stage: str, status: str, *_: Any, **__: Any) -> None:
        mark(f"stage {stage} ({status})")

    settings = get_settings()
    mark("start")
    engines = pipeline.build_engines(settings)
    mark("engines built (lazy)")
    timeline = pipeline.perceive(
        args.video, settings=settings, engines=engines, cache=None, progress=progress
    )
    embedder = load_embedder(settings)
    if embedder is not None:
        embedder.embed_passages(["speech: hello\non screen: a hook"])
    mark("similar-examples text model")

    result = {
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "machine": f"{platform.system()} {platform.machine()}, {machine_mb()} MB visible, "
        f"{os.cpu_count()} logical CPUs, CPU only",
        "video": args.video.name,
        "tier1_installed": (settings.tier1_model_dir / "LATEST").exists(),
        "embeddings_computed": timeline.embeddings is not None,
        "asr_model": f"{settings.asr_model} {settings.asr_compute_type}",
        "steps": rows,
        "peak_mb": max(r["peak_mb"] for r in rows),
        "note": "One worker process; models stay loaded between videos. The API and MCP server "
        "load the similar-examples text model too when the agent searches the library.",
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(f"peak {result['peak_mb']} MB -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
