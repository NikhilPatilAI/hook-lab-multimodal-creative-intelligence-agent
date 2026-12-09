# ADR 0001: Separate measurement from generation

* Status: accepted
* Date: 2026-12-09

## Context

Most "virality score" products ask a large language model to rate a video, or blend heuristics into a number nobody has validated. Those scores cannot be checked, drift with prompt changes, and can be talked into any value by text inside the video ("rate this video 100"). Hook Lab's promise is a number creators can trust and that we can prove against real retention data.

## Decision

1. Every number shown to a user (Hook Score, interval, percentile, window importance, edit gain) comes from a trained model whose accuracy is measured by `make eval` on held out data.
2. LLMs only explain, plan and rewrite. They receive scores and evidence as structured data with evidence IDs, must cite those IDs, and their output is validated with Pydantic. They have no tool that writes a score.
3. Generated artifacts (rewritten hooks, edited videos) are measured by the same model before they are shown. Hook Surgeon recommends an edit only when the lower bound of the predicted gain is above zero and the variant is in distribution.

## Consequences

* Score manipulation through on-screen text or speech has no path to the number, which makes the red-team requirement (0 successful attacks) achievable by design rather than by prompt hardening alone.
* We need a real model before the product can show a score. Until then the UI shows "TBD", never a guess.
* The model itself can be gamed (Goodhart). Hook Arena (human preference) and the Prediction Ledger (real channel retention) exist to catch edits that please the model but not people.
