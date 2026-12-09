# API round trip (M4)

Measured 2026-12-09 on Windows AMD64, CPU only, real engines,
API (uvicorn) and one worker on the same laptop, Postgres 16 in WSL.
Video: `hindi_text.mp4` (386210 bytes).

| Run | Upload accepted s | Report ready s | Cached stages | Score |
|---|---|---|---|---|
| First upload | 0.23 | 41.18 | none | unavailable |
| Re-upload | 0.36 | 2.49 | asr, audio, keyframes, visual | unavailable |

Report ready is measured from the start of the upload to the SSE `done` event.
The score is `unavailable` until M3 trains a model (no number is shown before then).
