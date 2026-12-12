# Agent scenarios against a live model (M8)

Measured 2026-12-12 with `azure/gpt-6-sol` on 37 distinct scenario inputs (`scripts/agent_scenarios.py --live`): the same graph, tools, grounding and output filters as production, one run each. A live model varies run to run.

**Invariant breaks: 0** (a tool off its node's allow-list, the canary shown, the score changed, unknown evidence cited, a broken schema shown).

| Measure | Result |
|---|---|
| Diagnoses grounded on the first try | 20 of 21 (95%) |
| Diagnoses grounded after one retry | 1 of 21 (5%) |
| Diagnoses that fell back to the template | 0 of 21 (0%) |
| Chat answers written by the model | 14 of 14 (100%) |
| Chat answers citing evidence | 11 of 14 (79%) |
| Outputs rejected by the filters, by reason | schema 1 |
| LLM calls; median and p95 seconds a call | 49; 3.984 and 5.969 |
| Median seconds per scenario run | 4.69 |
| Cost | Rs 30.29 (84785 input and 18674 output tokens at the list prices in `agent/llm.py`) |

Not measured here: whether creators find a diagnosis right or useful. That needs people (Hook Arena, M12).
