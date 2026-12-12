# Tier 2: fine-tuned vision language model

Measured 2026-12-12T16:59:04+00:00 by `ml/eval/tier2.py` on 299 test videos (run `run0`, Qwen/Qwen3-VL-2B-Instruct, Tesla T4).
The label is a rank among Spotlight videos, not a share of viewers (ADR 0010).

| Model | Spearman [95% CI] |
|---|---|
| Tier 2 alone | 0.680 [0.608, 0.742] |
| Served stack, Tier 0 + Tier 1 (same rows) | 0.614 [0.531, 0.687] |
| Tier 0 + Tier 1 + Tier 2 (weight 0.55 on Tier 2, set on val) | 0.697 [0.622, 0.759] |

Paired gain from adding Tier 2: +0.082 [+0.034, +0.128]. Tier 2 helps only if this interval is above zero.
90% interval with Tier 2: plus or minus 34.8 rank points, 92.3% test coverage.
