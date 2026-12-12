# Evals

Every number in Hook Lab's README, UI and docs comes from a script that writes to `evals/results/`. Nothing is filled in by hand; a metric that has not been measured says `TBD`.

| Eval | Command | Results | Status |
| --- | --- | --- | --- |
| Score accuracy (SROCC, PLCC, KRCC, RMSE with bootstrap CIs) | `make eval`, `make embed`, `make train-tier1` | `RESULTS.md`, `evals/results/tier0.json`, `evals/results/tier1.json` | Tier 0 and Tier 1 measured; zero-shot API baseline measured (`ml/eval/zeroshot.py`, spec D6; `evals/results/zeroshot.json`, 10-video pilot in `zeroshot_pilot.json`); Tier 2 TBD |
| Embedding choices (SigLIP int8 vs fp32, Whisper window) | `uv run python ml/eval/embedding_choices.py` | `evals/results/embedding_choices.json` | measured (M3, ADR 0011) |
| OCR engines on synthetic frames | `scripts/ocr_benchmark.py` | `evals/results/ocr_benchmark.md` | measured (M2) |
| Agent scenarios (recorded) | `make agent-evals` | `evals/results/agent_scenarios.md` | measured (M8) |
| Red team | `make redteam` | `evals/results/redteam.md` | measured, CI gate (M11) |
| Retrieval | `make eval-retrieval` | `evals/results/retrieval.md` | both parts measured: 1,305 train and 291 val SnapUGC items; similar by search barely tracks similar by outcome (shipped config Spearman 0.068 [-0.058, 0.187], random neighbours -0.013), so examples are framed as shared features, not proof |

## Retrieval (M7)

Two questions, kept apart because they are easy to confuse.

1. **Does a creator's hook find its match across languages?** 24 short hooks written for the eval (English, Hinglish, Hindi; not from any real video, `evals/retrieval/known_items.json`), each queried in its two other languages or scripts, every hook a distractor for the others. Recall@1, Recall@3 and MRR for five search setups, through the real Postgres path and the real model, inside a transaction that is rolled back. See `evals/results/retrieval.md`.
2. **Does similar by search mean similar by outcome?** For each labelled validation video, search the train split and compare its label with its 3 neighbours' mean label: Spearman with a 1,000 sample bootstrap interval, for each setup and for random neighbours. This is the question that decides whether the examples on a report are worth showing. TBD (run make eval-retrieval after M3): there is no labelled library yet.

Caveats: set 1 is small and author-written, and the shipped word weight was chosen on it (ADR 0009). Ties are broken by item id, which is random per run, so a re-run can move a query by one rank.
