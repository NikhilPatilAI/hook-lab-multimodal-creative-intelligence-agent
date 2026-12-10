"""Build the SnapUGC subset: make data N=2000 (M3).

Reads the official label CSV (download it first, see docs/DATA_CARD.md), walks the ids in a
seeded order, and keeps the first N whose video still downloads and passes the upload
validator, as a 10 s clip. Resumable: the manifest records every id tried, so a rerun skips
them. Dead links are recorded too, because who disappeared is part of the data card.

Run: uv run python scripts/snapugc_data.py --n 2000
Writes (all gitignored): data/snapugc/clips/<id>.mp4, data/snapugc/manifest.jsonl
Writes (committed): ml/splits/snapugc_v1/{train,val,test}.txt and SHA256SUMS
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from hooklab_core.config import get_settings
from hooklab_core.dataset.snapugc import (
    ClipUnavailable,
    LabelRow,
    fetch_clip,
    read_labels,
    sample_order,
    split_of,
)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "snapugc"
LABELS = DATA / "raw" / "train_data.csv"
CLIPS = DATA / "clips"
MANIFEST = DATA / "manifest.jsonl"
SPLITS = ROOT / "ml" / "splits" / "snapugc_v1"


def load_manifest() -> dict[str, dict[str, object]]:
    if not MANIFEST.exists():
        return {}
    out: dict[str, dict[str, object]] = {}
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        if line.strip():
            entry = json.loads(line)
            out[str(entry["id"])] = entry
    return out


def attempt(row: LabelRow) -> dict[str, object]:
    settings = get_settings()
    started = time.perf_counter()
    entry: dict[str, object] = {"id": row.id, "split": split_of(row.id)}
    try:
        duration = fetch_clip(row, CLIPS / f"{row.id}.mp4", settings)
        entry.update(status="ok", clip_s=round(duration, 3))
    except ClipUnavailable as exc:
        entry.update(status="unavailable", reason=str(exc)[:200])
    entry["seconds"] = round(time.perf_counter() - started, 2)
    return entry


def refetch(rows: dict[str, LabelRow], manifest: dict[str, dict[str, object]], workers: int) -> int:
    """On another machine: fetch exactly the clips this manifest kept. Links that died since
    are counted, not replaced, so every machine trains on the same ids."""
    CLIPS.mkdir(parents=True, exist_ok=True)
    missing = [
        rows[i]
        for i, e in manifest.items()
        if e["status"] == "ok" and not (CLIPS / f"{i}.mp4").exists()
    ]
    with ThreadPoolExecutor(workers) as pool:
        lost = sum(entry["status"] != "ok" for entry in pool.map(attempt, missing))
    print(f"refetched {len(missing) - lost} of {len(missing)}; {lost} links died since")
    return 0


def write_splits(manifest: dict[str, dict[str, object]]) -> None:
    SPLITS.mkdir(parents=True, exist_ok=True)
    sums = []
    for split in ("train", "val", "test"):
        ids = sorted(i for i, e in manifest.items() if e["status"] == "ok" and e["split"] == split)
        body = "".join(f"{i}\n" for i in ids)
        (SPLITS / f"{split}.txt").write_text(body, encoding="utf-8", newline="\n")
        sums.append(f"{hashlib.sha256(body.encode()).hexdigest()}  {split}.txt")
    (SPLITS / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--n", type=int, default=2000, help="alive clips to keep")
    parser.add_argument("--seed", type=int, default=20261210)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--refetch", action="store_true", help="fetch kept clips that are missing")
    args = parser.parse_args()
    if not LABELS.exists():
        print(f"missing {LABELS}: download the SnapUGC train labels first (docs/DATA_CARD.md)")
        return 2
    rows = {r.id: r for r in read_labels(LABELS) if r.ecr is not None}
    manifest = load_manifest()
    if args.refetch:
        return refetch(rows, manifest, args.workers)
    ok = sum(e["status"] == "ok" for e in manifest.values())
    todo = [i for i in sample_order(list(rows), seed=args.seed) if i not in manifest]
    print(f"{len(rows)} labelled ids, {len(manifest)} tried before, {ok} clips kept", flush=True)
    CLIPS.mkdir(parents=True, exist_ok=True)
    with (
        MANIFEST.open("a", encoding="utf-8", newline="\n") as log,
        ThreadPoolExecutor(args.workers) as pool,
    ):
        cursor = 0
        while ok < args.n and cursor < len(todo):
            batch = todo[cursor : cursor + args.workers * 4]
            cursor += len(batch)
            futures = [pool.submit(attempt, rows[i]) for i in batch]
            for future in as_completed(futures):
                entry = future.result()
                manifest[str(entry["id"])] = entry
                log.write(json.dumps(entry) + "\n")
                ok += entry["status"] == "ok"
            log.flush()
            tried = len(manifest)
            print(f"tried {tried}, kept {ok} ({100 * ok / tried:.1f}% alive)", flush=True)
    write_splits(manifest)
    print(f"kept {ok} clips; splits in {SPLITS}")
    return 0 if ok >= args.n else 1


if __name__ == "__main__":
    sys.exit(main())
