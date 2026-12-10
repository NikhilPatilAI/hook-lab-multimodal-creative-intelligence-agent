"""Build the landing page's sample report from the synthetic slow_start fixture.

The sample is real Hook Lab output (the full perception pipeline plus the report builder) on a
synthetic test video, never a real person's video. The web app labels it as a sample. Run
`make fixtures` first, then `make sample-report`.
"""

from __future__ import annotations

import sys
from pathlib import Path

from hooklab_core.perception.pipeline import perceive
from hooklab_core.report import build_report
from hooklab_core.scoring import NoModelScorer

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "generated" / "slow_start.mp4"
TARGET = ROOT / "apps" / "web" / "src" / "content" / "sample-report.json"


def main() -> int:
    if not FIXTURE.is_file():
        print(f"missing {FIXTURE.relative_to(ROOT)}: run `make fixtures` first", file=sys.stderr)
        return 1
    timeline = perceive(FIXTURE)
    report = build_report(timeline, NoModelScorer())
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {TARGET.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
