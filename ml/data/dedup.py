"""Find near-duplicate SnapUGC clips that straddle two splits (spec D2), and exclude them.

Three keyframes per clip (0, 2 and 4 s) become 9x8 grayscale thumbnails through FFmpeg, then
64-bit difference hashes. A pair whose keyframes all match within 6 bits and that sits in two
different splits is a leak: the val or test member is excluded from training and evaluation.

Run: uv run python ml/data/dedup.py
Writes (committed): ml/splits/snapugc_v1/duplicates.json and excluded.txt
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from hooklab_core.dataset.dedup import cross_split_duplicates, dhash
from hooklab_core.media.ffmpeg import input_args, run_tool

ROOT = Path(__file__).resolve().parents[2]
CLIPS = ROOT / "data" / "snapugc" / "clips"
SPLITS = ROOT / "ml" / "splits" / "snapugc_v1"
FRAMES = 3
MAX_DISTANCE = 6
_ORDER = {"train": 0, "val": 1, "test": 2}


def clip_hashes(path: Path) -> list[int] | None:
    raw = run_tool(
        "ffmpeg",
        [
            "-nostdin",
            "-loglevel",
            "error",
            "-t",
            "5",
            *input_args(path),
            "-vf",
            "fps=0.5,scale=9:8:flags=area,format=gray",
            "-frames:v",
            str(FRAMES),
            "-f",
            "rawvideo",
            "-",
        ],
        timeout_s=60.0,
    )
    if len(raw) < FRAMES * 72:
        return None
    frames = np.frombuffer(raw[: FRAMES * 72], dtype=np.uint8).reshape(FRAMES, 8, 9)
    return [dhash(f) for f in frames]


def main() -> int:
    split = {
        vid: name
        for name in ("train", "val", "test")
        for vid in (SPLITS / f"{name}.txt").read_text(encoding="utf-8").split()
    }
    ids = sorted(i for i in split if (CLIPS / f"{i}.mp4").exists())
    with ThreadPoolExecutor(6) as pool:
        results = dict(
            zip(ids, pool.map(lambda i: clip_hashes(CLIPS / f"{i}.mp4"), ids), strict=True)
        )
    hashes = {i: h for i, h in results.items() if h is not None}
    pairs = cross_split_duplicates(hashes, split, max_distance=MAX_DISTANCE)
    # exclude the member in the later split (val before test), so train keeps its rows
    excluded = sorted({max(a, b, key=lambda v: _ORDER[split[v]]) for a, b in pairs})
    report = {
        "method": f"dHash of {FRAMES} keyframes (0, 2, 4 s), all within {MAX_DISTANCE} bits",
        "clips_hashed": len(hashes),
        "clips_unreadable": len(results) - len(hashes),
        "cross_split_pairs": [[a, split[a], b, split[b]] for a, b in pairs],
        "excluded": excluded,
    }
    (SPLITS / "duplicates.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (SPLITS / "excluded.txt").write_text("".join(f"{i}\n" for i in excluded), encoding="utf-8")
    print(f"hashed {len(hashes)}, {len(pairs)} cross-split pairs, {len(excluded)} excluded")
    return 0


if __name__ == "__main__":
    sys.exit(main())
