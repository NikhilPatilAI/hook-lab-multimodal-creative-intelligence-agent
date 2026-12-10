# Hook Lab

**Know whether your first 5 seconds will hold viewers, before you post.**

Hook Lab predicts the share of viewers who keep watching a Reel or YouTube Short past the first 5 seconds, shows where in those seconds they are likely to drop and why, and recommends only the edits its model has re-scored and verified. Built Hinglish first, for Indian creators, small agencies and D2C brands.

> **Status:** early build. The scaffold (M0), competitor research (M1), the perception pipeline (M2), the API with its Postgres job queue (M4) and the web app (M5) are done; `make demo` with Docker is still to be run. There is no trained model yet (M3 waits on the training data's licence check), so reports carry no Hook Score yet and say so. The live checklist is in [PLAN.md](PLAN.md).

Live demo: coming with the deployment (M14).

## What makes it different

* **Measurement is separated from generation.** A trained, evaluated model produces every number. LLMs only explain, plan and rewrite, and they can never change a score.
* **Every edit is proven before it is shown.** Hook Surgeon renders each candidate edit, re-scores it, and recommends it only when the lower bound of the predicted gain is above zero.
* **Honest numbers.** Every metric in this README is generated from `evals/results/`. Scores come with 90% conformal intervals and out-of-distribution warnings.

## Results

Generated from `evals/results/` by `make eval`. Nothing is filled in by hand.

| Model | SROCC | PLCC | Cost per video |
| --- | --- | --- | --- |
| Tier 0 (hook features, LightGBM) | TBD (run make eval) | TBD (run make eval) | TBD (run make eval) |
| Tier 1 (embedding fusion) | TBD (run make eval) | TBD (run make eval) | TBD (run make eval) |
| Tier 2 (fine-tuned small VLM) | TBD (run make eval) | TBD (run make eval) | TBD (run make eval) |
| Zero-shot API baseline | TBD (run make eval) | TBD (run make eval) | TBD (run make eval) |

## Quickstart (developers)

Needs [uv](https://docs.astral.sh/uv/), GNU make and ffmpeg on PATH. On Windows, run make from Git Bash.

```bash
make setup                                  # uv workspace and pre-commit hooks
make test                                   # full suite with the coverage floor
uv run hooklab fixtures                     # synthetic test videos (FFmpeg plus offline TTS)
uv run hooklab perceive path/to/video.mp4   # timeline of a video, as JSON
```

The first `perceive` downloads the pinned local models (Whisper small, RapidOCR, YuNet) once into the cache and verifies them; after that it runs offline on a CPU with no API keys. Set `HOOKLAB_ASR_MODEL=tiny` on slow machines.

## Perception (M2)

`hooklab perceive` validates the upload (extension, magic bytes, ffprobe, 3 min and 200 MB caps), normalizes it to a 720p, 30 fps proxy with 16 kHz mono audio, then measures:

* shot cuts and motion over the whole video;
* speech with word timestamps (faster-whisper, Hindi and Urdu merged for Hinglish, a no speech filter and alignment to the waveform; Sarvam is an optional adapter);
* on-screen text with Latin and Devanagari recognizers, its size, contrast and whether it sits under the platform's own buttons;
* face presence only (no recognition, no identity);
* loudness, leading silence and the level ramp.

The result is a `timeline.json` with ten 0.5 s windows over the first 5 s, dead moments flagged, and evidence chips with stable IDs that later explanations must cite. Schema: [docs/schemas/timeline.schema.json](docs/schemas/timeline.schema.json) (`uv run hooklab schema --write`). Stages that need a missing engine are marked degraded or skipped, never silently faked. Stage wall times: [evals/results/perception_timings.md](evals/results/perception_timings.md). OCR engine choice: [ADR 0003](docs/adr/0003-ocr-engine.md), from [evals/results/ocr_benchmark.md](evals/results/ocr_benchmark.md).

## API and worker (M4)

Upload a video over HTTP, follow each stage live over Server-Sent Events, and read the report. Postgres is the job queue, the stage cache and the report store; a worker claims jobs with `SKIP LOCKED`, retries with backoff, and any worker requeues a job whose worker died. Re-uploading the same file reuses every cached stage.

```bash
export HOOKLAB_DATABASE_URL=postgresql://hooklab:hooklab-dev-only@127.0.0.1:5432/hooklab
make dev        # API on http://127.0.0.1:8000 (docs at /docs); migrates on start
make worker     # in a second terminal
uv run python scripts/api_roundtrip.py tests/fixtures/generated/hindi_text.mp4
```

Measured on a CPU laptop with the real engines: [evals/results/api_roundtrip.md](evals/results/api_roundtrip.md). Design and failure handling: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [ADR 0006](docs/adr/0006-postgres-queue-and-report-store.md).

## Web app (M5)

Sign up, drop a Reel or Short, watch each analysis stage finish live, then open a report: the video with captions, a half-second timeline of the first 5 s you can tap to jump, the safe area for text, and every finding with its timestamp. `/science` shows only numbers read from `evals/results/`. Shape and session handling: [ADR 0007](docs/adr/0007-web-app.md); details in [apps/web/README.md](apps/web/README.md).

```bash
make web-install     # once
make dev             # API, as above, with HOOKLAB_DATABASE_URL set
make worker          # second terminal
make web             # third terminal: http://127.0.0.1:3000
make e2e             # Playwright smoke test against the running stack
```

`make demo` (everything in Docker Compose on a fresh machine) is not run yet: the dev laptop has no Docker.

`make help` lists every target. Targets for milestones that are not built yet exit with an error that names the milestone.

## Repository layout

```text
apps/api            FastAPI service            apps/worker      Postgres queue workers
apps/scorer         model inference (M6)       apps/mcp_server  MCP server (M8)
apps/web            Next.js web app                  packages/hooklab_core  shared library and CLI
ml/                 data, training, eval (M3)  evals/           red team, scenarios, results
infra/              Dockerfiles, Bicep, SQL    docs/            spec, ADRs, cards, research
```

## Limitations (honest, and updated as the build moves)

* No model has been trained yet, so there is no Hook Score yet: reports show `score.status: unavailable` with the reason, never a placeholder number.
* Sign in is email and password only; rate limits, quotas and OAuth come in M11 and M13.
* The training data (SnapUGC) is mostly non-Indian content; how well predictions transfer to Indian creators is unmeasured until the Prediction Ledger (M12) has real channel data.
* Predictions describe what tends to hold viewers on average. They are predicted, not guaranteed.
