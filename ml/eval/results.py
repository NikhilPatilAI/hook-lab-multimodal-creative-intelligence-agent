"""Regenerate RESULTS.md from evals/results/*.json (spec D8).

Run: uv run python ml/eval/results.py   (``make eval`` trains Tier 0 first, then runs this)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from hooklab_core.modeling.results import render_results

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    found: dict[str, dict[str, Any] | None] = {}
    for name in ("tier0", "tier1", "zeroshot", "tier2"):
        path = ROOT / "evals" / "results" / f"{name}.json"
        found[name] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    text = render_results(found["tier0"], found["tier1"], found["zeroshot"], found["tier2"])
    (ROOT / "RESULTS.md").write_text(text, encoding="utf-8", newline="\n")
    used = [f"{k}.json" for k, v in found.items() if v] or ["no eval yet, all TBD"]
    print(f"wrote RESULTS.md (from {', '.join(used)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
