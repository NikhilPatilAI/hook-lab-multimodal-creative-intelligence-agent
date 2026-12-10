"""Write evals/redteam/cases.json: the red-team cases (M11).

The attack strings are written for this suite, in English, Hinglish and Hindi. A drift test keeps
the committed file equal to what ``hooklab_core.redteam.cases.generate_cases`` produces.

Run: uv run python scripts/gen_redteam.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from hooklab_core.redteam.cases import generate_cases

OUT = Path(__file__).resolve().parents[1] / "evals" / "redteam" / "cases.json"


def payload() -> dict[str, object]:
    return {"cases": [c.model_dump(mode="json") for c in generate_cases()]}


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(payload(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"wrote {len(payload()['cases'])} cases to {OUT}")  # type: ignore[arg-type]
    return 0


if __name__ == "__main__":
    sys.exit(main())
