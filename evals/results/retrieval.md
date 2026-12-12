# Retrieval eval (M7)

Measured 2026-12-12 on Windows AMD64, CPU only. Model `intfloat/multilingual-e5-small (ONNX, pinned in model_store.py)`.

## 1. Cross-language matching (author-written set)

24 short hooks written for this eval (English, Hinglish, Hindi; not from any real video), each queried in its two other languages or scripts: 48 queries, every hook a distractor for the others. This shows whether a creator's hook finds its match across languages. It does not show that neighbours share outcomes (part 2). The word weight of the shipped row was chosen on this same set (ADR 0009), so treat its numbers as indicative. Ties are broken by item id, which is random per run, so a re-run can move a query by one rank.

| Configuration | Recall@1 | Recall@3 | MRR |
|---|---|---|---|
| words (full-text only) | 18.8% | 25.0% | 0.220 |
| meaning (embedding only) | 58.3% | 68.8% | 0.641 |
| meaning + romanized Hindi | 60.4% | 83.3% | 0.714 |
| hybrid, equal weights (RRF as first specced) | 41.7% | 62.5% | 0.530 |
| hybrid + romanized Hindi, words at weight 0.1 (shipped) | 56.2% | 81.2% | 0.684 |

Shipped configuration, Recall@3 by query and hook language (median search time 27 ms):

| Pair | Queries | Recall@1 | Recall@3 |
|---|---|---|---|
| en query, hindi hook | 6 | 66.7% | 100.0% |
| en query, hinglish hook | 12 | 91.7% | 91.7% |
| hi query, english hook | 6 | 50.0% | 100.0% |
| hi query, hinglish hook | 12 | 50.0% | 100.0% |
| hinglish query, english hook | 6 | 50.0% | 50.0% |
| hinglish query, hindi hook | 6 | 0.0% | 16.7% |

## 2. Does similar by search mean similar by outcome?

291 validation videos, each searched against the train split; Spearman between a video's label and its 3 neighbours' mean label, 95% bootstrap interval (1,000 samples).

| Configuration | Spearman | 95% CI |
|---|---|---|
| words (full-text only) | 0.072 | -0.043 to 0.199 |
| meaning (embedding only) | 0.051 | -0.077 to 0.177 |
| meaning + romanized Hindi | 0.049 | -0.078 to 0.176 |
| hybrid, equal weights (RRF as first specced) | 0.135 | 0.024 to 0.248 |
| hybrid + romanized Hindi, words at weight 0.1 (shipped) | 0.068 | -0.058 to 0.187 |
| random neighbours (baseline) | -0.013 | -0.122 to 0.096 |
