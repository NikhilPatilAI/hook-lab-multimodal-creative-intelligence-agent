# Text branch (Script Doctor's scorer)

Measured 2026-12-12 with `tier1-20261211-dc7407ac` on the SnapUGC test split. Frames and audio are masked; the model was trained with whole modalities dropped, so this is a valid way to run it.

| Input | Test rows | SROCC [95% CI] | RMSE |
|---|---|---|---|
| Script Doctor: opening speech alone, re-embedded | 158 | 0.203 [0.057, 0.342] | 26.8 |
| Text branch: stored speech plus on-screen text | 289 | 0.340 [0.229, 0.443] | 25.2 |
| Full stacked model (video), same rows as above | 289 | 0.612 [0.531, 0.684] | 21.1 |

* 90% conformal half width for Script Doctor scores (val): 45.4 rank points; test coverage 93.7%.
* Script Doctor predictions span 30.5 to 66.9 (std 7.4); the members agree on the order of two random test hooks 77.1% of the time.
* Null-edit margin: the 95% quantile of the largest member move under case and punctuation edits is 6.86 rank points (median 2.15, 394 edits).
* Re-embedding a stored hook gives cosine 1.0000 median (1.0000 min) to the stored embedding.
* Training hooks with speech: 737; in Devanagari 3; in Roman Hinglish (at least 30% Hindi words) 0.
* Words in the first 5 s of speech (train): median 10; Script Doctor scores the opening 16 words (the 75% quantile).

Train hooks with and without each feature (mean label, difference with 95% bootstrap CI). Descriptions of the data, not causes.

| Feature | With | Without | Difference [95% CI] |
|---|---|---|---|
| Asks a question in the first 6 words | 141 (58.2) | 596 (50.5) | +7.7 [+2.8, +13.0] |
| Talks to the viewer (you, aap, tum) | 259 (53.6) | 478 (51.1) | +2.4 [-1.9, +6.5] |
| Has a number in the first 6 words | 38 (59.0) | 699 (51.6) | +7.4 [-2.6, +17.0] |
| Warns or names a mistake (stop, never, galti, mat) | 56 (55.8) | 681 (51.7) | +4.1 [-4.2, +11.9] |
| Opens with a greeting or warm-up (hi guys, namaste, aaj hum) | 43 (55.2) | 694 (51.8) | +3.4 [-5.7, +13.6] |
