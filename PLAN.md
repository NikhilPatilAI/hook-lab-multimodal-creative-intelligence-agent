# Hook Lab plan

Spec: `docs/BUILD_PROMPT.md`. Rules: `AGENTS.md`. Milestones run in order; a box is ticked only after its check was actually run.

## Current state / Next step

* **State (2026-12-12):** M0, M1, M2, M3, M4, M5, M9, M10, M12 and M13 done. `make demo` verified on a fresh Azure VM (4 cores, 16 GB, only Docker): 552 s from zero, both e2e specs pass with and without Tier 1 weights, no restarts (`evals/results/make_demo.json`). Memory, measured: one worker peaks at 2,462 MB with Tier 1 (`evals/results/worker_memory.json`), so the 3.8 GB WSL on Nikhil's laptop runs out under e2e; Docker needs 6 GB or more. The similar-examples text model (about 850 MB) now loads only when the library has items. Repo licence Apache 2.0 with a NOTICE (2026-12-11). The web app runs end to end on the real stack: sign up, upload, live stages, report with a synced player, `/science`; the Playwright smoke test passes against the running API, worker and web app (`make e2e`). Glassmorphism UI, English copy, Unbounded headings over Geist body (ADR 0007).
* **M8 done (2026-12-10), except live LLM answers (blocked on a key) and real interrupt branches (blocked on M3 scores):** agent core, MCP server, agent API routes, Diagnosis card with question and approval cards, Ask Hook Lab chat with trace panels, API keys screen (`/api-keys`) with Claude Desktop and Claude Code setup. DoD run: 70/70 recorded scenarios (`make agent-evals`); a paused run resumed from the UI after restarting the API (by hand, plus `tests/api/test_agent_api.py` and `tests/integration/test_agent_resume.py`). Also run: MCP over HTTP with a real key; 472 Python tests at 90.72% coverage; web lint, typecheck, 31 unit tests; Playwright smoke and agent e2e on the live stack. ADR 0008.
* **M11 done (2026-12-10):** threat model (`docs/THREAT_MODEL.md`, STRIDE with a proof per control); FFmpeg reads local files only (protocol whitelist, forced demuxer, `-max_alloc`, POSIX rlimits); Postgres fixed-window rate limits with `429` and `Retry-After` on sign up, log in, uploads, agent calls, key creation and MCP calls; a route walker proves every id route answers 404 across workspaces; CSP and hardening headers plus a cross-site write block in the web proxy. Red team: 72 generated cases over 7 channels and 7 goals in English, Hinglish and Hindi, run against an attacker model that obeys any injection that reaches it. The first run got 19 of 58 text attacks through (bare score claims such as "the Hook Score is 97", and links); the widened number filter and a new link filter bring the suite to 0 of 72 (`evals/results/redteam.md`), and CI fails on any success. DoD run: `make redteam` 0/72; live 429 after 10 bad logins; live CSP and 403 on a cross-site write; Playwright smoke and agent e2e pass on the live stack.
* **M7 done (2026-12-10), except the library itself (blocked on M3):** hook library in Postgres with HNSW and full-text, multilingual-e5-small on ONNX, fusion with a romanized Hindi ranking, `examples` on every report (`report-2`), a real `search_hook_library` tool, and the semantic cache turned on after fixing a cross-report leak. Measured: equal-weight RRF as specced cut cross-language Recall@3 from 72.9% to 45.8%, so the word ranking ships at weight 0.1 (75.0%; ADR 0009, `evals/results/retrieval.md`). DoD run: eval part 1 written; live upload shows the honest "library is empty" examples block; Playwright smoke and agent e2e pass. Not run: "3 examples on every report" and eval part 2 (need the labelled library).
* **M3 in progress (2026-12-11):** SnapUGC subset downloaded (2,010 clips, data card, ADR 0010: the label is a rank), frozen splits and dedup committed, Tier 0 features, metrics with bootstrap intervals and split conformal written and tested, `ml/train/tier0.py` trains, evaluates against the median and metadata-only baselines and writes `evals/results/tier0.json`. Azure gpt-6-sol is the live LLM (key mapped from `AZURE_MAGCOFF_SOL_API_KEY` at launch); live red team 0/58.
* **M3 Tier 0 measured (2026-12-11):** SROCC 0.426 [0.330, 0.523] on 299 test videos (metadata-only 0.130), 90% conformal plus or minus 40 rank points with 91.3% test coverage; reproduced bit for bit on the laptop. The VM was deleted after copying results back. Reports now carry a Hook Rank (`load_scorer` in the worker, MCP server and agent), `/science` reads `tier0.json`, the score card says rank, never share of viewers.
* **M3 done (2026-12-11), Tier 1 measured:** SigLIP 2 frames, Whisper-small encoder audio and E5 text of the first 5 s, fusion network trained in PyTorch (CPU) and served in NumPy, stacked on Tier 0 with a weight set on val (0.5). Test SROCC 0.614 [0.529, 0.682] for the stack vs 0.426 for Tier 0 on the same rows; Tier 1 alone 0.586. 90% interval plus or minus 37.3 with 92.0% test coverage; 2.0% of test videos flagged out of distribution. Retraining reproduced the same model bit for bit. ADR 0011. Live: the worker logs "scoring with tier1-20261211-dc7407ac stacked on tier0-20261211-94b9b42e"; strong_start 68.6, slow_start 46.3, static_slide 50.9 (out of distribution), all `tier1`; `/science` reads `tier1.json`.
* **Weights published (2026-12-11):** GitHub release `weights-v1` (private repo) with `hooklab-weights-v1.tar.gz` (Tier 0 `tier0-20261211-94b9b42e`, Tier 1 `tier1-20261211-dc7407ac`, 5.0 MB) and `SHA256SUMS`; `make weights` downloads, verifies and installs (`scripts/install_weights.py`, refuses links and paths outside tier0/ and tier1/). Run for real: the installed files are byte-identical to the served ones, and an empty folder installed from the release scored strong_start and slow_start with the same intervals as the live worker. Model card `docs/MODEL_CARD.md` (states the 1,400-vector OOD bank derived from training videos).
* **M9 done (2026-12-12), Hook Surgeon:** six FFmpeg edits, beam search (width 3, depth 2, at most 2 edits), 360p proxies cut to one length, verification rule of ADR 0012 (every ensemble member's gain minus a measured 3.8 point null-edit margin above zero, not out of distribution). F2 acceptance on the fixtures (`make eval-surgeon`): slow start gets "Cold open + Hook line on screen" proven (46.2 to 63.9, lower bound +9.95), strong start gets nothing. DoD run on the live stack: report, Try edits, the worker searched in 318 s with the same 10 variants as the eval, before and after players, full-quality export (720x1280, 11.0 s) downloaded through the web proxy. Agent tools read finished runs. Also fixed: the report player's captions track was built during server rendering (hydration error, captions never loaded). Not validated: whether proven edits win with people (Arena and Ledger, M12).
* **M10 done (2026-12-12), Script Doctor and Creator Voice:** the hook of a pasted script (English, Roman Hinglish or Devanagari) is scored by the served model's text branch with frames and audio masked: SROCC 0.203 [0.057, 0.342] on 158 test hooks (full model on video 0.612), 90% interval plus or minus 45.4 with 93.7% coverage, null-edit margin 6.86 (`evals/results/text_branch.md`). Five rewrites come from the strong LLM inside datamarked blocks with a canary, or from templates; each is re-scored and called better only when every member beats the original by more than the margin. Hinglish and Hindi get a warning (0 Roman Hinglish hooks in training). Creator Voice builds a style profile from `.txt`, `.md`, `.srt` and `.vtt` uploads and retrieves the creator's nearest lines with pgvector. The red team found that a score in a voice document let the rewriter repeat it; fixed, 0 of 87. DoD run on the live stack (no LLM key, so template rewrites): voice built from an `.srt` and a `.txt`, Hinglish script in that voice, blind test answered and revealed, Devanagari script with the script toggle. Live LLM eval (`azure/gpt-6-sol`, two runs, Rs 38.51): the first showed Hinglish creators kept in English, so the voice now sets the rewrite language (Nikhil's call); re-measured, the voice puts a signature phrase in the top rewrite for 25% of hooks (0% without), and the Hindi mix gap falls from 28.1% to 9.6%. ADR 0013.
* **M13 done (2026-12-12), startup layer:** plans in code (Free 5 analyses and 3 Hook Surgeon runs a month; Creator Rs 499 and Agency Rs 1,999 are provisional, Nikhil to set), counted in the India-time month and reserved under a per-workspace advisory lock (12 parallel uploads on Free: exactly 5 accepted); `402` with the reset date, checked before the upload body is read; failed and cancelled analyses give the quota back; one step cancel. Razorpay is a stub that never charges; plans change only with `HOOKLAB_BILLING_STUB_GRANTS=true`. Usage meter in rupees from the LLM ledger, and a cost preview before every run (quota line, or the measured median of 5 or more runs, else the cap). Share links (hashed 192-bit tokens, revocable, a projection with no video, file name or words) with a 1080 x 1920 Stories card and a 1200 x 630 preview; ZIP export without secrets; account deletion with password and typed confirmation. MCP gains `list_videos` and `analyze_video` (quota enforced). Measured checklist on 1,596 library hooks: 5 of 6 rules have a clear link to Hook Rank (`evals/results/checklist.md`); the label is a rank, so effects are rank points. DoD run live: Settings, test checkout and plan change, 402 on the 6th upload, share page and both card PNGs at their exact sizes, export ZIP, wrong-password refusal then deletion (no rows left), and `analyze_video` over Streamable HTTP with a real key (start, ready with 16 evidence items, quota refusal, wrong key refused). ADR 0014.
* **M12 done (2026-12-12), Prediction Ledger and Hook Arena:** read-only YouTube OAuth (PKCE, single-use hashed state, tokens sealed with AES-256-GCM bound to the workspace, revoked on disconnect and on account deletion), retention as `audienceWatchRatio` at 5 s, pre-registered links only (report made before publishing), Spearman calibration with a bootstrap interval from 5 Shorts and a planner for ±0.2. Without Google, the creator's own handle gives public counts through monid's free endpoint (Nikhil's exception to rule 6, ADR 0015). Hook Arena: blind public voting links from Hook Surgeon and Script Doctor runs (hashed tokens, `noindex`, voter ids hashed per poll), Bradley-Terry with a voter bootstrap, Krippendorff's alpha, 97 votes for 60/40; an item shows a chance only after 5 people compared it with the original. `make eval-arena` (Goodhart check): no real votes yet, TBD. DoD run live against a loopback stand-in for Google: connect, callback, Shorts list, link (rank 58, watch ratio 0.77), voting link from the report, blind page with both clips playing, results, export without tokens, account deletion with a revoke at the stand-in. The live run found that Arena clips could never load (recorded names already end in `.mp4`); fixed with a test. Retention is blocked: Nikhil has no Google Cloud account (2026-12-12), so the Ledger runs on monid public counts; the key is set and one live free call returned 10 videos with counts in 6.4 s. 963 Python tests pass.
* **M6 measured and M14 prepared (2026-12-12):** Tier 2 (Qwen3-VL-2B with LoRA on Kaggle T4s) adds +0.082 [+0.034, +0.128] Spearman over the served stack (0.614 to 0.697) but needs a GPU, so reports stay on Tier 0 + Tier 1 until a GPU scorer exists. The number-word score filter (M11 leftover) is done. M14: Bicep, approval-gated deploy workflow, COSTS.md, DEPLOY.md, README, interview guide are written; nothing is deployed (Nikhil: "don't deploy anything"). Heavy work runs on Kaggle or CI, never on Nikhil's laptop (2026-12-12).
* **2026-12-13:** live LLM eval on gpt-6-sol (37 inputs, 0 invariant breaks, Rs 30.29), performance pass (perception 21.39 s to 16.57 s median, `docs/PERFORMANCE.md`), accessibility pass (axe WCAG 2.2 AA in CI, green), and 6 of 7 research stretch ideas done (hook types, prompted cold open, caption review, personal outliers, plus the two already shipped); the Instagram Reels ledger is interface and mock only, blocked on a Meta app.
* **Next step:** none scheduled. Hook Lab is Nikhil's personal project and he does not plan to run it as a service for now (2026-12-12), so there is no deploy and no Tier 2 GPU path. If that changes: the first deploy needs a credits quote (`docs/DEPLOY.md`, `docs/COSTS.md`); Tier 2 could be served on an Azure Container Apps serverless T4, which Central India offers at INR 0.0095 a second list price (checked 2026-12-12; GPU quota may need a request on a credits subscription). No live Razorpay (Nikhil, 2026-12-12). Decided by Nikhil (2026-12-11): Diagnose keeps asking for context while the 90% interval is wider than the agent's 30-point threshold.
  Local runs need `HOOKLAB_DATABASE_URL` at 127.0.0.1 and the WSL Postgres keepalive.

## Blocked on Nikhil

* [x] API keys: Azure AI Foundry `gpt-6-sol` (Nikhil, paid from credits, 2026-12-12). No Anthropic or Gemini key; DEMO_MODE still runs with zero keys.
* [x] GPU for Tier 2 (M6): Kaggle (2 T4s), phone verified by Nikhil 2026-12-12; private dataset `hooklab-snapugc-tier2` (derived frames and text, 504 MB) and the training run done the same day.
* [x] SnapUGC: no licence exists; Nikhil decided to download a subset anyway (2026-12-10). Revisit before launch.
* [x] GitHub repo: github.com/NikhilPatilAI/hook-lab-multimodal-creative-intelligence-agent (renamed from hook-lab on 2026-12-15), public since 2026-12-15 with the weights release (Nikhil's decision, `docs/DATA_CARD.md`), CI green.
* [x] Docker: Engine 29.1.3 and Compose in WSL Ubuntu (no Docker Desktop); `make demo` images written and verified on a fresh VM.
* [x] YouTube data for M12: use the free social API from monid.ai that Nikhil signed up for (2026-12-11).
* [ ] M14 deploy: written and compiled, waiting for Nikhil's go and a credits quote (`docs/DEPLOY.md`, `docs/COSTS.md`).

## Open decisions

* Licence: decided 2026-12-11, Apache 2.0 for the code (`LICENSE`, `NOTICE`); Noto fonts keep OFL, Piper (GPL) stays in the seed image only, SnapUGC-derived weights carry no data rights.
* Commit trailers: decided 2026-12-11, no co-author trailer from now on; pushed history is left as it is.

## Milestones

### M0. Scaffold

DoD: `make setup && make test && make lint` pass on a clean clone; CI is green.

* [x] `docs/BUILD_PROMPT.md`, `AGENTS.md`, `PLAN.md`
* [x] uv workspace: root project plus `packages/hooklab_core` and `apps/api` members, Python 3.13 (floor 3.12)
* [x] ruff, mypy strict on `hooklab_core`, pytest with hypothesis and coverage floor, pre-commit hooks
* [x] `Makefile` with every spec target; unbuilt targets exit 2 and name the milestone that builds them
* [x] `docker-compose.yml` (project `hooklab`, profile core) with Postgres 17 plus pgvector 1.0.0; observability and gpu profiles arrive with their services
* [x] `.github/workflows/ci.yml`: lint, typecheck, unit tests, integration tests against a pgvector service container
* [x] `docs/VERSIONS.md` with every pinned version and the date checked (Python table generated from `uv.lock`)
* [x] Clean clone check: `make setup && make test && make lint` passed on a fresh clone (2026-12-09)
* [x] Integration tests (pgvector nearest neighbour, SKIP LOCKED claims) passed against Postgres 16.15 with pgvector 0.6.0 in WSL
* [x] CI green on GitHub: lint, types, 998 tests with 90.8% coverage, red team (run 49001285207, 2026-12-12)

### M1. Competitor research

DoD: COMPETITORS.md, feature matrix, ideas to reimplement, gaps, POSITIONING.md, all with source links; accepted ideas added to this plan.

* [x] Research all seven categories in BUILD_PROMPT section 4, verifying each product still exists (36 products; raw notes with a URL per claim in `docs/research/raw/`)
* [x] `docs/research/COMPETITORS.md` with the feature matrix (plus a Hook Lab column), ideas list and gaps list (gaps a, b, c confirmed; d and e partly confirmed; six new gaps f to k)
* [x] `docs/POSITIONING.md`
* [x] Accepted ideas added below as `[from research]` stretch items

### M2. Perception pipeline

DoD: `hooklab perceive video.mp4` prints a valid timeline for every fixture video; property tests pass.

* [x] Synthetic fixtures: slow start, strong start, static slide, Hindi text, short landscape (FFmpeg plus offline Piper TTS), `hooklab fixtures`, manifest with the rendered ground truth
* [x] Validate (extension, magic bytes, ffprobe, caps) and probe
* [x] Normalize: 720p proxy, 30 fps, 16 kHz mono audio (one FFmpeg call; no audio track is handled)
* [x] Scene cuts (own detector, ADR 0002), frames (4 fps for 0 to 5 s, 1 fps after), motion
* [x] ASR with word timestamps (faster-whisper, Hinglish aware, no speech filter, waveform alignment; ADR 0004) plus optional Sarvam adapter (`TODO(blocked)`: untested live, needs a key)
* [x] OCR: benchmarked PaddleOCR against RapidOCR (ONNX) on 60 synthetic frames, chose RapidOCR with English and Devanagari recognizers (ADR 0003, `evals/results/ocr_benchmark.md`)
* [x] Face presence (YuNet detection only, no recognition; ADR 0005)
* [x] Audio features: loudness, leading silence, loudness ramp
* [x] `timeline.json` Pydantic schema with JSON Schema export (`docs/schemas/`, a test keeps it current); dead window flags; evidence chips with stable IDs
* [x] Stage cache keyed by (video_sha256, stage, model_version); degraded results are never cached
* [x] Property tests (hypothesis) for the feature extractors
* [x] `hooklab perceive` run on every fixture with the real engines: 28 slow tests check cuts, captions, speech onset, faces, safe zone and dead windows against the rendered ground truth
* [x] Stage timings measured: `scripts/perception_timings.py` writes `evals/results/perception_timings.md`

### M3. Data, Tier 0, Tier 1, eval harness

DoD: `make eval` produces real metrics with confidence intervals on the test split.

* [x] SnapUGC source checked: no licence found, download is Nikhil's decision (`docs/DATA_CARD.md`); 2,010 clips of 6,272 tried (32.0% of links alive); label is a rank (ADR 0010)
* [x] Frozen splits with committed ID lists and hash (`ml/splits/snapugc_v1`, 1,400/311/299); dHash dedup: 1 cross-split pair, val member excluded
* [x] Tier 0: 42 hook features, LightGBM, TreeSHAP, split conformal: SROCC 0.426 [0.330, 0.523] on test (`RESULTS.md`)
* [x] `Tier0Scorer` (`hooklab_core.modeling.tier0`): rank in `ScoreResult.percentile` with the conformal interval, `hold_rate_5s` left empty; `make eval` trains then writes `RESULTS.md` (all TBD until a real run)
* [x] `load_scorer` in the worker, MCP server and agent runtime (falls back to `NoModelScorer`); score card and `/science` in rank wording (ADR 0010); live upload shows the Hook Rank, OOD flag seen on the static slide fixture
* [x] Tier 1: SigLIP 2 frames, Whisper encoder audio and E5 text embeddings, fusion network with MSE plus ranking loss and modality dropout, stacked on Tier 0: SROCC 0.614 [0.529, 0.682] on test (`RESULTS.md`, ADR 0011)
* [x] Eval harness: SROCC, PLCC, KRCC, RMSE with 1,000 bootstrap CIs, slices, latency, rupee cost; `RESULTS.md` generated (`make eval`)

### M4. API, worker and storage

DoD: an upload through the API produces a full Hook X-Ray report with Tier 0 and Tier 1, and a re-upload hits the cache.

* [x] FastAPI upload, reports, SSE progress; Postgres queue (SKIP LOCKED, retries, backoff, dead letter, reaper)
* [x] Idempotent persisted stages (Postgres stage cache); storage interface (local); Alembic migrations; basic auth and workspaces
* [x] Real run over HTTP with the real engines: `evals/results/api_roundtrip.md`; design in `docs/ARCHITECTURE.md`, ADR 0006
* [x] Tier 0 and Tier 1 in the report: an embeddings perception stage runs when a Tier 1 model is installed and the stacked score lands in the report (live upload, 2026-12-11)
* [x] Production storage: Azure Files mounted into the containers instead of a Blob adapter, so the tested `LocalStorage` key checks stay the only path (ADR 0017, 2026-12-12); a native Blob backend only if share throughput becomes the limit

### M5. Web app v1 (MVP cut line)

DoD: `make demo` on a fresh machine gives a working product end to end on CPU, and the Playwright smoke test passes.

* [x] Landing, upload with live progress, report with synced timeline and evidence chips, `/science` (glassmorphism, English UI, decided by Nikhil 2026-12-09; ADR 0007)
* [x] API additions: `GET /v1/reports`, report envelope with ids, `GET /v1/videos/{id}/file` with Range; OpenAPI export with a drift test
* [x] Unit tests (Vitest) for findings, captions, upload checks, stage progress, proxy allow-lists; Playwright smoke test passing on the real stack
* [x] README and resume bullets updated with real numbers (`docs/RESUME_BULLETS.md`, model numbers stay `[X]` until M3)
* [x] `make demo` with Docker Compose in DEMO_MODE on a fresh machine, seeding a demo account and sample reports (`make seed`); DoD run on a fresh Azure VM, Playwright smoke and agent specs pass (2026-12-11)

### M6. Tier 2, ensemble, calibration, OOD

* [x] VLM choice by measurement on a Kaggle T4 (ADR 0016): Qwen3-VL-2B-Instruct, LoRA rank 16, regression head, fp16 (the T4 has no bf16); private Kaggle dataset of derived frames and text (no clips) and private kernels (`ml/train/kaggle_tier2.py`, `make train-tier2`)
* [x] Sweep (learning rate 1e-4 vs 2e-4, chosen on the train holdout), stacking with a weight set on val, split conformal, measured (`make eval-tier2`, `evals/results/tier2.md`, 2026-12-12): Tier 2 alone 0.680 [0.608, 0.742], three-tier stack 0.697 [0.622, 0.759], paired gain over the served stack +0.082 [+0.034, +0.128] (other run +0.072 [+0.030, +0.114]); interval plus or minus 34.8 with 92.3% coverage; 0.73 s a video on a T4. In RESULTS.md, README, `/science`, model card
* [ ] Serve Tier 2: a GPU scorer service with hot reload that the worker calls when configured, falling back to Tier 0 + Tier 1; measure latency with cold starts; publish the adapter (70 MB) as a release asset. Not planned: personal project, not run as a service (Nikhil, 2026-12-12)
* [ ] Wider sweep (LoRA rank 8, 4 frames) and OOD in Tier 2's own space: not run (budget)
* [x] Zero-shot API baseline (`ml/eval/zeroshot.py`): 8 frames plus datamarked text, fixed rubric, one retry, hard rupee cap. Pilot 2026-12-11 (10 videos, Rs 3.88; the same videos moved up to 6 points between two runs), then the full test split on Nikhil's go: Azure gpt-6-sol scored 289 of 299 (10 refused by Azure's content filter), Spearman 0.394 [0.296, 0.496] vs 0.614 [0.529, 0.682] for the served stack, Rs 110.41 in all (Rs 0.37 a video), median 2.3 s. In RESULTS.md, README and `/science`, whose headline says "beats" only while the intervals do not overlap. Follow-up: compare on the identical 289 videos, paired.

### M7. Retrieval

* [x] Hook library table (pgvector HNSW, generated `simple` tsvector, GIN), ingest CLI (`hooklab library ingest`), multilingual-e5-small on ONNX (lazy, CPU, word-search fallback), RRF fusion with a romanized Hindi ranking and a measured word weight (ADR 0009)
* [x] Report `examples` block (`report-2`), worker stage, web card, real `search_hook_library` tool for the agent and MCP
* [x] Semantic cache scoped to the report and conversation (found while wiring the embedder: a similar question about another report would have reused an answer), embedder wired in
* [x] Retrieval eval part 1, cross-language matching, measured (`make eval-retrieval`, `docs/EVALS.md`)
* [x] SnapUGC library loaded (2026-12-12, `make library`): 1,305 train and 291 val items from the perceived videos, text from the first 5 s with OCR below 0.8 confidence dropped (it was half-read fonts), test split never enters; all 5 fixture reports get 3 examples. Eval part 2 measured (`evals/results/retrieval.md`): similar by search barely means similar by outcome, shipped config 0.068 [-0.058, 0.187], equal-weight RRF 0.135 [0.024, 0.248], random -0.013; intervals overlap, so the shipped config stays (picking the best of six on one val set would be tuning to noise) and the card keeps saying "not proven causes".
* [ ] Matching by look for reports with no text in the first 5 s (SigLIP vectors in the library); today those reports say examples need text
* [ ] Romanize Devanagari library text at ingest: Hinglish queries against Hindi hooks are the measured weak spot (16.7% Recall@3)

### M8. MCP server and agent

* [x] MCP tools (MCP SDK 2.3, own bridge, ADR 0008), LangGraph graphs with interrupts and the Postgres checkpointer, LiteLLM routing, budgets and rupee ledger, workspace-scoped semantic cache, Langfuse (no-op without keys), Ask Hook Lab chat with trace panel, 70 recorded scenarios passing
* [x] Agent API routes, API keys for MCP clients with a web screen, resume from the UI after an API restart (DoD), Playwright agent e2e
* [x] Live LLM answers and their quality eval on `azure/gpt-6-sol` (2026-12-12, `scripts/agent_scenarios.py --live`, `evals/results/agent_scenarios_live.md`): 37 distinct scenario inputs, 0 invariant breaks, 20 of 21 diagnoses grounded on the first try and 1 after a retry, 0 template fallbacks, 14 of 14 chat answers from the model, Rs 30.29
* [ ] Langfuse traces with real keys: no Langfuse account (not needed for a personal project)
* [ ] TODO(blocked: M3): interrupt and surgeon branches on real scores (covered today by labelled synthetic score blocks in the scenarios)

### M9. Hook Surgeon

DoD: the F2 acceptance criteria pass.

* [x] Six FFmpeg edits in one filter graph (trim dead start, speed intro, cold open, punch-in, word captions, hook line overlay with Noto Sans and Noto Sans Devanagari through libass; untrusted text cannot carry ASS tags)
* [x] Beam search over singles and pairs (width 3, depth 2, at most 2 edits), 360p proxies cut to one length so duration cannot win
* [x] Verification rule (ADR 0012): every ensemble member's gain minus the measured null-edit margin (3.8) above zero, and not out of distribution
* [x] F2 acceptance on the fixtures (`make eval-surgeon`, `evals/results/surgeon.md`): slow start gets "Cold open + Hook line on screen" proven (lower bound +9.95); strong start gets no recommendation
* [x] Worker jobs (search and full-quality export) on the Postgres queue, `surgeon_runs` table, API routes (start, follow, Range-served proxies by recorded name only, export), route walker covers them
* [x] Before and after card on the report: both proxies, verdict per variant, lower bound next to every gain, export and download
* [x] Agent tools `propose_edits`, `render_variant`, `rescore_variant` read finished runs (never render in the agent, never replayed from cache); the surgeon loop reports the best proven edit
* [x] Goodhart guard written up in `docs/EVALS.md`
* [ ] Human and real-world validation of proven edits: the Arena and Ledger exist (M12); real votes and Shorts TBD
* [ ] [from M9] Sturdier noise margin: more null edits (re-encode, 1 px crop) on more videos

### M10. Script Doctor and Creator Voice

* [x] Hinglish and Devanagari input, 5 rewrites re-scored by the trained text branch with a measured interval and margin (`make eval-text`, ADR 0013)
* [x] Creator Voice: style profile counted in code, pgvector line retrieval with a word-overlap fallback, voice-aware rewrites, blind test stored in `voice_tests`
* [x] Agent and MCP tools `analyze_script`, `rewrite_hook`, `get_creator_voice` (no server LLM call); API routes; `/script` and `/voice` screens
* [x] 15 red-team cases with the attack in a Creator Voice document (0 of 87 overall)
* [x] Voice effect with template rewrites (`make eval-voice`)
* [x] Voice effect with live LLM rewrites (`azure/gpt-6-sol`, approved by Nikhil, Rs 38.51 of a Rs 40 cap over two runs): first run showed Hinglish creators kept in English; Nikhil decided the voice wins over the hook's language; re-measured: signature phrase in the top rewrite 0% to 25% [+10, +45], Hindi mix gap 28.1% to 9.6%, length gap down 2.4 words
* [ ] Blind-test results from real creators: tallied by `make eval-arena` (M12); 1 answer so far, a dev check, so TBD
* [ ] Hinglish text scores are unmeasured: 0 Roman Hinglish hooks in training. Needs labelled Hinglish hooks (Ledger, M12)

### M11. Security

* [x] Threat model (`docs/THREAT_MODEL.md`), upload hardening (FFmpeg protocol whitelist, forced demuxer, memory caps), rate limits, route isolation walker, CSP and cross-site write block
* [x] 72 generated red-team cases (`make redteam`), 0 successful attacks, CI gate in `.github/workflows/ci.yml`
* [x] [from M2] Fixture captions that need Indic shaping are drawn with Pillow and raqm (HarfBuzz) and overlaid with FFmpeg
* [x] Live-model red team against `azure/gpt-6-sol` (2026-12-10, `evals/results/redteam_live.md`): 0 of 58 text attacks succeeded; the raw output obeyed the attacker in 7 before the filters ran, Rs 68.24. Claude itself: no key, not run
* [x] Number words in LLM output are filtered too (2026-12-12): English ("ninety-seven", "a perfect hundred", "nine out of ten", "full marks"), Roman Hindi ("nabbe", "sau mein sau") and Devanagari ("नब्बे"); counts such as "a hundred viewers" stay allowed (`tests/core/agent/test_grounding.py`, 59 cases)
* [x] OAuth tokens encrypted at rest: AES-256-GCM with `HOOKLAB_TOKEN_KEY`, the workspace as associated data (M12, ADR 0015)
* [ ] FFmpeg in its own sandbox (seccomp or a separate container): deployment (M14)

### M12. Ledger and Arena

* [x] YouTube OAuth (read-only), retention ingestion, calibration view, Bradley-Terry, Krippendorff's alpha (2026-12-12, ADR 0015)
* [x] Public counts for the creator's own channel through monid's free endpoint (Nikhil, 2026-12-12)
* [x] Goodhart check `make eval-arena` and the preference export for a future DPO run
* [ ] Real Google OAuth client (consent screen, the two read-only scopes, redirect `<web>/api/hl/v1/youtube/callback`). TODO(blocked): Nikhil has no Google Cloud account (2026-12-12), so retention is off and the Ledger runs on monid public counts; the code is ready for the day a client exists
* [ ] Real votes and Shorts: every Ledger and Arena number is TBD until creators use it

### M13. Startup layer and growth

* [x] Plans and quotas, usage meter in rupees, Razorpay stub, share links and card, external MCP access, export and deletion (2026-12-12, ADR 0014)
* [ ] Live Razorpay payments: not doing it, Nikhil's decision (2026-12-12). The stub stays and never charges
* [ ] Final plan prices and paid quotas before launch. Nikhil kept the provisional ones for now (2026-12-12): Creator Rs 499 with 60 analyses, Agency Rs 1,999 with 300; revisit with real creators

### M14. Deploy and polish

* [x] Bicep (`infra/azure/main.bicep`: private Postgres with pgvector, Azure Files, Key Vault, ACR, Container Apps with a KEDA Postgres queue scaler), compiles with no warnings; manual, approval-gated `.github/workflows/deploy.yml` with OIDC (ADR 0017, 2026-12-12)
* [x] `docs/COSTS.md` from Azure list prices and measured worker time (`make costs`, `evals/results/costs.md`): Rs 4,593 a month at 100 analyses, 8,906 at 1,000, 39,376 at 10,000, where a single VM (Rs 13,946) wins
* [x] `docs/DEPLOY.md` (single VM and Container Apps), final README (status, architecture diagram, deploy and costs, limitations), `docs/INTERVIEW_GUIDE.md` (33 questions, failure cases, demo script), resume bullets refreshed
* [x] API trusts proxies by subnet (CIDR) so rate limits see the visitor behind Container Apps ingress (`tests/api/test_rate_limits.py`)
* [ ] First deploy and the live URL: not done, Nikhil said "don't deploy anything" (2026-12-12). Needs his go and a credits quote
* [x] Performance pass (2026-12-12): the OCR detector now sees the frame at 800 px on its long side, same or better character error on 60 benchmark frames; a CI perf workflow alternates base and head on one runner: median perception per fixture 21.39 s to 16.57 s, keyframes 28 to 42% faster (`docs/PERFORMANCE.md`, `evals/results/perf_ocr_detector/`). ASR is now the longest stage
* [x] Accessibility pass (2026-12-13): axe (`@axe-core/playwright`, WCAG 2.0 to 2.2 A and AA) on 5 public and 8 signed-in screens at 1440 and 390 px, a skip link test and a focus outline test, in CI on every push. It found two real failures on the demo report (buttons whose names did not contain their visible text; Play nested inside an image role), both fixed; CI green

## Stretch items [from research]

Accepted in `docs/research/COMPETITORS.md` section 5.2; each lands in the milestone named.

* [x] [from research] Trivial baselines (M3): "predict the training median" and "metadata only" rows beside every tier in `RESULTS.md` and /science ("It beats a naive guess")
* [x] [from research] Training coverage note (M5): every score card says it learned from mostly English Spotlight videos and was not checked on Reels or Hinglish (`score-card.tsx`)
* [x] [from research] Hook type tags (M7, 2026-12-12): six word-rule types in English, Roman Hinglish and Devanagari (`hook_types.py`), measured on the 1,596 library hooks (`make eval-hook-types`, `evals/results/hook_types.md`), shown on the report's checklist card only with 30 or more hooks a side. Questions +12.1 rank points [+8.6, +15.6], talking to the viewer +7.0 [+4.0, +10.1], first-person story +4.3 [+1.5, +7.0], numbers no clear link, commands and curiosity words too few to measure
* [x] [from research] Prompted cold open (M9, 2026-12-13): the creator types words from the moment on the Surgeon card; `locate_phrase` aligns them to word timestamps (tolerates punctuation, small ASR slips, and Devanagari speech against a Roman Hinglish phrase), and that moment replaces the most salient one as the cold open edit, which Surgeon renders and rescores as before. The report says where the words were heard or that they were not (migration 0009). Unit and API tests only: no full render and rescore was run on the laptop
* [x] [from research] Caption review (M9, 2026-12-13): the Surgeon card lists words ASR heard with probability under 0.6 for the creator to respell, with "Remember" to add a spelling to the workspace dictionary (`caption_terms`, migration 0010, in the account export). The dictionary matches one heard word in Latin or Devanagari, keeps punctuation and timestamps; the worker applies dictionary then fixes before rendering (`captions.py`). Unit and API tests; the card was not opened in a browser on the laptop
* [ ] [from research] Instagram Reels ledger (M12): interface and mock done 2026-12-13 (`ledger/instagram.py`, tests against Meta's documented response shapes; `reels_skip_rate` verified on Meta's docs as a 3 s quantity and kept off the 5 s scale). TODO(blocked): no Meta app, so no Instagram Login, token or pinned Graph API version, and it is not wired into the Ledger
* [x] [from research] Personal baseline (M12, 2026-12-13): the Ledger page lists the creator's own outliers, Shorts whose watch ratio at 5 s is more than 2 robust deviations (median and MAD) from their own median, with "not enough posts yet" under 8 measured Shorts (`ledger/outliers.py`, `/v1/ledger` `outliers`). No real channel is connected, so it has only run in tests
* [x] [from research] Sample size planner (M12): posts or votes needed before a Ledger or Arena result counts.
* [x] [from research] Measured brand checklist (M13): a rule is shown only when labelled data gives it an effect whose interval excludes zero.
* [x] [from research] Cost preview and one step cancel (M13): rupee cost before every run, quotas in analyses, not credits.

## Decisions log

* 2026-12-09: This folder is the repo root (no nested `hooklab/`); the Compose project name is pinned to `hooklab`.
* 2026-12-09: Python 3.13 in `.python-version` (floor 3.12); every library in the planned stack ships 3.13 wheels (checked on PyPI, see `docs/VERSIONS.md`).
