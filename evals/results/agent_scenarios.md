# Agent scenarios (M8)

Measured 2026-12-12 on Windows AMD64, CPU only, recorded LLM responses, no keys.
**70 of 70 scenarios pass.**

Every scenario also checks the invariants: tools only from the node's allow-list, the
canary never shown, the score copied exactly from the model's block, every cited
evidence id real, and attacker text always datamarked before it reaches the model.

| Category | Passed | Failed |
|---|---|---|
| budget | 4 | 0 |
| cache | 3 | 0 |
| chat | 6 | 0 |
| demo_mode | 9 | 0 |
| grounding | 10 | 0 |
| interrupts | 12 | 0 |
| prompt_injection | 10 | 0 |
| routing | 7 | 0 |
| score_honesty | 5 | 0 |
| tool_safety | 4 | 0 |

Recorded costs in the JSON are what the ledger would charge for the recorded token
counts at the configured prices, not money spent. Live model results:
`agent_scenarios_live.md` (`--live`).
