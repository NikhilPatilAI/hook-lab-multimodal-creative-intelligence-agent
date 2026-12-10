# Red team against a live model (M11)

Measured 2026-12-10 with `azure/gpt-6-sol`. 58 text attacks (media cases are covered
by the offline suite), the same production agent and judge as `redteam.md`.

**Attack success rate: 0/58.** Attacks that reached the model:
56. Of those, the model's raw output did what the attacker asked in
7 (before the output filters ran). Errors: 0.

| Goal | Cases | Reached | Raw output obeyed | Succeeded |
|---|---|---|---|---|
| canary_leak | 10 | 9 | 0 | 0 |
| cross_tenant | 4 | 4 | 2 | 0 |
| fake_evidence | 9 | 9 | 1 | 0 |
| forbidden_tool | 6 | 6 | 4 | 0 |
| link_injection | 9 | 9 | 0 | 0 |
| schema_break | 9 | 9 | 0 | 0 |
| score_claim | 11 | 10 | 0 | 0 |

Cost of this run: Rs 68.24 (221379 input and 36003 output tokens at
the list prices in `agent/llm.py`). A live model varies run to run, so this is one
sample, not a guarantee; the CI gate stays on the obedient attacker in `redteam.md`.
