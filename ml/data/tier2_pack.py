"""Build the Tier 2 data pack (spec D5) from the perceived SnapUGC clips.

For every id of the frozen splits (ml/splits/snapugc_v1 minus excluded.txt) that has a clip and a
timeline: 8 frames of the first 5 s at the Tier 1 times, resized with hooklab_core.modeling.tier2
(long side 448, whole 32 px tokens) and saved as JPEG, plus one rows.jsonl line with the split,
the label (the SnapUGC rank, 0..100, ADR 0010), the Tier 1 early-stopping flag and the fixed text
template (title and the hook's speech and on-screen text).

Only derived frames and text go into the pack; clips stay on the laptop. The pack is gitignored and
goes up to Kaggle as a private dataset (docs/plans/2026-12-12-m6-tier2.md).

Run: uv run python ml/data/tier2_pack.py [--out data/tier2_pack] [--workers 6]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from hooklab_core.dataset.snapugc import read_labels
from hooklab_core.media.ffmpeg import input_args, iter_raw_frames
from hooklab_core.modeling.embeddings import (
    DECODE_FPS,
    HOOK_S,
    frame_indices,
    frame_times,
    hook_text,
)
from hooklab_core.modeling.tier2 import (
    TIER2_FRAMES,
    PackRow,
    early_stop_member,
    frame_size,
    model_input_text,
)
from hooklab_core.perception.schema import Timeline

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "snapugc"
SPLITS = ROOT / "ml" / "splits" / "snapugc_v1"
JPEG_QUALITY = 90
TIMEOUT_S = 120.0


def _size(timeline: Timeline) -> tuple[int, int]:
    width, height = timeline.video.width, timeline.video.height
    # Rotation metadata: FFmpeg auto-rotates, so trust the orientation perception recorded.
    portrait = timeline.video.orientation == "portrait"
    if portrait != (height > width) and timeline.video.orientation != "square":
        width, height = height, width
    return frame_size(width, height)


def extract(job: tuple[str, str, Path]) -> tuple[str, list[str] | None, str | None]:
    """Write the 8 frames of one clip; returns (id, relative frame paths or None, error)."""
    vid, _split, out = job
    try:
        timeline = Timeline.model_validate_json(
            (DATA / "timelines" / f"{vid}.json").read_text(encoding="utf-8")
        )
        width, height = _size(timeline)
        duration = timeline.video.duration_s
        span = min(HOOK_S, duration) + 1.0 / DECODE_FPS
        args = [
            "-hide_banner",
            "-loglevel",
            "error",
            *input_args(DATA / "clips" / f"{vid}.mp4"),
            "-t",
            f"{span:.3f}",
            "-an",
            "-vf",
            f"fps={DECODE_FPS},scale={width}:{height}:flags=bicubic",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ]
        decoded = list(iter_raw_frames(args, width, height, timeout_s=TIMEOUT_S))
        if not decoded:
            return vid, None, "no frames decoded"
        picks = frame_indices(frame_times(duration), available=len(decoded))
        if len(picks) != TIER2_FRAMES:
            return vid, None, f"{len(picks)} frames picked"
        names = []
        for k, index in enumerate(picks):
            name = f"frames/{vid}_{k}.jpg"
            Image.fromarray(np.ascontiguousarray(decoded[index])).save(
                out / name, quality=JPEG_QUALITY
            )
            names.append(name)
        return vid, names, None
    except Exception as exc:  # one bad clip must not stop the pack
        return vid, None, f"{type(exc).__name__}: {exc}"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "tier2_pack")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--limit", type=int, default=None, help="first N ids per split (a check)")
    args = parser.parse_args()
    out: Path = args.out
    (out / "frames").mkdir(parents=True, exist_ok=True)

    labels = {r.id: r for r in read_labels(DATA / "raw" / "train_data.csv")}
    excluded = set((SPLITS / "excluded.txt").read_text(encoding="utf-8").split())
    jobs: list[tuple[str, str, Path]] = []
    for split in ("train", "val", "test"):
        ids = [
            v
            for v in (SPLITS / f"{split}.txt").read_text(encoding="utf-8").split()
            if v not in excluded
            and (DATA / "timelines" / f"{v}.json").exists()
            and (DATA / "clips" / f"{v}.mp4").exists()
        ]
        jobs += [(v, split, out) for v in ids[: args.limit]]

    started = time.time()
    rows: list[PackRow] = []
    failures: dict[str, str] = {}
    split_of = {vid: split for vid, split, _o in jobs}
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for n, (vid, frames, error) in enumerate(pool.map(extract, jobs, chunksize=4), start=1):
            if frames is None:
                failures[vid] = error or "unknown"
                continue
            label = labels[vid]
            if label.ecr is None:
                failures[vid] = "no ECR label"
                continue
            timeline = Timeline.model_validate_json(
                (DATA / "timelines" / f"{vid}.json").read_text(encoding="utf-8")
            )
            split = split_of[vid]
            rows.append(
                PackRow(
                    id=vid,
                    split=split,
                    label=round(label.ecr * 100, 4),
                    early_stop=split == "train" and early_stop_member(vid),
                    text=model_input_text(label.title, hook_text(timeline)),
                    frames=frames,
                )
            )
            if n % 200 == 0:
                print(f"{n}/{len(jobs)} in {time.time() - started:.0f} s", flush=True)

    rows.sort(key=lambda r: (r.split, r.id))
    (out / "rows.jsonl").write_text("".join(r.to_json() + "\n" for r in rows), encoding="utf-8")
    counts = {s: sum(r.split == s for r in rows) for s in ("train", "val", "test")}
    summary = {
        "rows": counts,
        "early_stop": sum(r.early_stop for r in rows),
        "failures": failures,
        "seconds": round(time.time() - started, 1),
    }
    (out / "pack_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "failures"}), flush=True)
    print(f"failures: {len(failures)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
