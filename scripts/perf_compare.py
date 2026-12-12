"""Compare perception timings of two code versions measured on the same machine (perf pass, M14).

    uv run python scripts/perf_compare.py OUT.md base1.json base2.json -- head1.json head2.json

Each JSON is one run of ``scripts/perception_timings.py``. Runs of one version are combined by the
median per fixture and stage, so one noisy run moves nothing much. Writes a Markdown table of
keyframes, ASR and total seconds per fixture, before and after.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path
from typing import Any

STAGES = ("keyframes", "asr")


def load(paths: list[str]) -> list[dict[str, Any]]:
    return [json.loads(Path(p).read_text(encoding="utf-8")) for p in paths]


def medians(runs: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    """``fixture -> {stage or 'total': median seconds}`` across the runs."""
    by: dict[str, dict[str, list[float]]] = {}
    for run in runs:
        for row in run["runs"]:
            slot = by.setdefault(row["fixture"], {})
            slot.setdefault("total", []).append(float(row["total_s"]))
            for stage in STAGES:
                if row["status"].get(stage) == "ok":
                    slot.setdefault(stage, []).append(float(row["seconds"][stage]))
    return {f: {k: statistics.median(v) for k, v in s.items()} for f, s in by.items()}


def table(base: list[dict[str, Any]], head: list[dict[str, Any]]) -> str:
    b, h = medians(base), medians(head)
    lines = [
        "| Fixture | keyframes before | keyframes after | ASR before | ASR after "
        "| Total before | Total after |",
        "|---|---|---|---|---|---|---|",
    ]

    def cell(d: dict[str, float], key: str) -> str:
        return f"{d[key]:.2f}" if key in d else "skipped"

    for fixture in b:
        if fixture not in h:
            continue
        lines.append(
            f"| {fixture} | {cell(b[fixture], 'keyframes')} | {cell(h[fixture], 'keyframes')} "
            f"| {cell(b[fixture], 'asr')} | {cell(h[fixture], 'asr')} "
            f"| {cell(b[fixture], 'total')} | {cell(h[fixture], 'total')} |"
        )
    tb = statistics.median(v["total"] for v in b.values())
    th = statistics.median(v["total"] for v in h.values() if "total" in v)
    lines += ["", f"Median total per fixture: {tb:.2f} s before, {th:.2f} s after."]
    return "\n".join(lines) + "\n"


def main() -> int:
    out, *rest = sys.argv[1:]
    split = rest.index("--")
    base, head = load(rest[:split]), load(rest[split + 1 :])
    machine = base[0]["machine"]
    text = (
        f"Measured on {machine}, ASR model `{base[0]['asr_model']}`, "
        f"{len(base)} runs before and {len(head)} after, median per fixture.\n\n"
        + table(base, head)
    )
    Path(out).write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
