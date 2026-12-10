"""Run the production perception pipeline on every SnapUGC clip (M3).

The same ``perceive`` the API runs on uploads, with the same settings, so training features
and serving features come from one code path. Resumable: a clip whose timeline exists is
skipped. Order follows the manifest, so a partial run is a random subset.

Run: uv run python scripts/snapugc_perceive.py [--limit N]
Writes (gitignored): data/snapugc/timelines/<id>.json, data/snapugc/perceive_log.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from hooklab_core.config import get_settings
from hooklab_core.perception.pipeline import build_engines, perceive

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "snapugc"
CLIPS = DATA / "clips"
TIMELINES = DATA / "timelines"
MANIFEST = DATA / "manifest.jsonl"
LOG = DATA / "perceive_log.jsonl"


def ok_ids() -> list[str]:
    ids = []
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        if line.strip():
            entry = json.loads(line)
            if entry["status"] == "ok":
                ids.append(str(entry["id"]))
    return ids


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--limit", type=int, default=0, help="stop after this many new clips")
    parser.add_argument("--shard", type=int, default=0, help="this process's share (0 based)")
    parser.add_argument("--shards", type=int, default=1, help="processes splitting the clips")
    args = parser.parse_args()
    log_path = LOG if args.shards == 1 else LOG.with_suffix(f".{args.shard}.jsonl")
    settings = get_settings()
    engines = build_engines(settings)
    TIMELINES.mkdir(parents=True, exist_ok=True)
    done = 0
    with log_path.open("a", encoding="utf-8", newline="\n") as log:
        for index, video_id in enumerate(ok_ids()):
            if index % args.shards != args.shard:
                continue
            out = TIMELINES / f"{video_id}.json"
            clip = CLIPS / f"{video_id}.mp4"
            if out.exists() or not clip.exists():
                continue
            started = time.perf_counter()
            entry: dict[str, object] = {"id": video_id}
            try:
                timeline = perceive(clip, settings=settings, engines=engines, cache=None)
                out.write_text(timeline.model_dump_json(), encoding="utf-8")
                entry["status"] = "ok"
            except Exception as exc:  # one bad clip must not stop the run
                entry.update(status="failed", reason=f"{type(exc).__name__}: {str(exc)[:200]}")
            entry["seconds"] = round(time.perf_counter() - started, 2)
            log.write(json.dumps(entry) + "\n")
            log.flush()
            done += 1
            print(f"{done}: {video_id} {entry['status']} in {entry['seconds']} s", flush=True)
            if args.limit and done >= args.limit:
                break
    return 0


if __name__ == "__main__":
    sys.exit(main())
