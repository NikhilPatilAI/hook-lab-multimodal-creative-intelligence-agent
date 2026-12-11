"""Zero-shot API baseline (spec D6): ask a strong API model to rate the first 5 seconds.

For each test video: 8 frames from the first 5 s (512 px wide, low detail), plus the transcript,
on-screen text and title of that window in datamarked data blocks, and a fixed rubric asking for
an integer 0 to 100 (hooklab_core.modeling.zeroshot). A malformed answer is retried once; a
second failure leaves the video unscored and counted. A hard rupee cap stops the run before any
call that could cross it.

The number is an evaluation baseline only. It is never shown to a creator as a score.

Run (the key stays in the environment, never in a file):
  HOOKLAB_AZURE_API_KEY=... uv run python ml/eval/zeroshot.py --limit 10 --budget-inr 100
Writes: evals/results/zeroshot_pilot.json with --limit, evals/results/zeroshot.json without.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hooklab_core.agent.llm import cost_inr
from hooklab_core.config import get_settings
from hooklab_core.dataset.snapugc import read_labels
from hooklab_core.media.ffmpeg import input_args, run_tool
from hooklab_core.modeling.metrics import summarize
from hooklab_core.modeling.zeroshot import (
    BudgetGuard,
    ZeroShotAnswerError,
    build_messages,
    frame_times,
    parse_answer,
)
from hooklab_core.perception.schema import Timeline

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "snapugc"
SPLITS = ROOT / "ml" / "splits" / "snapugc_v1"
RESULTS = ROOT / "evals" / "results"
FRAMES = 8
FRAME_WIDTH = 512
MAX_OUTPUT_TOKENS = 2000
# Before the first call the guard prices it at this much; afterwards at the dearest call so far.
FIRST_CALL_ESTIMATE_INR = 5.0
MIN_N_FOR_METRICS = 30


def grab_frames(clip: Path, timeline: Timeline) -> list[bytes]:
    frames = []
    for t in frame_times(
        FRAMES, horizon_s=timeline.hook_horizon_s, duration_s=timeline.video.duration_s
    ):
        jpeg = run_tool(
            "ffmpeg",
            [
                "-v", "error", "-ss", f"{t:.3f}", *input_args(clip),
                "-frames:v", "1", "-vf", f"scale={FRAME_WIDTH}:-2",
                "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "5", "pipe:1",
            ],
            timeout_s=30,
        )  # fmt: skip
        if jpeg:
            frames.append(jpeg)
    return frames


def hook_text(timeline: Timeline) -> tuple[str, str]:
    horizon = timeline.hook_horizon_s
    words = []
    if timeline.transcript is not None:
        words = [w.text.strip() for w in timeline.transcript.words if w.start < horizon]
    lines: list[str] = []
    for line in timeline.ocr:
        text = line.text.strip()
        if line.t < horizon and text and text not in lines:
            lines.append(text)
    return " ".join(w for w in words if w), " | ".join(lines)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--limit", type=int, default=None, help="first N test videos (a pilot)")
    parser.add_argument("--budget-inr", type=float, required=True, help="hard cap in rupees")
    parser.add_argument("--model", default="azure/gpt-6-sol")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")

    settings = get_settings()
    if settings.azure_api_key is None or not settings.azure_api_base:
        raise SystemExit("set HOOKLAB_AZURE_API_KEY and HOOKLAB_AZURE_API_BASE")
    import litellm

    labels = {r.id: r for r in read_labels(DATA / "raw" / "train_data.csv")}
    excluded = set((SPLITS / "excluded.txt").read_text(encoding="utf-8").split())
    ids = [
        v
        for v in (SPLITS / "test.txt").read_text(encoding="utf-8").split()
        if v not in excluded
        and (DATA / "timelines" / f"{v}.json").exists()
        and (DATA / "clips" / f"{v}.mp4").exists()
    ]
    eligible = len(ids)
    if args.limit is not None:
        ids = ids[: args.limit]

    guard = BudgetGuard(cap_inr=args.budget_inr, first_call_estimate_inr=FIRST_CALL_ESTIMATE_INR)
    rows: list[dict[str, Any]] = []
    stopped_by_budget = False
    for n, vid in enumerate(ids, start=1):
        timeline = Timeline.model_validate_json(
            (DATA / "timelines" / f"{vid}.json").read_text(encoding="utf-8")
        )
        frames = grab_frames(DATA / "clips" / f"{vid}.mp4", timeline)
        transcript, on_screen = hook_text(timeline)
        messages = build_messages(
            frames_jpeg=frames, transcript=transcript, on_screen=on_screen, title=labels[vid].title
        )
        ecr = labels[vid].ecr
        row: dict[str, Any] = {
            "id": vid,
            "label": None if ecr is None else round(ecr * 100, 4),
            "frames": len(frames),
            "score": None,
            "calls": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "cost_inr": 0.0,
            "latency_s": 0.0,
            "error": None,
        }
        for _attempt in range(2):  # one retry on a malformed answer
            if not guard.allows():
                stopped_by_budget = True
                break
            started = time.perf_counter()
            try:
                response = litellm.completion(
                    model=args.model,
                    messages=messages,
                    max_tokens=MAX_OUTPUT_TOKENS,
                    api_key=settings.azure_api_key.get_secret_value(),
                    api_base=settings.azure_api_base,
                    api_version=settings.azure_api_version,
                    timeout=120,
                )
            except Exception as exc:  # an API error is recorded, not retried
                row["error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
                break
            row["latency_s"] += time.perf_counter() - started
            usage = response["usage"]
            tin, tout = int(usage["prompt_tokens"]), int(usage["completion_tokens"])
            cost = cost_inr(args.model, tin, tout, settings.usd_inr)
            guard.spend(cost)
            row["calls"] += 1
            row["input_tokens"] += tin
            row["output_tokens"] += tout
            row["cost_inr"] += cost
            try:
                answer = parse_answer(response["choices"][0]["message"]["content"] or "")
            except ZeroShotAnswerError as exc:
                row["error"] = str(exc)
                continue
            row["score"], row["reason"], row["error"] = answer.score, answer.reason, None
            break
        row["latency_s"] = round(row["latency_s"], 2)
        row["cost_inr"] = round(row["cost_inr"], 4)
        rows.append(row)
        print(
            f"{n:>3}/{len(ids)} {vid[:8]} label {row['label']} score {row['score']} "
            f"{row['latency_s']} s Rs {row['cost_inr']} {row['error'] or ''}",
            flush=True,
        )
        if stopped_by_budget:
            print(f"stopped: the next call could pass the Rs {args.budget_inr} cap", flush=True)
            break

    scored = [r for r in rows if r["score"] is not None and r["label"] is not None]
    spent = sum(r["cost_inr"] for r in rows)
    per_video = spent / len(rows) if rows else 0.0
    out: dict[str, Any] = {
        "what": "zero-shot API baseline (spec D6): first 5 s frames plus text, fixed rubric",
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "model": args.model,
        "price_usd_per_mtok": "2.00 in, 10.00 out (docs/VERSIONS.md)",
        "usd_inr": settings.usd_inr,
        "frames_per_video": FRAMES,
        "frame_width_px": FRAME_WIDTH,
        "budget_cap_inr": args.budget_inr,
        "stopped_by_budget": stopped_by_budget,
        "test_videos_eligible": eligible,
        "videos_attempted": len(rows),
        "videos_scored": len(scored),
        "spent_inr": round(spent, 2),
        "mean_cost_per_video_inr": round(per_video, 4),
        "median_latency_s": round(statistics.median(r["latency_s"] for r in rows), 2)
        if rows
        else None,
        "projected_full_test_cost_inr": round(per_video * eligible, 2),
        "metrics": summarize([r["label"] for r in scored], [r["score"] for r in scored])
        if len(scored) >= MIN_N_FOR_METRICS
        else f"TBD: {len(scored)} scored videos, under {MIN_N_FOR_METRICS}, too few to rank",
        "rows": rows,
    }
    name = "zeroshot_pilot.json" if args.limit is not None else "zeroshot.json"
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / name).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", "utf-8")
    print(
        f"spent Rs {out['spent_inr']} on {len(rows)} videos, {len(scored)} scored; "
        f"full test split ({eligible}) projected at Rs {out['projected_full_test_cost_inr']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
