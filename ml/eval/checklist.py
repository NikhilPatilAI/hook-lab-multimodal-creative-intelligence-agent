"""Measured brand checklist (research idea S9): does following each common hook rule go with a
higher Hook Rank in the labelled hook library? The SnapUGC label is a rank among Spotlight videos
(ADR 0010), so differences are in rank points out of 100, never a share of viewers.

    make eval-checklist     # needs the library loaded (make library) and HOOKLAB_DATABASE_URL

For each rule: mean label of videos that follow it minus those that do not, with a 95% bootstrap
interval (2000 resamples, seed 0). Writes evals/results/checklist.{json,md} and the packaged asset
hooklab_core/assets/checklist.json that reports read. The link is observed, not causal.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select

from hooklab_core.checklist import RULES, measure, to_json
from hooklab_core.config import get_settings
from hooklab_core.db.engine import make_engine
from hooklab_core.db.tables import hook_library

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "evals" / "results"
ASSET = ROOT / "packages" / "hooklab_core" / "src" / "hooklab_core" / "assets" / "checklist.json"
N_BOOT = 2000
SEED = 0


def _pts(value: float | None) -> str:
    return "TBD" if value is None else f"{value * 100:+.1f}"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    settings = get_settings()
    if settings.database_url is None:
        print("HOOKLAB_DATABASE_URL is not set: nothing to measure", file=sys.stderr)
        return 1
    engine = make_engine(settings.database_url.get_secret_value())
    with engine.connect() as conn:
        rows = conn.execute(
            select(hook_library.c.split, hook_library.c.label, hook_library.c.features)
        ).all()
    if not rows:
        print("the hook library is empty (make library): nothing to measure", file=sys.stderr)
        return 1
    features = [dict(r.features) for r in rows]
    labels = [float(r.label) for r in rows]
    splits = sorted({r.split for r in rows})
    measured = measure(features, labels, n_boot=N_BOOT, seed=SEED)
    labels_by_id = {rule.id: rule.label for rule in RULES}
    body: dict[str, Any] = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "source": "hook_library (SnapUGC; label is a rank among Spotlight videos, ADR 0010)",
        "unit": "rank points out of 100 (stored on the 0 to 1 scale)",
        "splits": splits,
        "n": len(rows),
        "n_boot": N_BOOT,
        "seed": SEED,
        "ci": 0.95,
        "rules": to_json(measured),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    text = json.dumps(body, indent=2) + "\n"
    (OUT / "checklist.json").write_text(text, encoding="utf-8", newline="\n")
    ASSET.write_text(text, encoding="utf-8", newline="\n")

    lines = [
        "# Measured brand checklist",
        "",
        f"Generated {body['generated_at']} by `make eval-checklist` from {len(rows)} labelled "
        f"hooks "
        f"in the hook library (splits: {', '.join(splits)}). Difference in mean Hook Rank, in rank "
        f"points out of 100, for videos that follow the rule minus those that do not, with a 95% "
        f"bootstrap interval ({N_BOOT} resamples, seed {SEED}). The SnapUGC label is a rank among "
        f"Spotlight videos (ADR 0010), not a share of viewers.",
        "",
        "| Rule | Follow | Do not | Difference (rank points) | 95% CI | Shown on reports |",
        "|---|---|---|---|---|---|",
    ]
    for m in measured:
        ci = "TBD" if m.ci_low is None else f"[{_pts(m.ci_low)}, {_pts(m.ci_high)}]"
        lines.append(
            f"| {labels_by_id[m.rule]} | {m.n_with} | {m.n_without} | {_pts(m.diff)} | {ci} | "
            f"{'yes' if m.shown else 'no clear link'} |"
        )
    lines += [
        "",
        "How to read it:",
        "",
        "* A rule is shown on a report only when its interval excludes zero.",
        "* Six rules are tested at 95% each, so one of them could cross zero by chance.",
        "* The link is observed, not causal: a rule can travel with something else that matters.",
        "  Hook Surgeon is how a change is proved on your own video.",
        "",
    ]
    (OUT / "checklist.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    for m in measured:
        print(f"{m.rule:22} diff {_pts(m.diff):>6} rank points  shown={m.shown}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
