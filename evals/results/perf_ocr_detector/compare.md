Measured on Linux x86_64, 2 logical CPUs, CPU only, ASR model `small`, 2 runs before and 2 after, median per fixture.

| Fixture | keyframes before | keyframes after | ASR before | ASR after | Total before | Total after |
|---|---|---|---|---|---|---|
| slow_start | 18.03 | 10.71 | 18.62 | 14.08 | 21.11 | 16.57 |
| strong_start | 25.70 | 18.51 | 20.14 | 19.23 | 28.09 | 21.57 |
| static_slide | 1.62 | 1.40 | skipped | skipped | 2.65 | 2.41 |
| hindi_text | 21.30 | 14.20 | 17.36 | 15.81 | 23.82 | 18.40 |
| short_landscape | 19.94 | 11.64 | 19.68 | 14.24 | 21.39 | 15.59 |

Median total per fixture: 21.39 s before, 16.57 s after.
