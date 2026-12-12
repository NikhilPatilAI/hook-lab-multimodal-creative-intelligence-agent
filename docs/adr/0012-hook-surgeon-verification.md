# ADR 0012: Hook Surgeon's verification rule

Date: 2026-12-12. Status: accepted.

## Context

Spec F2 says: recommend an edit only if the predicted gain's lower bound is above zero, using ensemble spread plus calibrated residuals, and the variant is not out of distribution. Two facts about the served model shape how that rule can be met:

* The Tier 1 plus Tier 0 stack has a 90% conformal interval of plus or minus 37.3 rank points. That interval is about one video against its true rank. Used as the error of a difference between two renders of the same video, it would block every edit ever proposed.
* Tier 0 reads `duration_s`. An edit that shortens the video (trim, speed up) would change the score through length alone, which is not what a creator wants measured.

## Decision

* **Paired, same-length comparison.** The original and every variant are rendered by the same code path (360p proxy, libx264 crf 28) and cut to the same length, `min(15 s, duration minus 2.5 s)`, where 2.5 s is the most any edit set can remove. A video shorter than 7.5 s is not searched. Most of the model's error is shared by two renders of one video and cancels in the difference.
* **All members must agree.** Each of the 5 Tier 1 members, stacked with Tier 0 at the served weight, scores both renders. The gain is reported as the mean member gain with a range; the lower bound is the smallest member gain minus the noise margin. This is the ensemble spread part of the spec.
* **A measured noise margin replaces the calibrated residual.** `ml/eval/surgeon.py` scores null edits (dropping the first 1 or 2 frames, which no viewer notices) and takes the largest single-member change, rounded up to 0.1: 3.8 points on 2026-12-12 (`evals/results/surgeon.json`). It is a setting (`HOOKLAB_SURGEON_NOISE_MARGIN`) and must be measured again after any model change.
* **Out of distribution variants are never recommended**, whatever they score.
* **Search:** beam search over single edits and pairs (width 3, depth 2), canonical edit order, failed renders not extended. At most 2 edits per variant (Goodhart cap).
* **Rendering is a worker job**, never part of an agent or API request. The agent's `render_variant` and `rescore_variant` tools read a finished run; they do not render or score, and their answers are never replayed from the audit cache, because a run can be repeated.
* **Export** renders the chosen variant again from the original upload at full quality (crf 20), not from the proxy.

## Consequences

* On the synthetic fixtures the rule recommends an edit for the slow start and nothing for the strong start (spec F2 acceptance).
* The margin rests on 4 null edits over 2 fixtures; it is a floor. Real uploads may be noisier, and a wider set of null edits (re-encodes, 1 px crops) would give a sturdier number.
* "Proven" means the model predicts a gain. Whether people agree is for the Arena and Ledger (M12) to show; until then the UI and docs say "predicted, not guaranteed".
