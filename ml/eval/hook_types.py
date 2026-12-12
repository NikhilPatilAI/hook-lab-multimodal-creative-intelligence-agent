"""Hook type tags (research idea, M7): how each kind of opening ranks in the labelled hook library.

    make eval-hook-types    # reads data/snapugc/library.jsonl (make library writes it)

For each type: the mean Hook Rank of library hooks of that type with a 95% bootstrap interval, and
the difference from hooks that are not of that type, only where both groups have at least 30
hooks. The SnapUGC label is a rank among Spotlight videos (ADR 0010), so these are rank points out
of 100, never a share of viewers. Writes evals/results/hook_types.{json,md} and the packaged asset
hooklab_core/assets/hook_types.json that reports read. The link is observed, not causal.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hooklab_core.hook_types import MIN_EXAMPLES, TYPES, measure, to_json

ROOT = Path(__file__).resolve().parents[2]
LIBRARY = ROOT / "data" / "snapugc" / "library.jsonl"
OUT = ROOT / "evals" / "results"
ASSET = ROOT / "packages" / "hooklab_core" / "src" / "hooklab_core" / "assets" / "hook_types.json"
N_BOOT = 2000
SEED = 0


def _pts(value: float | None, sign: bool = False) -> str:
    if value is None:
        return "TBD"
    return f"{value * 100:+.1f}" if sign else f"{value * 100:.1f}"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    if not LIBRARY.is_file():
        print(f"{LIBRARY} is missing (make library): nothing to measure", file=sys.stderr)
        return 1
    rows = [json.loads(line) for line in LIBRARY.read_text(encoding="utf-8").splitlines() if line]
    rows = [r for r in rows if r["split"] in ("train", "val")]
    texts = [str(r["hook_text"]) for r in rows]
    labels = [float(r["label"]) for r in rows]
    splits = sorted({r["split"] for r in rows})
    measured = measure(texts, labels, n_boot=N_BOOT, seed=SEED)
    body: dict[str, Any] = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "source": "hook library (SnapUGC; label is a rank among Spotlight videos, ADR 0010)",
        "unit": "rank points out of 100 (stored on the 0 to 1 scale)",
        "splits": splits,
        "n": len(rows),
        "mean_all": sum(labels) / len(labels),
        "min_examples": MIN_EXAMPLES,
        "n_boot": N_BOOT,
        "seed": SEED,
        "ci": 0.95,
        "types": to_json(measured),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    text = json.dumps(body, indent=2) + "\n"
    (OUT / "hook_types.json").write_text(text, encoding="utf-8", newline="\n")
    ASSET.write_text(text, encoding="utf-8", newline="\n")

    labels_by_id = {t.id: t.label for t in TYPES}
    lines = [
        "# Hook types in the hook library",
        "",
        f"Generated {body['generated_at']} by `make eval-hook-types` from {len(rows)} labelled "
        "hooks "
        f"(splits: {', '.join(splits)}; test videos never enter the library). A hook's type comes "
        "from fixed word rules on its speech and on-screen text in English, Roman Hinglish and "
        "Devanagari (`hooklab_core/hook_types.py`); a hook can have several types or none. Mean "
        f"Hook Rank of the library: {_pts(body['mean_all'])}. Rank points out of 100 with 95% "
        f"bootstrap intervals ({N_BOOT} resamples, seed {SEED}); the SnapUGC label is a rank among "
        "Spotlight videos (ADR 0010), not a share of viewers.",
        "",
        "| Type | Hooks | Mean rank [95% CI] | Difference from the rest [95% CI] | Clear link |",
        "|---|---|---|---|---|",
    ]
    for m in measured:
        mean = (
            "too few hooks"
            if m.mean_with is None
            else f"{_pts(m.mean_with)} [{_pts(m.mean_ci_low)}, {_pts(m.mean_ci_high)}]"
        )
        diff = (
            "TBD"
            if m.diff is None
            else f"{_pts(m.diff, True)} [{_pts(m.ci_low, True)}, {_pts(m.ci_high, True)}]"
        )
        lines.append(
            f"| {labels_by_id[m.type]} | {m.n_with} | {mean} | {diff} | "
            f"{'yes' if m.shown else 'no'} |"
        )
    lines += [
        "",
        "How to read it:",
        "",
        f"* A type is measured only when at least {MIN_EXAMPLES} hooks have it and "
        f"{MIN_EXAMPLES} do not.",
        "* Six types are tested at 95% each, so one could cross zero by chance.",
        "* The library is mostly English Spotlight videos with noisy on-screen text, so the "
        "Hinglish and Devanagari word rules are barely exercised here.",
        "* Observed, not causal: Hook Surgeon is how a change is proved on your own video.",
        "",
    ]
    (OUT / "hook_types.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    for m in measured:
        print(
            f"{m.type:10} n={m.n_with:4} mean {_pts(m.mean_with):>5} diff {_pts(m.diff, True):>6}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
