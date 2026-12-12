# Hook Surgeon (spec F2)

Measured 2026-12-12 with `tier1-20261211-dc7407ac+tier0-20261211-94b9b42e` on the synthetic fixtures. Variants and the original are rendered as 360p proxies cut to the same length.

## Noise margin

Largest per-member score change from a null edit: 3.747 rank points; margin used: **3.8**.

| Fixture | Null edit | Largest member change |
|---|---|---|
| hindi_text | too short to compare | |
| short_landscape | too short to compare | |
| slow_start | drop the first 1 frame(s) | 1.972 |
| slow_start | drop the first 2 frame(s) | 1.839 |
| static_slide | too short to compare | |
| strong_start | drop the first 1 frame(s) | 3.747 |
| strong_start | drop the first 2 frame(s) | 2.279 |

## Acceptance

* slow_start has a proven edit: **True**
* strong_start gets no recommendation: **True**

### slow_start (311 s, original 46.2)

| Edits | Score | Gain (mean) | Lower bound | OOD | Proven |
|---|---|---|---|---|---|
| Trim the dead start + Cold open | 74.0 | 27.77 | 20.73 | True | no |
| Cold open + Hook line on screen | 63.9 | 17.65 | 9.95 | False | yes |
| Trim the dead start + Hook line on screen | 63.6 | 17.36 | 9.77 | True | no |
| Cold open | 61.1 | 14.88 | 7.3 | False | yes |
| Cold open + Punch-in zoom | 59.5 | 13.25 | 5.42 | False | yes |
| Trim the dead start | 58.9 | 12.71 | 4.74 | True | no |
| Trim the dead start + Punch-in zoom | 58.9 | 12.7 | 4.46 | True | no |
| Hook line on screen | 50.1 | 3.84 | -1.63 | True | no |
| Punch-in zoom + Hook line on screen | 50.1 | 3.84 | -1.63 | True | no |
| Punch-in zoom | 46.2 | 0.0 | -3.8 | False | no |

### strong_start (138 s, original 66.9)

| Edits | Score | Gain (mean) | Lower bound | OOD | Proven |
|---|---|---|---|---|---|
| Punch-in zoom | 67.5 | 0.58 | -3.72 | True | no |
| Cold open | 58.0 | -8.92 | -16.58 | True | no |
| Cold open + Punch-in zoom | 57.2 | -9.68 | -17.52 | True | no |
