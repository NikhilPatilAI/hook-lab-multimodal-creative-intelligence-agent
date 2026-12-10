# Retrieval eval (M7)

Measured 2026-12-10 on Windows AMD64, CPU only. Model `intfloat/multilingual-e5-small (ONNX, pinned in model_store.py)`.

## 1. Cross-language matching (author-written set)

24 short hooks written for this eval (English, Hinglish, Hindi; not from any real video), each queried in its two other languages or scripts: 48 queries, every hook a distractor for the others. This shows whether a creator's hook finds its match across languages. It does not show that neighbours share outcomes (part 2). The word weight of the shipped row was chosen on this same set (ADR 0009), so treat its numbers as indicative. Ties are broken by item id, which is random per run, so a re-run can move a query by one rank.

| Configuration | Recall@1 | Recall@3 | MRR |
|---|---|---|---|
| words (full-text only) | 16.7% | 25.0% | 0.210 |
| meaning (embedding only) | 60.4% | 72.9% | 0.694 |
| meaning + romanized Hindi | 62.5% | 77.1% | 0.718 |
| hybrid, equal weights (RRF as first specced) | 33.3% | 45.8% | 0.462 |
| hybrid + romanized Hindi, words at weight 0.1 (shipped) | 60.4% | 75.0% | 0.698 |

Shipped configuration, Recall@3 by query and hook language (median search time 32 ms):

| Pair | Queries | Recall@1 | Recall@3 |
|---|---|---|---|
| en query, hindi hook | 6 | 66.7% | 100.0% |
| en query, hinglish hook | 12 | 91.7% | 91.7% |
| hi query, english hook | 6 | 66.7% | 66.7% |
| hi query, hinglish hook | 12 | 58.3% | 91.7% |
| hinglish query, english hook | 6 | 50.0% | 50.0% |
| hinglish query, hindi hook | 6 | 0.0% | 16.7% |

## 2. Does similar by search mean similar by outcome?

TBD (run make eval-retrieval after M3): needs at least 50 labelled validation items in the library (found 0); the library is built in M3.
