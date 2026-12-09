# Hook Lab

**Know whether your first 5 seconds will hold viewers, before you post.**

Hook Lab predicts the share of viewers who keep watching a Reel or YouTube Short past the first 5 seconds, shows where in those seconds they are likely to drop and why, and recommends only the edits its model has re-scored and verified. Built Hinglish first, for Indian creators, small agencies and D2C brands.

> **Status:** early build. M0 (scaffold) and M2 (perception) are in progress; there is no trained model yet. The live checklist is in [PLAN.md](PLAN.md).

Demo GIF: coming with the web app (M5). Live demo: coming with the deployment (M14).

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
uv run hooklab perceive path/to/video.mp4   # timeline of a video (M2)
```

`make help` lists every target. Targets for milestones that are not built yet exit with an error that names the milestone.

## Repository layout

```text
apps/api            FastAPI service            apps/worker      Postgres queue workers (M4)
apps/scorer         model inference (M6)       apps/mcp_server  MCP server (M8)
apps/web            Next.js app (M5)           packages/hooklab_core  shared library and CLI
ml/                 data, training, eval (M3)  evals/           red team, scenarios, results
infra/              Dockerfiles, Bicep, SQL    docs/            spec, ADRs, cards, research
```

## Limitations (honest, and updated as the build moves)

* No model has been trained yet, so there is no Hook Score yet.
* The training data (SnapUGC) is mostly non-Indian content; how well predictions transfer to Indian creators is unmeasured until the Prediction Ledger (M12) has real channel data.
* Predictions describe what tends to hold viewers on average. They are predicted, not guaranteed.
