"""Offline retrieval eval (M7): writes evals/results/retrieval.{json,md}.

1. Cross-language matching (runs now): the author-written hooks in evals/retrieval/known_items.json
   are loaded into the hook library inside a transaction that is rolled back, so nothing stays in
   the library users see. Each hook is queried in two other languages or scripts through the real
   search path (Postgres HNSW and full-text, the real multilingual-e5-small model). Recall at 1 and
   3 and MRR per search configuration.
2. Outcome (the spec's question, needs the M3 library): for every labelled validation item, search
   the train split and correlate the query's label with its neighbours' mean label (Spearman with a
   1,000 sample bootstrap interval), for each configuration and a random baseline. Until the library
   holds labelled validation items this part is reported as TBD.

Needs HOOKLAB_DATABASE_URL. Run with `make eval-retrieval`.
"""

from __future__ import annotations

import json
import platform
import random
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

from sqlalchemy import Connection, text

from hooklab_core.config import get_settings
from hooklab_core.db.engine import make_engine
from hooklab_core.retrieval.embed import TextEmbedder, load_embedder
from hooklab_core.retrieval.evaluate import known_item_metrics, neighbour_correlation
from hooklab_core.retrieval.schema import HookFeatures
from hooklab_core.retrieval.search import LibraryItemIn, hybrid_search, ingest

ROOT = Path(__file__).resolve().parents[1]
KNOWN = ROOT / "evals" / "retrieval" / "known_items.json"
OUT_JSON = ROOT / "evals" / "results" / "retrieval.json"
OUT_MD = ROOT / "evals" / "results" / "retrieval.md"
EVAL_SOURCE: Final = "known-items-eval"
MIN_OUTCOME_QUERIES: Final = 50

CONFIGS: Final[dict[str, dict[str, Any]]] = {
    "words (full-text only)": {"arms": frozenset({"sparse"})},
    "meaning (embedding only)": {"arms": frozenset({"dense"})},
    "meaning + romanized Hindi": {"arms": frozenset({"dense", "romanized"})},
    "hybrid, equal weights (RRF as first specced)": {
        "arms": frozenset({"dense", "sparse"}),
        "sparse_weight": 1.0,
        "min_word_len": 1,
    },
    "hybrid + romanized Hindi, words at weight 0.1 (shipped)": {
        "arms": frozenset({"dense", "sparse", "romanized"}),
    },
}
SHIPPED: Final = "hybrid + romanized Hindi, words at weight 0.1 (shipped)"
NO_FEATURES = HookFeatures(
    speech_onset_s=None,
    first_cut_s=None,
    cuts_in_hook=0,
    text_on_screen_s=None,
    face_in_first_s=None,
    leading_silence_s=0.0,
)


def _known_items() -> list[dict[str, Any]]:
    data = json.loads(KNOWN.read_text(encoding="utf-8"))
    items: list[dict[str, Any]] = data["items"]
    return items


def cross_language(conn: Connection, embedder: TextEmbedder) -> dict[str, Any]:
    items = _known_items()
    ingest(
        conn,
        [
            LibraryItemIn(
                source=EVAL_SOURCE,
                source_id=item["id"],
                split="train",
                label=0.5,
                hook_text=item["hook"],
                language=item["lang"],
                features=NO_FEATURES,
            )
            for item in items
        ],
        embedder,
    )
    # Only the eval items: anything already in the library is hidden from this measurement.
    conn.execute(
        text("UPDATE hook_library SET split = 'test' WHERE source <> :s"), {"s": EVAL_SOURCE}
    )
    results: dict[str, Any] = {}
    latencies: list[float] = []
    for name, options in CONFIGS.items():
        ranks: list[int | None] = []
        by_pair: dict[str, list[int | None]] = {}
        for item in items:
            for query in item["queries"]:
                started = time.perf_counter()
                found = hybrid_search(conn, query["text"], embedder, k=len(items), **options)
                if name == SHIPPED:
                    latencies.append((time.perf_counter() - started) * 1000.0)
                texts = [hit.hook_text for hit in found.hits]
                rank = texts.index(item["hook"]) + 1 if item["hook"] in texts else None
                ranks.append(rank)
                by_pair.setdefault(f"{query['lang']} query, {item['lang']} hook", []).append(rank)
        results[name] = {
            "overall": known_item_metrics(ranks),
            "by_pair": {pair: known_item_metrics(r) for pair, r in sorted(by_pair.items())},
        }
    return {
        "items": len(items),
        "queries": sum(len(i["queries"]) for i in items),
        "configs": results,
        "shipped_latency_ms_median": statistics.median(latencies),
    }


def outcome(conn: Connection, embedder: TextEmbedder | None) -> dict[str, Any]:
    rows = conn.execute(
        text("SELECT hook_text, label FROM hook_library WHERE split = 'val' AND source <> :s"),
        {"s": EVAL_SOURCE},
    ).all()
    if len(rows) < MIN_OUTCOME_QUERIES:
        return {
            "status": "TBD",
            "reason": f"needs at least {MIN_OUTCOME_QUERIES} labelled validation items in the "
            f"library (found {len(rows)}); the library is built in M3",
        }
    train = [
        float(r[0])
        for r in conn.execute(text("SELECT label FROM hook_library WHERE split = 'train'")).all()
    ]
    queries = [float(r[1]) for r in rows]
    out: dict[str, Any] = {"status": "measured", "validation_queries": len(rows), "configs": {}}
    for name, options in CONFIGS.items():
        neighbours = [
            [hit.label for hit in hybrid_search(conn, r[0], embedder, k=3, **options).hits]
            for r in rows
        ]
        out["configs"][name] = neighbour_correlation(queries, neighbours)
    rng = random.Random(0)  # noqa: S311 (a baseline, not security)
    random_neighbours = [rng.sample(train, k=min(3, len(train))) for _ in rows]
    out["configs"]["random neighbours (baseline)"] = neighbour_correlation(
        queries, random_neighbours
    )
    return out


def _pct(value: float) -> str:
    return f"{100.0 * value:.1f}%"


def render(result: dict[str, Any]) -> str:
    cross = result["cross_language"]
    lines = [
        "# Retrieval eval (M7)",
        "",
        f"Measured {result['measured']} on {result['machine']}, CPU only. "
        f"Model `{result['model']}`.",
        "",
        "## 1. Cross-language matching (author-written set)",
        "",
        f"{cross['items']} short hooks written for this eval (English, Hinglish, Hindi; not from "
        f"any real video), each queried in its two other languages or scripts: "
        f"{cross['queries']} queries, every hook a distractor for the others. This shows whether "
        "a creator's hook finds its match across languages. It does not show that neighbours "
        "share outcomes (part 2). The word weight of the shipped row was chosen on this same "
        "set (ADR 0009), so treat its numbers as indicative. Ties are broken by item id, which is "
        "random per run, so a re-run can move a query by one rank.",
        "",
        "| Configuration | Recall@1 | Recall@3 | MRR |",
        "|---|---|---|---|",
    ]
    for name, data in cross["configs"].items():
        m = data["overall"]
        lines.append(
            f"| {name} | {_pct(m['recall_at_1'])} | {_pct(m['recall_at_3'])} | {m['mrr']:.3f} |"
        )
    lines += [
        "",
        f"Shipped configuration, Recall@3 by query and hook language "
        f"(median search time {cross['shipped_latency_ms_median']:.0f} ms):",
        "",
        "| Pair | Queries | Recall@1 | Recall@3 |",
        "|---|---|---|---|",
    ]
    for pair, m in cross["configs"][SHIPPED]["by_pair"].items():
        lines.append(
            f"| {pair} | {m['queries']} | {_pct(m['recall_at_1'])} | {_pct(m['recall_at_3'])} |"
        )
    out = result["outcome"]
    lines += ["", "## 2. Does similar by search mean similar by outcome?", ""]
    if out["status"] == "TBD":
        lines.append(f"TBD (run make eval-retrieval after M3): {out['reason']}.")
    else:
        lines += [
            f"{out['validation_queries']} validation videos, each searched against the train "
            "split; Spearman between a video's label and its 3 neighbours' mean label, "
            "95% bootstrap interval (1,000 samples).",
            "",
            "| Configuration | Spearman | 95% CI |",
            "|---|---|---|",
        ]
        for name, m in out["configs"].items():
            lines.append(
                f"| {name} | {m['spearman']:.3f} | {m['ci_low']:.3f} to {m['ci_high']:.3f} |"
            )
    return "\n".join(lines) + "\n"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    settings = get_settings()
    if settings.database_url is None:
        print("HOOKLAB_DATABASE_URL is not set", file=sys.stderr)
        return 2
    embedder = load_embedder(settings)
    if embedder is None:
        print("multilingual-e5-small is unavailable: the eval needs it", file=sys.stderr)
        return 2
    engine = make_engine(settings.database_url.get_secret_value())
    try:
        with engine.connect() as conn:
            outcome_result = outcome(conn, embedder)
            conn.rollback()
            trans = conn.begin()
            try:
                cross = cross_language(conn, embedder)
            finally:
                trans.rollback()
    finally:
        engine.dispose()
    result = {
        "measured": datetime.now(UTC).date().isoformat(),
        "machine": f"{platform.system()} {platform.machine()}",
        "model": "intfloat/multilingual-e5-small (ONNX, pinned in model_store.py)",
        "cross_language": cross,
        "outcome": outcome_result,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    OUT_MD.write_text(render(result), encoding="utf-8", newline="\n")
    print(render(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
