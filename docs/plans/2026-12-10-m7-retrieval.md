# M7 plan: retrieval

* Spec: `docs/BUILD_PROMPT.md`, F1 ("3 similar high-retention examples from the library with a short, evidence-based why it worked"), the pipeline line (retrieval stage), the agent tool `search_hook_library`, and the M7 line in section 16.
* DoD: every report shows 3 grounded examples, and the retrieval eval is in `docs/EVALS.md`.
* Honest scope: the reference library is SnapUGC with its retention labels, which is blocked on the terms (M3). This milestone builds the whole path, proves it on a library loaded inside a rolled-back transaction, and ships the product with an empty library that says so. "3 examples on every report" and the outcome half of the eval stay `TODO(blocked: M3)`. Synthetic items never enter the library users see.

## Decisions

* **Embedder:** `intfloat/multilingual-e5-small` (MIT, 384 dimensions, which matches the existing `vector(384)` column), the official ONNX export at a pinned commit, run with onnxruntime and `tokenizers` on CPU. `query: ` and `passage: ` prefixes, mean pooling, L2 normalised. No torch. A new `retrieval` extra holds onnxruntime, tokenizers and huggingface-hub; the API, worker and MCP server install it. If the model cannot load (downloads off, no cache), retrieval falls back to full-text search and says so, and the semantic cache stays exact-match only.
* **Library table** `hook_library` (migration 0004), global and read-only to users: source, source id, split, label (share past 5 s), label percentile, hook text (first 5 s of speech and on-screen text: untrusted data), language, a feature summary (JSONB, only what the licence allows), the embedding, and a generated `tsvector` with the `simple` configuration (no stemming, so Hinglish and Devanagari are not mangled). HNSW index with cosine ops, GIN index on the tsvector.
* **Search:** dense top 50 through HNSW and sparse top 50 through `ts_rank_cd`, each pre-filtered to the train split and to label percentile at or above `library_min_percentile` (default 60), fused with reciprocal rank fusion (k = 60). Sparse queries are built in code from word tokens only (letters, digits, Devanagari marks) joined with OR, so user text cannot inject tsquery syntax. Functions take a `Connection`, so evals and tests run inside a transaction that is rolled back.
* **Report:** `report-2` adds `examples`: status `ok` or `unavailable` with a reason, and up to 3 items with the item's id, hook text, percentile band, how it matched (meaning, words, both) and "why it worked" lines written by code from the item's feature summary (for example, speech starts at 0.3 s, a cut in the first second). Old `report-1` payloads still load (the field has a default). A video with no speech or text in its first 5 s gets `unavailable`: visual similarity needs Tier 1 (M3).
* **Agent:** `search_hook_library` becomes real (the gateway already datamarks tool results; the red team's poisoned-library cases keep running). The LLM still cites only report evidence; library items are shown by code.
* **Semantic cache fix (found while planning):** the vector lookup filters by workspace, task and tier but not by report, so turning it on would hand one report's answer to another report in the same workspace. Add a `context_hash` (hash of every message but the last) to `llm_cache` and require it to match. Then wire the E5 embedder in.

## Eval (`scripts/eval_retrieval.py`, `make eval-retrieval`)

1. **Outcome (the spec's question):** for each validation item, search the train library and compare the query's label with the mean label of its neighbours: Spearman with a 1,000 sample bootstrap CI, for dense, sparse, fused and a random baseline. Writes `TBD (needs the M3 library)` until the library has labelled validation items. The maths is unit tested on synthetic labels.
2. **Mechanics (runs now):** a committed, author-written set of short hooks in English, Hinglish and Hindi, each with a query in another language or script (`evals/retrieval/known_items.json`). Recall@3 and MRR for dense, sparse and fused, measured through the real Postgres path in a rolled-back transaction. Labelled as synthetic: it shows whether cross-language matching works, not whether neighbours share outcomes.

Results go to `evals/results/retrieval.{json,md}` and a new `docs/EVALS.md`.

## Order

Embedder (tests with a fake model, plus one integration test with the real one), RRF and token query (unit), migration and search (integration), report examples and worker wiring, agent tool, cache fix and embedder wiring, ingest CLI (`hooklab library ingest`), web examples card, eval, docs, commit.

## Outcome (2026-12-10)

* Built as planned, plus one change the eval forced: at equal weight the word ranking cut cross-language Recall@3 from 72.9% to 45.8%, so it ships at weight 0.1 with words of 3 or more characters (75.0%), and Devanagari queries get a second, romanized embedding ranking (multilingual-e5-small does not bridge Devanagari and romanized Hinglish by itself). ADR 0009.
* Found and fixed: the semantic cache would have reused one report's answer for a similar question about another report.
* Blocked on M3: the library contents, "3 examples on every report" and eval part 2.
