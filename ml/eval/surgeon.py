"""Hook Surgeon eval (spec F2 acceptance), with the trained models installed:

    uv run python ml/eval/surgeon.py        # writes evals/results/surgeon.json and surgeon.md

1. Noise: every synthetic fixture long enough to compare is rendered as its original proxy and as
   two null edits (the first 1 and 2 frames dropped, a change no viewer notices). The largest
   per-member score change across them is the model's jitter; the noise margin is that, rounded up
   to 0.1. A recommended edit must beat it with every member.
2. Acceptance: Hook Surgeon runs on slow_start (an edit must be proven) and strong_start (no edit
   may be recommended), with that margin.

Fixtures are synthetic (make fixtures); no real person's video is used.
"""

from __future__ import annotations

import json
import math
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hooklab_core.config import get_settings
from hooklab_core.perception.pipeline import build_engines, perceive
from hooklab_core.scoring import load_scorer
from hooklab_core.surgeon.edits import Edit, compare_length
from hooklab_core.surgeon.render import render
from hooklab_core.surgeon.run import run_surgeon

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures" / "generated"
OUT = ROOT / "evals" / "results"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    settings = get_settings()
    engines = build_engines(settings)
    scorer = load_scorer(settings)
    members = getattr(scorer, "member_scores", None)
    if members is None:
        print("no trained model installed (make weights): nothing to measure", file=sys.stderr)
        return 1
    noise: list[dict[str, Any]] = []
    timelines = {}
    with tempfile.TemporaryDirectory(prefix="hooklab-surgeon-eval-") as tmp:
        work = Path(tmp)
        for video in sorted(FIXTURES.glob("*.mp4")):
            tl = perceive(video, settings=settings, engines=engines, cache=None)
            timelines[video.stem] = tl
            length = compare_length(tl.video.duration_s)
            if length is None:
                noise.append({"fixture": video.stem, "skipped": "too short to compare"})
                continue
            base = members(
                perceive(
                    render(
                        video, (), tl, work / f"{video.stem}.o.mp4", proxy=True, length_s=length
                    ),
                    settings=settings,
                    engines=engines,
                    cache=None,
                )
            )
            fps = tl.video.fps or 30.0
            for frames in (1, 2):
                null = Edit(kind="trim_dead_start", length_s=frames / fps)
                path = render(
                    video,
                    (null,),
                    tl,
                    work / f"{video.stem}.n{frames}.mp4",
                    proxy=True,
                    length_s=length,
                )
                var = members(perceive(path, settings=settings, engines=engines, cache=None))
                diffs = [v - o for o, v in zip(base, var, strict=True)]
                noise.append(
                    {
                        "fixture": video.stem,
                        "null_edit": f"drop the first {frames} frame(s)",
                        "member_diffs": [round(d, 3) for d in diffs],
                        "max_abs": round(max(abs(d) for d in diffs), 3),
                    }
                )
        measured = max(n["max_abs"] for n in noise if "max_abs" in n)
        margin = math.ceil(measured * 10) / 10
        print(f"noise: largest null-edit change {measured:.3f}, margin {margin}", flush=True)
        acceptance: dict[str, Any] = {}
        for name in ("slow_start", "strong_start"):
            started = time.perf_counter()
            report = run_surgeon(
                FIXTURES / f"{name}.mp4",
                timelines[name],
                engines=engines,
                scorer=scorer,
                workdir=work / f"run-{name}",
                margin=margin,
                settings=settings,
                progress=lambda stage, status: print(f"  {stage}: {status}", flush=True),
            )
            acceptance[name] = {
                "elapsed_s": round(time.perf_counter() - started, 1),
                "report": report.model_dump(mode="json"),
            }
            print(f"{name}: recommended {report.recommended}", flush=True)
    slow = acceptance["slow_start"]["report"]
    strong = acceptance["strong_start"]["report"]
    result = {
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "model_version": slow["model_version"],
        "noise": {"null_edits": noise, "largest_change": measured, "margin": margin},
        "acceptance": {
            "slow_start_has_a_proven_edit": slow["recommended"] is not None,
            "strong_start_has_no_recommendation": strong["recommended"] is None,
        },
        "runs": acceptance,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "surgeon.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    (OUT / "surgeon.md").write_text(render_md(result), encoding="utf-8")
    print(json.dumps(result["acceptance"]))
    return 0


def render_md(result: dict[str, Any]) -> str:
    n = result["noise"]
    lines = [
        "# Hook Surgeon (spec F2)",
        "",
        f"Measured {result['measured_at'][:10]} with `{result['model_version']}` on the synthetic "
        "fixtures. Variants and the original are rendered as 360p proxies cut to the same length.",
        "",
        "## Noise margin",
        "",
        f"Largest per-member score change from a null edit: {n['largest_change']:.3f} rank points; "
        f"margin used: **{n['margin']}**.",
        "",
        "| Fixture | Null edit | Largest member change |",
        "|---|---|---|",
    ]
    for row in n["null_edits"]:
        if "max_abs" in row:
            lines.append(f"| {row['fixture']} | {row['null_edit']} | {row['max_abs']:.3f} |")
        else:
            lines.append(f"| {row['fixture']} | {row['skipped']} | |")
    a = result["acceptance"]
    lines += [
        "",
        "## Acceptance",
        "",
        f"* slow_start has a proven edit: **{a['slow_start_has_a_proven_edit']}**",
        f"* strong_start gets no recommendation: **{a['strong_start_has_no_recommendation']}**",
    ]
    for name, run in result["runs"].items():
        rep = run["report"]
        original = rep["original"]["score"] if rep["original"] else "n/a"
        lines += [
            "",
            f"### {name} ({run['elapsed_s']:.0f} s, original scores {original})",
            "",
            "| Edits | Score | Gain (mean) | Lower bound | OOD | Proven |",
            "|---|---|---|---|---|---|",
        ]
        for v in rep["variants"]:
            g = v["gain"]
            score = v["score"] if v["score"] is not None else "n/a"
            lines.append(
                f"| {' + '.join(v['labels'])} | {score} | "
                f"{g['mean'] if g else 'n/a'} | {g['low'] if g else v['error']} | "
                f"{v['out_of_distribution']} | {'yes' if v['proven'] else 'no'} |"
            )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
