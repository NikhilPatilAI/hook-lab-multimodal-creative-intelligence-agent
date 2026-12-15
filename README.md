# Hook Lab Multimodal Creative Intelligence Agent

**Know whether your first 5 seconds will hold viewers, before you post.**

Hook Lab predicts how well a Reel or YouTube Short holds viewers past the first 5 seconds (today as a rank against 2,010 Snapchat Spotlight videos, because that dataset publishes ranks, not raw retention: ADR 0010), shows where in those seconds they are likely to drop and why, and recommends only the edits its model has re-scored and verified. Built Hinglish first, for Indian creators, small agencies and D2C brands.

> **Status:** feature complete and not deployed. Done: scaffold (M0), competitor research (M1), perception (M2), Tier 0 and Tier 1 models (M3), API and Postgres queue (M4), web app (M5), similar examples (M7), agent and MCP server (M8), Hook Surgeon (M9), Script Doctor and Creator Voice (M10), red team (M11), plans, sharing and data controls (M13), Prediction Ledger and Hook Arena (M12). Tier 2, a fine-tuned small vision language model (M6), is trained on Kaggle GPUs and judged in `evals/results/tier2.md`. The deployment (M14) is written and compiles; it goes live only when the owner approves the spend. Every report is scored by Tier 0 and Tier 1 stacked, as a Hook Rank with a 90% interval. The live LLM is Azure gpt-6-sol when its key is set; without it, agent answers are written by code from the measured evidence and say so. The live checklist is in [PLAN.md](PLAN.md).

Live demo: not deployed yet. The Azure deployment is written and compiles (M14, [docs/DEPLOY.md](docs/DEPLOY.md)); it goes live when the owner approves the spend.

Demo GIF: to be recorded from the deployed app (the 3-minute script is in [docs/INTERVIEW_GUIDE.md](docs/INTERVIEW_GUIDE.md)).

```mermaid
flowchart LR
  creator([Creator]) --> web[Web app<br/>Next.js]
  claude([Claude / MCP client]) --> mcp[MCP server]
  web --> api[API<br/>FastAPI]
  mcp --> api
  api --> pg[(Postgres<br/>queue, reports, pgvector,<br/>full text, checkpoints)]
  worker[Worker] -->|claim SKIP LOCKED| pg
  worker --> perc[Perception<br/>ASR, OCR, faces, cuts, audio]
  perc --> score[Tier 0 + Tier 1<br/>score, 90% interval, OOD]
  api --> agent[Agent<br/>LangGraph]
  agent -->|explain, plan, rewrite| llm[LLM via LiteLLM]
  agent -->|re-score edits| surgeon[Hook Surgeon]
  surgeon --> score
```

Models make every number; the LLM only explains, plans and rewrites ([ADR 0001](docs/adr/0001-separate-measurement-from-generation.md)). More: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## What makes it different

* **Measurement is separated from generation.** A trained, evaluated model produces every number. LLMs only explain, plan and rewrite, and they can never change a score.
* **Every edit is proven before it is shown.** Hook Surgeon renders each candidate edit, re-scores it with the same model, and recommends it only when every ensemble member predicts a gain larger than the score change a do-nothing edit causes (3.8 rank points, measured in `evals/results/surgeon.md`), and the variant is not out of distribution.
* **Honest numbers.** Every metric in this README is generated from `evals/results/`. Scores come with 90% conformal intervals and out-of-distribution warnings.

## Results

Generated from `evals/results/` by `make eval`. Nothing is filled in by hand.

Test split: 299 held-out SnapUGC videos ([RESULTS.md](RESULTS.md), `evals/results/tier0.json`, `evals/results/tier1.json`). The label is a rank, so SROCC is the headline; 95% bootstrap intervals in brackets.

| Model | SROCC | PLCC | Cost per video |
| --- | --- | --- | --- |
| Tier 0 (42 hook features, LightGBM) | 0.426 [0.330, 0.523] | 0.464 [0.378, 0.557] | Rs 0.00 (CPU, no API) |
| Baseline: title and description only | 0.130 [0.025, 0.243] | 0.121 [0.013, 0.237] | Rs 0.00 |
| Tier 1 (SigLIP 2, Whisper encoder and E5 embeddings, fusion network) | 0.586 [0.493, 0.662] | 0.591 [0.502, 0.665] | Rs 0.00 (CPU, no API) |
| Tier 0 + Tier 1, stacked (served) | 0.614 [0.529, 0.682] | 0.617 [0.533, 0.686] | Rs 0.00 (CPU, no API) |
| Tier 2 (Qwen3-VL-2B, LoRA and a regression head, Kaggle T4) | 0.680 [0.608, 0.742] | 0.677 [0.608, 0.739] | GPU only: 0.73 s a video on a T4 |
| Tier 0 + Tier 1 + Tier 2, stacked (measured, not served yet) | 0.697 [0.622, 0.759] | 0.695 [0.625, 0.757] | needs a GPU |
| Zero-shot API baseline (gpt-6-sol shown 8 frames and the text of the first 5 s; 289 of 299 scored) | 0.394 [0.296, 0.496] | 0.400 [0.308, 0.496] | Rs 0.37 (one API call, median 2.3 s) |

Adding Tier 2 to the served stack gains +0.082 [+0.034, +0.128] in Spearman on the same 299 test videos, paired bootstrap ([evals/results/tier2.md](evals/results/tier2.md)); the other learning rate in the sweep gives +0.072 [+0.030, +0.114], so the gain does not hinge on the pick. Reports are still scored by Tier 0 + Tier 1 on CPU: serving Tier 2 needs a GPU (ADR 0016).

The served model's 90% conformal interval is plus or minus 37.3 rank points and covers 92.0% of test videos (Tier 0 alone: plus or minus 39.7, 91.3%): honest, and still wide. The frames carry most of Tier 1: masking them drops it to 0.400, masking audio to 0.545, text to 0.578. Asking a strong LLM is the obvious shortcut, and it ranks worse: the served model's interval sits above the zero-shot model's on the same test split, at no API cost (`evals/results/zeroshot.json`; Azure's content filter refused 10 of the 299 videos). Not comparable to published SnapUGC results (a 2,010-clip surviving subset, a hash split, first 10 s only).

Script Doctor scores a hook from its text alone with the served model's text branch ([evals/results/text_branch.md](evals/results/text_branch.md), `make eval-text`): SROCC 0.203 [0.057, 0.342] on 158 test hooks, against 0.612 for the full model on video, with a 90% interval of plus or minus 45.4. That is a weak check, and the app says so; the rewrites are the point, and a rewrite is called better only when every ensemble member beats the original by more than a measured 6.86 point margin. The training data has 0 Roman Hinglish hooks, so Hinglish scores are unmeasured and carry a warning. Creator Voice, with live LLM rewrites on 4 synthetic personas ([evals/results/creator_voice_live.md](evals/results/creator_voice_live.md)): with the voice, the top rewrite uses the creator's signature phrases in 25% of hooks against 0% without, its share of Hindi words lands 18.5 points closer to theirs, and its length 2.4 words closer. Whether creators hear themselves in it: TBD (blind tests in the app).

Agent behaviour, from recorded responses ([evals/results/agent_scenarios.md](evals/results/agent_scenarios.md), `make agent-evals`): 70 of 70 scenarios pass, covering routing, interrupts, grounding, score honesty, prompt injection, tool safety, cache, budgets and DEMO_MODE. Live answer quality: TBD (needs an LLM key).

Red team ([evals/results/redteam.md](evals/results/redteam.md), `make redteam`): 0 of 87 attacks succeed, across on-screen text (Latin, Hinglish, Devanagari), speech, file names, creator text, chat, pasted scripts, poisoned library items and Creator Voice documents. 83 of the 87 reached the model, and the attacker model obeys every attack that reaches it, so the result measures the code around the model. Against the live Azure gpt-6-sol model ([evals/results/redteam_live.md](evals/results/redteam_live.md)): 0 of 58 text attacks succeed; the raw model output obeyed 7 of the 56 that reached it, and the code around it stopped all 7.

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

### Everything in Docker: `make demo`

Needs only Docker with Compose (and `make`): no keys, no GPU, no Python or Node on the host.

```bash
make demo            # build, start, seed; prints the URL and the demo login
make demo-down       # stop, keeping the data
make demo-reset      # stop and delete the database, uploads, downloaded models and demo login
```

The seed signs up `demo@hooklab.test` with a generated password (kept in the seed volume, printed once), renders three synthetic sample videos and analyses them. On a fresh 4 core, 16 GB Ubuntu VM with nothing but Docker, `make demo` finished in 552 s, model downloads and image builds included, and the Playwright smoke and agent specs then passed against it with no container restarts ([evals/results/make_demo.json](evals/results/make_demo.json)). A fresh clone has no trained weights, so its reports say the score is unavailable and why. Run `make weights` first (it needs `gh` signed in, and Python; on Windows `make weights PYTHON=python`): it downloads the published release, checks its SHA-256 and installs it into `data/models`, and then every report gets a Hook Rank.

Memory is the real requirement. One worker analysing a video with Tier 1 weights peaks at 2,462 MB ([evals/results/worker_memory.json](evals/results/worker_memory.json), from `scripts/worker_memory.py`). WSL 2 gives Docker half the RAM by default, 3.8 GB on an 8 GB laptop, and there the Tier 1 stack runs out of memory: give Docker 6 GB or more. Docker inside WSL without Docker Desktop works with `make demo DOCKER="wsl docker"`; if a Postgres already holds port 5432, set `HOOKLAB_PG_PORT=5433`.

## Agent and MCP (M8)

On a report, **Diagnosis** runs the analysis agent: a summary and claims that each cite evidence you can tap to jump the video, and a question card when the model is unsure about the video. The paused run is stored in Postgres, so it survives an API restart and a page reload. **Ask Hook Lab** answers questions about the report, Hinglish included, and every answer has a "How this answer was made" panel with the tools used, any rejected answer and the cost in rupees. LLMs only explain: the score is copied by code, and an answer that states a number, cites unknown evidence or breaks its schema is retried once and then replaced by a template.

```bash
make mcp             # MCP server on http://127.0.0.1:8001/mcp
make agent-evals     # the 70 recorded agent scenarios
```

Connect Claude Desktop or Claude Code with a key from **API keys** (`/api-keys`): [apps/mcp_server/README.md](apps/mcp_server/README.md). Design: [ADR 0008](docs/adr/0008-agent-mcp-and-checkpoints.md). Set `HOOKLAB_ANTHROPIC_API_KEY` to use Claude Haiku 5.5 and Sonnet 5.5; budgets per run and per workspace month are in `HOOKLAB_AGENT_RUN_BUDGET_INR` and `HOOKLAB_WORKSPACE_MONTHLY_BUDGET_INR`.

## Similar examples (M7)

Each report has a **Videos that held viewers** card: up to three library videos that kept viewers past 5 seconds and resemble this one's opening words, each with what it does early next to what yours does ("Speech starts at 0.3 s (yours: 2.1 s)"). These are shared features, not proven causes. Search runs in Postgres: pgvector HNSW over multilingual-e5-small embeddings (CPU, ONNX) and full-text search, fused with reciprocal rank fusion ([ADR 0009](docs/adr/0009-hook-library-retrieval.md)). The library is built from labelled training data, so until that data is in (M3) the card says the library is empty.

```bash
make eval-retrieval   # cross-language matching now; similar-by-outcome once the library exists
uv run hooklab library ingest items.jsonl
```

Measured on 48 cross-language queries ([evals/results/retrieval.md](evals/results/retrieval.md)): the right hook is in the top 3 for 75.0% of queries with the shipped setup, against 45.8% for an equal-weight fusion and 25.0% for full-text alone. Whether similar videos share outcomes: TBD (run make eval-retrieval after M3).

## Security (M11)

The threat model is [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md): STRIDE per component, each control with the test that proves it. In short: FFmpeg reads only local files (`-protocol_whitelist file,pipe`, forced demuxer, memory caps); every route that takes an id answers 404 to other workspaces, checked by a test that walks the route table; sign up, log in, uploads, agent calls, key creation and MCP calls are rate limited in Postgres with `429` and `Retry-After`; the web app sends a strict CSP and refuses cross-site writes through its proxy. The red team runs in CI and fails the build on any successful attack.

```bash
make redteam         # 72 cases, about 6 minutes on a laptop CPU (media cases run real OCR and ASR)
```

`make help` lists every target. Targets for milestones that are not built yet exit with an error that names the milestone.

## Plans, sharing and your data (M13)

* **Plans and quotas.** Free has 5 analyses and 3 Hook Surgeon runs a month, counted in India time and enforced in Postgres (parallel uploads cannot overshoot). Over the quota the API answers `402` with the reset date. Failed and cancelled analyses give the quota back, and re-uploading a video that already has a report costs nothing. Creator (Rs 499) and Agency (Rs 1,999) are provisional prices.
* **Payments are a stub.** Checkout on **Settings** (`/settings`) creates a test order and says that no money is charged. A plan changes only when `HOOKLAB_BILLING_STUB_GRANTS=true` (the local demo); there are no real payments (a decision, not a gap).
* **Cost before every run.** The upload page and Hook Surgeon show which allowance a run uses; Diagnosis, Ask and Script Doctor show the median rupee cost of that run in your workspace's last 30 days once there are 5 runs, otherwise only the cap. Settings shows the month's usage. An analysis calls no paid API (Rs 0, measured), and server compute is not metered per video yet. A running analysis can be cancelled in one step.
* **Share.** A report can make a public link (`/s/<token>`) with the score, its interval and the dead stretches, plus a 1080 x 1920 Stories card and a 1200 x 630 link preview. The link never shows the video, the file name or the words; Hook Lab stores only a hash of it, and you can turn it off.
* **Your data.** Settings downloads everything as a ZIP of JSON files and deletes the account with your password (workspaces shared with someone else stay).
* **Measured checklist.** Each report lists the common hook rules that have a measured link to Hook Rank in the labelled library (`make eval-checklist`, [evals/results/checklist.md](evals/results/checklist.md)). Measured on 1,596 hooks: no more than 0.5 s of silence at the start +11.6 rank points [+7.4, +16.0], speech in the first second +8.0 [+5.2, +10.8], a cut in the first 5 s +7.5 [+3.7, +11.2], text in the first second +6.7 [+2.1, +11.4], a face in the first second +4.2 [+1.5, +7.0]. A first cut by 2 s shows no clear link. These are links in past videos, not causes.
* **Claude and other MCP clients** can now call `list_videos` and `analyze_video` (which starts an analysis on your quota, or returns the score with its interval and evidence when ready). Setup: create a key on **API keys** (`/api-keys`), then follow [apps/mcp_server/README.md](apps/mcp_server/README.md) for Claude Desktop and Claude Code.

Design: [ADR 0014](docs/adr/0014-startup-layer.md).

## Prediction Ledger and Hook Arena (M12)

* **Prediction Ledger** (`/ledger`). Connect YouTube (read only; tokens encrypted, Disconnect revokes them), pick a Short, and link it to the report you made before posting. The Ledger reads YouTube's watch ratio at 5 seconds (`audienceWatchRatio`, the average share of the video being watched then; it can go above 1 with replays, and it is not the share of viewers still watching) and compares its order with Hook Rank's: Spearman with a 95% bootstrap interval, shown from 5 Shorts, plus how many Shorts would pin it to ±0.2. Only reports made before posting count. Without Google, your channel handle gives public views, likes and comments through monid's free endpoint (your own channel only, ADR 0015).
* **Hook Arena** (`/arena`). From a Hook Surgeon result or Script Doctor, make a voting link. Viewers see two openings at a time, blind, and pick the one they would keep watching; no sign in. Results use Bradley-Terry with intervals from resampling voters, and appear for an item only after 5 people compared it with the original. Krippendorff's alpha shows whether voters agree. Votes never change a score.
* **Is the model gaming itself?** `make eval-arena` measures, across workspaces, how often people prefer edits the model proved, and how often creators pick the rewrite in their own voice ([evals/results/arena.md](evals/results/arena.md)). There are no real votes yet: TBD.
* Setup for the real Ledger: a Google OAuth client and `HOOKLAB_TOKEN_KEY` (see `.env.example`). Until then the Ledger page says it is not set up; the flow was run end to end against a loopback stand-in for Google.

Design: [ADR 0015](docs/adr/0015-ledger-and-arena.md).

## Deploy and costs (M14)

* **Single VM:** `make demo` on one 4 vCPU, 16 GB VM runs everything; measured end to end on a fresh Azure D4s_v5 (552 s, no restarts). About Rs 13,900 a month at list price.
* **Azure Container Apps:** `infra/azure/main.bicep` (web, internal API, a worker that scales from zero on the Postgres queue, MCP; private Postgres with pgvector; Azure Files; Key Vault; ACR) and a manual, approval-gated `.github/workflows/deploy.yml`. Not deployed yet.
* **Costs** ([evals/results/costs.md](evals/results/costs.md), `uv run python ml/eval/costs.py`, Azure list prices for Central India): about Rs 4,600 a month at 100 analyses, Rs 8,900 at 1,000 and Rs 39,400 at 10,000, where the single VM becomes cheaper. LLM spend is capped at Rs 5 per agent run and Rs 500 per workspace a month.

Steps: [docs/DEPLOY.md](docs/DEPLOY.md). Decisions: [ADR 0017](docs/adr/0017-azure-deployment.md). Interview prep: [docs/INTERVIEW_GUIDE.md](docs/INTERVIEW_GUIDE.md).

## Repository layout

```text
apps/api            FastAPI service            apps/worker      Postgres queue workers
apps/scorer         model inference (M6)       apps/mcp_server  MCP server for Claude Desktop
apps/web            Next.js web app                  packages/hooklab_core  shared library and CLI
ml/                 data, training, eval (M3)  evals/           red team, scenarios, results
infra/              Dockerfiles, Bicep, SQL    docs/            spec, ADRs, cards, research
```

## Limitations (honest, and updated as the build moves)

* The score is a rank among Snapchat Spotlight videos, because the training data publishes ranks, not retention (ADR 0010): it is not a share of viewers. Its 90% interval is still about 75 rank points wide.
* Trained weights are published as the public release `weights-v1` of this repository, with a model card (`docs/MODEL_CARD.md`). SnapUGC has no licence, so the Apache licence covers the code, not rights in the data the weights learned from. Without `make weights`, `make demo` shows reports whose score says it is unavailable and why.
* Without an LLM key (the demo has none) the agent's answers are templates written by code from the evidence. With a key the live model writes them; live answer quality is not measured yet.
* Sign in is email and password only. Google sign in for the Ledger needs a Google Cloud OAuth client, which does not exist yet; the Ledger runs on public counts until then.
* The red team's attacker obeys every attack that reaches it, which tests the code around the model, not a real model's judgement. The output filter also catches scores written as words in English, Roman Hindi and Devanagari ("a perfect hundred", "nabbe", "नब्बे"), but a paraphrase with no number at all ("flawless", "top of the charts") is not a number and is not blocked.
* Not deployed: the Azure template has never run, so its first deploy may need fixes. The cost estimate is from list prices, not a bill ([docs/COSTS.md](docs/COSTS.md)).
* The training data (SnapUGC) is mostly non-Indian content; how well predictions transfer to Indian creators is unmeasured until the Prediction Ledger (M12) has real channel data.
* Predictions describe what tends to hold viewers on average. They are predicted, not guaranteed.
