"""Build the hook library file from the perceived SnapUGC train and val videos.

    uv run python ml/data/library.py            # writes data/snapugc/library.jsonl
    uv run hooklab library ingest data/snapugc/library.jsonl

(`make library` runs both.) Train videos are what reports are shown; val videos are the queries of
the retrieval outcome eval. Test videos never enter the library. A video that says and shows no
text in its first seconds is left out, and the count is printed.
"""

from __future__ import annotations

import sys
from pathlib import Path

from hooklab_core.dataset.snapugc import read_labels
from hooklab_core.perception.schema import Timeline
from hooklab_core.retrieval.build import library_item

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "snapugc"
SPLITS = ROOT / "ml" / "splits" / "snapugc_v1"


def main() -> int:
    labels = {r.id: r for r in read_labels(DATA / "raw" / "train_data.csv")}
    excluded = set((SPLITS / "excluded.txt").read_text(encoding="utf-8").split())
    out = DATA / "library.jsonl"
    counts = {"train": 0, "val": 0, "no_text": 0, "no_timeline": 0}
    with out.open("w", encoding="utf-8", newline="\n") as fh:
        for split in ("train", "val"):
            for vid in (SPLITS / f"{split}.txt").read_text(encoding="utf-8").split():
                path = DATA / "timelines" / f"{vid}.json"
                if vid in excluded:
                    continue
                if not path.exists():
                    counts["no_timeline"] += 1
                    continue
                ecr = labels[vid].ecr
                if ecr is None:
                    raise ValueError(f"{vid} has no ECR label")
                timeline = Timeline.model_validate_json(path.read_text(encoding="utf-8"))
                item = library_item(vid, split, ecr, timeline)  # type: ignore[arg-type]
                if item is None:
                    counts["no_text"] += 1
                    continue
                fh.write(item.model_dump_json() + "\n")
                counts[split] += 1
    print(f"wrote {out.relative_to(ROOT)}: {counts}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
