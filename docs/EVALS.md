# Evals

Every number in Hook Lab's README, UI and docs comes from a script that writes to `evals/results/`. Nothing is filled in by hand; a metric that has not been measured says `TBD`.

| Eval | Command | Results | Status |
| --- | --- | --- | --- |
| Score accuracy (SROCC, PLCC, KRCC, RMSE with bootstrap CIs) | `make eval`, `make embed`, `make train-tier1` | `RESULTS.md`, `evals/results/tier0.json`, `evals/results/tier1.json` | Tier 0 and Tier 1 measured; zero-shot API baseline measured (`ml/eval/zeroshot.py`, spec D6; `evals/results/zeroshot.json`, 10-video pilot in `zeroshot_pilot.json`); Tier 2 TBD |
| Embedding choices (SigLIP int8 vs fp32, Whisper window) | `uv run python ml/eval/embedding_choices.py` | `evals/results/embedding_choices.json` | measured (M3, ADR 0011) |
| OCR engines on synthetic frames | `scripts/ocr_benchmark.py` | `evals/results/ocr_benchmark.md` | measured (M2) |
| Agent scenarios (recorded) | `make agent-evals` | `evals/results/agent_scenarios.md` | measured (M8) |
| Red team | `make redteam` | `evals/results/redteam.md` | measured, CI gate (M11) |
| Hook Surgeon (F2 acceptance, null-edit noise margin) | `make eval-surgeon` | `evals/results/surgeon.md`, `evals/results/surgeon.json` | measured (M9) on the synthetic fixtures: slow_start gets a proven edit, strong_start gets none; margin 3.8 rank points |
| Retrieval | `make eval-retrieval` | `evals/results/retrieval.md` | both parts measured: 1,305 train and 291 val SnapUGC items; similar by search barely tracks similar by outcome (shipped config Spearman 0.068 [-0.058, 0.187], random neighbours -0.013), so examples are framed as shared features, not proof |

## Retrieval (M7)

Two questions, kept apart because they are easy to confuse.

1. **Does a creator's hook find its match across languages?** 24 short hooks written for the eval (English, Hinglish, Hindi; not from any real video, `evals/retrieval/known_items.json`), each queried in its two other languages or scripts, every hook a distractor for the others. Recall@1, Recall@3 and MRR for five search setups, through the real Postgres path and the real model, inside a transaction that is rolled back. See `evals/results/retrieval.md`.
2. **Does similar by search mean similar by outcome?** For each labelled validation video, search the train split and compare its label with its 3 neighbours' mean label: Spearman with a 1,000 sample bootstrap interval, for each setup and for random neighbours. This is the question that decides whether the examples on a report are worth showing. Measured on 1,305 train and 291 val SnapUGC items: the shipped setup reaches Spearman 0.068 [-0.058, 0.187], random neighbours -0.013 (`evals/results/retrieval.md`). That is barely above chance, so the report frames examples as shared features, never as proof.

Caveats: set 1 is small and author-written, and the shipped word weight was chosen on it (ADR 0009). Ties are broken by item id, which is random per run, so a re-run can move a query by one rank.

## Hook Surgeon (M9)

`make eval-surgeon` perceives the synthetic fixtures, measures the noise margin, then runs the full search on the slow start and strong start videos (spec F2 acceptance). Results: `evals/results/surgeon.md`.

**What "proven" means.** Every variant and the original are rendered the same way (360p proxies, cut to the same length, `min(15 s, duration minus 2.5 s)`), so a shorter video cannot win through the duration feature. Each of the 5 ensemble members scores both; the gain's lower bound is the smallest member gain minus the noise margin. An edit is recommended only when that lower bound is above zero and the variant is not out of distribution. The spec asked for ensemble spread plus calibrated residuals; the conformal residual (plus or minus 37 rank points) describes how far a score can sit from a video's true rank, not how two renders of the same video differ, so it would block every edit. The paired, same-length comparison removes that shared error, and the null-edit margin measures what is left (ADR 0012).

**Noise margin.** Null edits that change nothing a viewer would notice (dropping the first 1 or 2 frames) moved a single member by up to 3.747 rank points; the margin is that, rounded up: 3.8. It was measured on 2 fixtures and 4 null edits only, so it is a floor, not a tight bound; re-measure after any model change (the setting is `HOOKLAB_SURGEON_NOISE_MARGIN`).

**Acceptance (2026-12-12, `tier1-20261211-dc7407ac` stacked on Tier 0):** slow start: "Cold open + Hook line on screen" proven, predicted 46.2 to 63.9, lower bound +9.95; strong start (66.9): no recommendation; no variant's lower bound was above zero (best: punch-in, -3.72), and all three were out of distribution. Several of the largest predicted gains on slow start ("Trim the dead start + Cold open", +27.8) were not recommended because the variant was out of distribution: the guard did its job.

**Goodhart guard.** The model can be gamed: an edit can move the features the model reads without holding a single extra viewer. Today's guards:

* at most 2 edits per variant, from a fixed list of 6 FFmpeg edits; the LLM never picks pixels or scores;
* the same-length paired comparison, the all-members rule and the null-edit margin;
* out of distribution variants are never recommended, however high they score;
* the UI says "predicted, not guaranteed" and shows the lower bound next to every gain.

What is **not** validated yet: that model-approved edits also win with people (Arena, F7) and on real posts (Ledger, F6). Until those land (M12), a proven edit means "the model predicts it", nothing more. The fixture results above are on synthetic videos, so they show the machinery works, not that the edits help real creators. TBD (run the Arena and Ledger evals after M12).
