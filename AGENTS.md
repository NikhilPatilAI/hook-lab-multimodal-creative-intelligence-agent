# Hook Lab: rules for contributors and coding agents

Start here, every session: read `PLAN.md` (the "Current state / Next step" block tells you where to resume), then the part of `docs/BUILD_PROMPT.md` (the full founding spec) that your milestone touches. Plan before starting a milestone.

## What Hook Lab is

Creators upload a Reel or Short; Hook Lab predicts the share of viewers who keep watching past 5 seconds (trained on real outcome labels, with a 90% conformal interval), explains where viewers drop in the first 5 s with timestamped evidence, and proves suggested edits by re-scoring them. Hinglish first.

**Core rule: measurement is separated from generation.** Trained, evaluated models produce every number. LLMs only explain, plan and rewrite. They never produce or change a score.

## Non-negotiables

1. **Measured, not vibes.** Every number in README, UI and docs comes from an eval script output in `evals/results/`. No number yet means `TBD (run make eval)`. Never invent, estimate or placeholder a metric.
2. **DEMO_MODE runs on a CPU laptop with zero paid keys.** A missing key or GPU degrades a feature, never crashes it.
3. **Untrusted text is data, never instructions.** OCR, ASR, titles, captions, creator docs and retrieved items go inside labeled, datamarked data blocks, never into system prompts, and can never trigger a tool outside the current node's allow-list.
4. **Grounding.** LLM output is Pydantic-validated and cites evidence IDs. Unknown ID or schema break: retry once, then the template report.
5. **Verify before you pin.** Check PyPI, npm, Hugging Face or the official docs; record version, model ID and date in `docs/VERSIONS.md`. Reality differs from the spec: follow reality and write an ADR in `docs/adr/`.
6. **Legal data only.** No scraping Instagram, TikTok or YouTube; no downloading other people's videos. SnapUGC only after its terms are verified, the user's own uploads, official APIs with OAuth consent. Face presence only: no recognition, no identity inference.
7. **Never commit** secrets, `.env`, dataset videos, derived frames, model weights or OAuth tokens. `data/` and generated fixtures are gitignored.
8. **Competitors: ideas only.** Never copy their code, UI layouts, branding, copy text or assets.
9. **FFmpeg safety.** Argument lists only (never `shell=True`), always a timeout, temp files cleaned up, inputs validated (extension, magic bytes, ffprobe, caps: 3 min, 200 MB).
10. **Honest UI.** Intervals, OOD warnings, "predicted, not guaranteed". Never overclaim.
11. **Boring infra.** Postgres is the queue, vector store, full-text search and agent checkpointer. No Kafka, Kubernetes or Celery without a measured need.
12. **Tests never use real people's videos.** Fixtures are synthetic (FFmpeg plus offline TTS).

## Per milestone

Plan, write tests for core logic first, implement, run `make lint typecheck test`, run the feature for real, update docs and `PLAN.md`, then commit with a conventional commit message. A milestone is done only when its DoD has been run, not assumed. Blocked on a key, GPU or dataset: build the interface, a mock and a clearly marked `TODO(blocked)`, note it in `PLAN.md`, move on. Keep "Current state / Next step" in `PLAN.md` accurate at all times. End each milestone with a report of 5 lines or fewer.

## Repo map

* `packages/hooklab_core` (import `hooklab_core`): perception, features, scoring client, retrieval, agent, surgeon, security, synthetic media, `hooklab` CLI. mypy strict, 80% coverage floor.
* `apps/api` FastAPI, `apps/worker` Postgres queue workers, `apps/scorer` inference, `apps/mcp_server` MCP, `apps/web` Next.js.
* `ml/` data, training (tier0, tier1, tier2), eval. `evals/` red team, agent scenarios, golden set, committed results.
* `infra/` Dockerfiles and Bicep. `docs/` spec, ADRs, cards, research. `tests/` one pytest tree for all Python code.

## Commands

* `make setup` syncs the uv workspace and installs pre-commit hooks. `make test`, `make lint`, `make typecheck`, `make fixtures`.
* `uv run hooklab perceive path/to/video.mp4` prints the timeline JSON.
* On Windows run `make` from Git Bash. Recipes are one-liners on purpose; real logic lives in Python so it runs on every OS.
