"""Regenerate RESULTS.md from evals/results/*.json (spec D8).

Run: uv run python ml/eval/results.py   (``make eval`` trains Tier 0 first, then runs this)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from hooklab_core.modeling.results import render_results

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    path = ROOT / "evals" / "results" / "tier0.json"
    tier0 = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    (ROOT / "RESULTS.md").write_text(render_results(tier0), encoding="utf-8", newline="\n")
    print(f"wrote RESULTS.md ({'from tier0.json' if tier0 else 'no eval yet, all TBD'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
