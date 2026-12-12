# Hook types in the hook library

Generated 2026-12-12T17:52:32+00:00 by `make eval-hook-types` from 1596 labelled hooks (splits: train, val; test videos never enter the library). A hook's type comes from fixed word rules on its speech and on-screen text in English, Roman Hinglish and Devanagari (`hooklab_core/hook_types.py`); a hook can have several types or none. Mean Hook Rank of the library: 49.1. Rank points out of 100 with 95% bootstrap intervals (2000 resamples, seed 0); the SnapUGC label is a rank among Spotlight videos (ADR 0010), not a share of viewers.

| Type | Hooks | Mean rank [95% CI] | Difference from the rest [95% CI] | Clear link |
|---|---|---|---|---|
| Opens with a question | 300 | 59.0 [55.8, 62.2] | +12.1 [+8.6, +15.6] | yes |
| Promises a number or a list | 517 | 50.6 [48.2, 53.0] | +2.2 [-0.7, +4.9] | no |
| Talks to the viewer | 453 | 54.2 [51.7, 56.8] | +7.0 [+4.0, +10.1] | yes |
| Starts with a command | 27 | too few hooks | TBD | no |
| Starts a first-person story | 689 | 51.6 [49.5, 53.8] | +4.3 [+1.5, +7.0] | yes |
| Uses a curiosity word | 26 | too few hooks | TBD | no |

How to read it:

* A type is measured only when at least 30 hooks have it and 30 do not.
* Six types are tested at 95% each, so one could cross zero by chance.
* The library is mostly English Spotlight videos with noisy on-screen text, so the Hinglish and Devanagari word rules are barely exercised here.
* Observed, not causal: Hook Surgeon is how a change is proved on your own video.
