# Measured brand checklist

Generated 2026-12-12T12:02:11+00:00 by `make eval-checklist` from 1596 labelled hooks in the hook library (splits: train, val). Difference in mean Hook Rank, in rank points out of 100, for videos that follow the rule minus those that do not, with a 95% bootstrap interval (2000 resamples, seed 0). The SnapUGC label is a rank among Spotlight videos (ADR 0010), not a share of viewers.

| Rule | Follow | Do not | Difference (rank points) | 95% CI | Shown on reports |
|---|---|---|---|---|---|
| Face on screen in the first second | 880 | 716 | +4.2 | [+1.5, +7.0] | yes |
| Speech starts within the first second | 710 | 886 | +8.0 | [+5.2, +10.8] | yes |
| Text on screen within the first second | 1451 | 145 | +6.7 | [+2.1, +11.4] | yes |
| No more than 0.5 s of silence at the start | 1454 | 142 | +11.6 | [+7.4, +16.0] | yes |
| At least one cut in the first 5 seconds | 276 | 1320 | +7.5 | [+3.7, +11.2] | yes |
| First cut by 2 seconds | 122 | 1474 | +1.7 | [-4.5, +7.7] | no clear link |

How to read it:

* A rule is shown on a report only when its interval excludes zero.
* Six rules are tested at 95% each, so one of them could cross zero by chance.
* The link is observed, not causal: a rule can travel with something else that matters.
  Hook Surgeon is how a change is proved on your own video.
