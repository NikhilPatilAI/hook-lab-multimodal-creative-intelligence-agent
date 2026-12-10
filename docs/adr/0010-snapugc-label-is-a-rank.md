# ADR 0010: the SnapUGC label is a rank, so the score is a rank

Date: 2026-12-11. Status: accepted (UI copy change pending, see Consequences).

## Context

The spec promises "the share of viewers who keep watching past 5 seconds". The only labelled data
Hook Lab has is SnapUGC. In the paper, ECR is that probability. In the released CSV it is
rank-normalised: the 106,192 values are uniform over 0..1. The raw probabilities are not
published, so no model trained on this file can output a share of viewers. Presenting its output
as "62% of viewers keep watching" would be a number the data never measured.

## Decision

* Train on ECR x 100 and call the output what it is: **a rank among Spotlight videos**, for example "ranks above 62% of the Spotlight videos we trained on".
* Metrics follow the label: SROCC (headline), KRCC, PLCC and RMSE on the rank scale, with bootstrap intervals. The conformal interval is in rank points.
* `ScoreResult.hold_rate_5s` must not carry this number. The scorer reports it as a percentile with its interval, and the field is renamed or the UI relabelled before Tier 0 ships in reports.

## Consequences

* README, `/science`, the score card and the agent prompts say "rank", never "% of viewers", for SnapUGC models.
* A true hold-rate model needs raw retention: the Ledger (creators' own YouTube Analytics, spec F6) is the path, and own-channel validation reports Spearman on it.
* Comparisons to published SnapUGC results are fair only on the same rank label and protocol; ours uses a 2,010-clip surviving subset and a hash split, not the official test set.
