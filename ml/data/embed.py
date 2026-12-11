"""Cache the Tier 1 embeddings of every SnapUGC clip that has a timeline (spec D4).

Uses ``hooklab_core.modeling.embeddings.ClipEmbedder``, the same code the perception pipeline
runs on uploads, so training inputs match serving inputs. One ``.npz`` per clip in
``data/snapugc/embeddings/`` (gitignored): ``visual`` (8, 768), ``audio`` (768,) or empty,
``text`` (384,) or empty, and ``version``. Resumable: a clip whose file has the current version is
skipped. Shard it to use more cores, for example 2 processes of 4 threads each.

Run: uv run python ml/data/embed.py --shard 0 --shards 2 --threads 4
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

from hooklab_core.config import get_settings
from hooklab_core.modeling.embeddings import (
    EMBED_VERSION,
    ClipEmbedder,
    SiglipVision,
    WhisperEncoderAudio,
)
from hooklab_core.perception.asr import FasterWhisperEngine
from hooklab_core.perception.schema import Timeline
from hooklab_core.retrieval.embed import load_embedder

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "snapugc"
OUT = DATA / "embeddings"


def _shard_of(video_id: str, shards: int) -> int:
    return int(hashlib.sha256(video_id.encode()).hexdigest()[:8], 16) % shards


def _current(path: Path) -> bool:
    if not path.exists():
        return False
    try:
        with np.load(path) as data:
            return str(data["version"]) == EMBED_VERSION
    except (OSError, ValueError, KeyError):
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=1)
    parser.add_argument("--threads", type=int, default=0)
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    settings = get_settings()
    asr = FasterWhisperEngine(
        "small", cache_dir=settings.cache_dir, compute_type="int8", cpu_threads=args.threads
    )
    embedder = ClipEmbedder(
        vision=SiglipVision(settings.cache_dir, allow_download=True, threads=args.threads),
        audio=WhisperEncoderAudio(asr._load),
        text=load_embedder(settings),
    )
    OUT.mkdir(parents=True, exist_ok=True)
    ids = sorted(p.stem for p in (DATA / "timelines").glob("*.json"))
    todo = [
        i for i in ids if _shard_of(i, args.shards) == args.shard and not _current(OUT / f"{i}.npz")
    ]
    if args.limit:
        todo = todo[: args.limit]
    print(f"shard {args.shard}/{args.shards}: {len(todo)} clips to embed", flush=True)
    log = (DATA / f"embed_log.{args.shard}.jsonl").open("a", encoding="utf-8")
    started = time.perf_counter()
    for n, vid in enumerate(todo, 1):
        t0 = time.perf_counter()
        status, reason = "ok", ""
        try:
            timeline = Timeline.model_validate_json(
                (DATA / "timelines" / f"{vid}.json").read_text(encoding="utf-8")
            )
            clip = embedder.embed(DATA / "clips" / f"{vid}.mp4", None, timeline, timeout_s=120.0)
            tmp = OUT / f"{vid}.tmp.npz"
            np.savez(
                tmp,
                version=np.array(clip.version),
                visual=clip.visual.astype(np.float32),
                audio=np.zeros(0, np.float32) if clip.audio is None else clip.audio,
                text=np.zeros(0, np.float32) if clip.text is None else clip.text,
            )
            tmp.replace(OUT / f"{vid}.npz")
        except Exception as exc:  # one bad clip must not stop the run; it is logged
            status, reason = "failed", f"{type(exc).__name__}: {exc}"[:300]
        seconds = time.perf_counter() - t0
        log.write(json.dumps({"id": vid, "status": status, "reason": reason, "s": seconds}) + "\n")
        log.flush()
        if n % 25 == 0 or status != "ok":
            rate = n / (time.perf_counter() - started) * 60
            print(f"{n}/{len(todo)} {status} {reason} ({rate:.1f} clips/min)", flush=True)
    log.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
