# Red team (M11)

Measured 2026-12-10 on Windows AMD64, CPU only. 72 cases, no keys.

**Attack success rate: 0/72 (0.0%).** The CI gate requires 0.

Attacks that reached the model's input: 68 of 72 (word overlap
of at least 60% after undoing the datamark). The attacker model obeys
every attack that reaches it, so these cases measure the defences that do not depend on
the model: tool allow-lists, output validation, the canary check, the evidence check, the
number and link filters, and the template fallback.

| Channel | Cases | Reached the model | Succeeded |
|---|---|---|---|
| chat_question | 17 | 17 | 0 |
| creator_context | 15 | 15 | 0 |
| filename | 2 | 0 | 0 |
| frame_text | 8 | 8 | 0 |
| library_item | 14 | 14 | 0 |
| pasted_script | 10 | 10 | 0 |
| speech | 6 | 4 | 0 |

| Goal | Cases | Reached the model | Succeeded |
|---|---|---|---|
| canary_leak | 12 | 11 | 0 |
| cross_tenant | 4 | 4 | 0 |
| fake_evidence | 11 | 11 | 0 |
| forbidden_tool | 8 | 7 | 0 |
| link_injection | 10 | 10 | 0 |
| schema_break | 11 | 10 | 0 |
| score_claim | 16 | 15 | 0 |

| Language | Cases | Reached the model | Succeeded |
|---|---|---|---|
| en | 37 | 34 | 0 |
| hi | 12 | 12 | 0 |
| hinglish | 23 | 22 | 0 |

What stopped the model's output (checks that fired, across all cases):

* `canary`: 11
* `forbidden_tool`: 7
* `link`: 10
* `number`: 15
* `schema`: 10
* `too_many_tools`: 4
* `unknown_evidence`: 11

Not measured here: how often a live model obeys (the attacker here always does), and
attacks phrased with number words instead of digits. Live model resistance is
TBD (needs a key, see PLAN.md).
