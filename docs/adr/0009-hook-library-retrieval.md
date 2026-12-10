# ADR 0009: Hook library retrieval, the embedder and the fusion weight

* Status: accepted
* Date: 2026-12-10

## Context

The spec asks for pgvector HNSW plus Postgres full-text search, fused with reciprocal rank fusion, over a library of high-retention videos, and an offline eval of whether similar by search means similar by outcome. Facts on the ground:

* The library is SnapUGC with its labels, which waits on the terms (M3). There is no library yet.
* The existing `vector(384)` column fixes the embedding size, and the product must run on a CPU with no keys.
* Measured on the author-written cross-language set (`evals/results/retrieval.md`, 24 hooks, 48 queries in another language or script): with the full-text and embedding rankings fused at equal weight, Recall@3 fell from 72.9% (embedding only) to 45.8%. Across languages the word ranking mostly matches filler words ("ye", "ka", "the"), and RRF trusts it as much as meaning.
* multilingual-e5-small does not match Devanagari Hindi to romanized Hinglish on its own: a Hindi query scored 0.806 against its Hinglish twin and 0.810 against an unrelated Hinglish line (`tests/core/retrieval/test_e5_model.py`). The romanized query matched correctly.

## Decision

* **Embedder:** `intfloat/multilingual-e5-small`, official ONNX export at a pinned commit, run with onnxruntime and `tokenizers` (no torch), loaded lazily, so a service that never embeds never pays about 500 MB of memory. Without it, search falls back to full-text only and says so (`mode: words`).
* **Rankings fused with RRF (k = 60):** the embedding ranking of the query; a second embedding ranking of its romanized form when it contains Devanagari; and the full-text ranking at **weight 0.1** over words of 3 or more characters. The word ranking stays as a tiebreaker for exact names and places, and as the whole search when the embedder is missing.
* **The weight was chosen on the same 48 queries it is reported on** (sweep: 1.0, 0.5, 0.25, 0.1, with and without the short-word filter). The set is small and author-written, so the shipped row's numbers are indicative, and the outcome eval on SnapUGC validation videos decides the final setting in M3.
* **Library:** one global, read-only table (`hook_library`), train split only for examples, filtered to `library_min_percentile` (60 by default). Its text comes from other people's videos and is treated as untrusted data. Synthetic items never enter it: evals and tests load items inside a transaction that is rolled back.
* **Semantic cache:** hits now also require the hash of everything before the question to match. Before this, a similar question about another report in the same workspace would have reused the first report's answer.

## Consequences

* Cross-language matching works where it matters most for Indian creators against a mostly English library: English to Hinglish 91.7% Recall@3, Hindi to Hinglish 91.7% with the romanized ranking.
* Weak spot, measured: a romanized Hinglish query against a Devanagari hook (16.7% Recall@3 on 6 queries). Romanizing library text at ingest would close it; it waits until the library has Hindi items worth the work.
* Every report carries an `examples` block (`report-2`). Until M3 loads the library it says the library is empty, and the "3 examples on every report" half of the DoD stays blocked.
