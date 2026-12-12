"""Hook Arena and Creator Voice against people (F7, the Goodhart check): when Hook Lab's model
proves an edit, do real viewers voting blind prefer it to the original? And in Script Doctor's
blind tests, do creators pick the rewrite written in their own voice?

    make eval-arena     # needs HOOKLAB_DATABASE_URL

Aggregates over every workspace, nothing per person. Shares come with 95% Wilson intervals. With
no votes the numbers are TBD: they are never estimated. Writes evals/results/arena.{json,md}.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hooklab_core.arena.service import goodhart_summary
from hooklab_core.arena.stats import votes_needed
from hooklab_core.config import get_settings
from hooklab_core.db.engine import make_engine

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "evals" / "results"


MIN_ANSWERS = 5
"""Fewer answers than this give an interval too wide to read: shown as TBD with the count."""


def _share(block: dict[str, Any], n: int) -> str:
    if block["share"] is None:
        return "TBD (no votes yet)"
    if n < MIN_ANSWERS:
        return f"TBD ({n} so far, a result needs {MIN_ANSWERS})"
    return f"{block['share']:.0%} (95% interval {block['ci_low']:.0%} to {block['ci_high']:.0%})"


def render(body: dict[str, Any]) -> str:
    edit, voice = body["proven_edit"], body["voice_tests"]
    return "\n".join(
        [
            "# Hook Arena: do people agree with the model?",
            "",
            f"Generated {body['generated_at']} by `make eval-arena`. Aggregates across workspaces.",
            "",
            "| Check | Votes | Result |",
            "|---|---|---|",
            "| Viewers prefer a model-proven edit to the original (blind, pairwise)"
            f" | {edit['votes']}"
            f" from {edit['polls']} polls | {_share(edit, edit['votes'])} |",
            f"| Creators pick the rewrite in their own voice (blind tests) | {voice['answered']}"
            f" | {_share(voice, voice['answered'])} |",
            "",
            f"About {body['votes_needed_60_40']} votes on one pair are needed before the 95%"
            " interval around a 60% share stops touching 50%.",
            "A share above 50% whose interval excludes 50% means people agree with the model more"
            " often than chance. Votes never change a score.",
            "",
        ]
    )


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    settings = get_settings()
    if settings.database_url is None:
        print("HOOKLAB_DATABASE_URL is not set: nothing to measure", file=sys.stderr)
        return 1
    engine = make_engine(settings.database_url.get_secret_value())
    body: dict[str, Any] = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        **goodhart_summary(engine),
        "votes_needed_60_40": votes_needed(0.6),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "arena.json").write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    (OUT / "arena.md").write_text(render(body), encoding="utf-8")
    print(render(body))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
