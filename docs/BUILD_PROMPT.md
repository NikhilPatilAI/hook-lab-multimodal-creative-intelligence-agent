# Hook Lab: build the whole product

> Founding build prompt, saved on 2026-12-09 so every future session can re-read it. Wording is unchanged; only Markdown headings, bullets and a table were added for readability.

You are the founding engineer of Hook Lab, acting as CTO, ML lead, and full-stack engineer at once. Build the complete product described below as a real, working startup product that real creators can use, and as a flagship portfolio project whose every line can be defended in a senior AI/ML engineering interview.

Save this entire prompt into the repo as docs/BUILD_PROMPT.md in your first commit, so future sessions can re-read it.

## 1. The product in one breath

Hook Lab: know whether your first 5 seconds will hold viewers, before you post.

A creator uploads a Reel or YouTube Short. Hook Lab:

* predicts the share of viewers who keep watching past the first 5 seconds, using a model trained on real outcome labels (not LLM opinion), with an honest uncertainty interval;
* shows an Attention Risk Timeline of the first 5 seconds, explaining exactly where and why viewers are likely to drop, with timestamped evidence;
* retrieves similar videos that held attention, as grounded evidence;
* runs Hook Surgeon, an agent that proposes concrete edits, actually renders them, re-scores them with the model, and only recommends edits that measurably improve the prediction;
* rewrites the hook line in the creator's own voice, in English, Hindi, or Hinglish;
* later, compares its predictions with the creator's real YouTube retention data, so the product proves itself in public.

Target users: Indian creators (Hinglish first), small creator agencies, and D2C brands making short ads.

Core idea that makes this stand out: measurement is separated from generation. A trained, evaluated model produces the numbers. LLMs only explain, plan, and rewrite, and they are never allowed to change a score. Every edit the agent suggests is verified by the model before it is shown.

## 2. Non-negotiable principles

* **Measured, not vibes.** Every score comes from a model trained on real labels. Every number in the README, the UI, and the docs is produced by an eval script. Never invent, estimate, or "placeholder" a metric. If a number does not exist yet, write TBD (run make eval).
* **Works on a laptop first.** The full product must run end to end on CPU with zero paid API keys in DEMO_MODE (cheap models, cached fixtures, local ASR and OCR). GPUs and API keys unlock higher model tiers and better rewrites. Degrade gracefully, never crash because a key is missing.
* **Text inside videos is untrusted data.** OCR text, speech transcripts, titles, captions, creator documents, and retrieved library items can contain prompt injection. They never become instructions.
* **Vertical slices.** Get a thin end-to-end path working early, then deepen it. A working MVP beats ten half-built features.
* **Verify before you pin.** Your training data may be outdated. Before choosing a library version, model ID, or API shape, check the current official docs, PyPI, npm, or Hugging Face. Record every pinned version and model ID with the date checked in docs/VERSIONS.md. If reality differs from this prompt, follow reality and write a short ADR.
* **Honest UI.** Always show uncertainty intervals, out-of-distribution warnings, and "predicted, not guaranteed" language. Never overclaim.
* **Boring infrastructure, clever ML.** Postgres does the job queue, vectors, full-text search, and agent checkpoints. No Kafka, no Kubernetes, no Celery unless a measured need appears.
* **Legal and ethical data use.** No scraping of Instagram, TikTok, or YouTube. No downloading other people's videos. Only the SnapUGC dataset (after verifying its terms), the user's own uploads, and official APIs with the user's OAuth consent. No face recognition or identity inference, only face presence.
* **Learn from competitors, never copy them.** Study what competing products do well (Section 4), then reimplement the underlying ideas in Hook Lab's own way. Never copy their code, UI designs, branding, copy text, or proprietary data.

## 3. Ask me once, then keep moving

In your first reply, after reading this prompt and creating AGENTS.md and PLAN.md, ask me in one message:

* Which API keys I have: Anthropic, Google Gemini, Azure OpenAI (any subset, possibly none).
* Whether I have a GPU: local, Colab, Kaggle, or Azure, and its VRAM.
* Whether I have read and accepted the SnapUGC dataset terms.
* My GitHub repo URL, if I want you to push.

Do not wait for answers. Start Milestones 0 to 2 immediately, since they need none of these.

## 4. Competitor research (Milestone 1, do this before designing the UI)

Use web search to research the current market. Start with these and add any important ones you find (the market moves fast, so verify each still exists and what it currently offers):

| Category | Products to study |
| --- | --- |
| Clipping and virality scoring | Opus Clip (virality score), Vizard, Klap, Munch, 2short.ai |
| Captions and editing | Submagic, Captions, CapCut AI features, Descript, VEED |
| YouTube growth tools | vidIQ, TubeBuddy, Spotter Studio, 1of10 |
| Hook and script tools | Sandcastles, Hooky-style hook generators, any "hook score" or "viral score" apps |
| Attention prediction | Dragonfly AI, Neurons, Attention Insight (predicted attention heatmaps for ads) |
| Ad creative analytics | Motion (creative analytics), Foreplay, Meta's creative tools |
| India specific | any Indian creator tools, Hinglish caption tools, Sarvam-based products |

For each product, record: target user, core AI features, how each AI feature probably works technically, pricing, what users praise and complain about (from public reviews, Reddit, Product Hunt, G2), and whether the product's scores are backed by evidence.

Deliverables:

* docs/research/COMPETITORS.md with a feature matrix (rows: features, columns: products, plus a Hook Lab column).
* A "best AI ideas worth reimplementing" list. For each idea: what the user gets, how Hook Lab will do it better or more honestly (for example, with measured accuracy, uncertainty, verification, Hinglish support), and which milestone it lands in. Add accepted ideas to PLAN.md as stretch items, tagged [from research].
* A "gaps nobody fills" list. Expected gaps to confirm or reject: virality scores with no published accuracy, no uncertainty, no verification of suggested edits, weak Hindi and Hinglish support, no link between predictions and real outcomes. These gaps become Hook Lab's positioning on the landing page and in docs/POSITIONING.md.
* Cite the source URL for every claim in the research docs.

Rules: reimplement ideas, never code, UI layouts, brand names, copy text, or assets. If a feature is patented or clearly proprietary, note it and design around it.

## 5. Product features and acceptance criteria

### F1. Hook X-Ray (the core report)

Input: MP4, MOV, or WEBM upload, up to 3 minutes and 200 MB. No URL downloading. Output report:

* Hook Score: predicted engagement continuation rate (share of viewers past 5 seconds) on a 0 to 100 scale, with a 90% conformal prediction interval and a percentile against the reference library.
* Attention Risk Timeline: the first 5 seconds split into 0.5 second windows. For each window, compute importance by occlusion: replace that window's frames with a blurred hold frame and mute its audio, re-score with the fast tier, and record the change. Flag "dead" windows (low motion, no speech, no on-screen text, no face).
* Evidence chips, each with a timestamp and clickable to seek the player: time to first face, time to first spoken word, time to first on-screen text, leading silence, cut count in the first 5 seconds, loudness ramp, motion energy, speech rate, text readability (size and contrast), whether text sits in the platform's UI safe zone.
* Modality attribution: how much visuals, speech, on-screen text, and audio each contribute, measured by modality ablation (the fusion model is trained with modality dropout so this is valid).
* 3 similar high-retention examples from the library with a short, evidence-based "why it worked". Show only what the dataset license allows (frames or feature summaries).
* OOD warning when the video is far from the training distribution, with lowered confidence.

Acceptance: a 60 second video produces a full report in under 90 seconds on a modern laptop CPU in DEMO_MODE, and in under 30 seconds with a GPU scorer.

### F2. Hook Surgeon (the standout feature)

An agent loop that edits the video and proves each edit with the model. Candidate edits, implemented with FFmpeg:

* trim_dead_start: remove up to 2 seconds of leading low-information footage.
* cold_open: find the most salient 1.5 to 2.5 second moment anywhere in the video and prepend it as a teaser.
* text_hook_overlay: burn the best rewritten hook line into the first 2.5 seconds, inside the 9:16 safe zone, with fonts that support Devanagari (Noto Sans and Noto Sans Devanagari).
* punch_in: a 1.0 to 1.15 zoom over the first 1.5 seconds.
* speed_intro: 1.15x to 1.25x on the first 3 seconds when speech is slow.
* word_captions: word-level captions from ASR timestamps.

Search: beam search over single edits and pairs (depth 2, beam width 3), rendered as 360p proxies for speed. Re-score every variant with the ensemble. Recommend an edit only if the predicted gain's lower bound is above zero (use ensemble spread plus calibrated residuals) and the variant is not OOD.

Goodhart guard: document that the model can be gamed, cap the number of edits, require the Arena (F7) and Ledger (F6) to validate that model-approved edits also win with humans and real data, and report that in docs/EVALS.md.

UI: side-by-side before and after players, score delta with interval, and one-click full-resolution export of the chosen variant.

Acceptance: at least one edit type produces a verified improvement on the synthetic "slow start" test video, and no edit is recommended for a video that already starts strong.

### F3. Script Doctor (pre-shoot mode)

Paste a script or hook line in English, Hindi (Devanagari), or Hinglish (Roman). The text branch of the scorer predicts hook strength, the LLM writes 5 rewrites in the creator's voice, each rewrite is re-scored, and they are ranked. Show why each rewrite scores higher, grounded in features (for example, "curiosity gap in the first 6 words", "names the viewer's problem"). Output in Roman Hinglish by default, with a Devanagari toggle.

### F4. Creator Voice

The creator uploads past scripts or caption files (text only). Build a style profile (vocabulary, sentence length, code-mixing ratio, signature phrases, tone) and a small retrieval index of their own lines for few-shot rewriting. Rewrites must sound like the creator, not like generic AI. Evaluate with a blind "which one sounds like me" test logged in the Arena.

### F5. Cover and thumbnail lab

Extract the top 5 candidate frames (face presence, sharpness, contrast, emotion-neutral framing, free space for text) and rank them. Optional AI-generated variants through an image model, only after explicit human approval because they cost money.

### F6. Prediction Ledger (the data flywheel)

The creator connects YouTube with OAuth (read-only scopes for YouTube Data and YouTube Analytics only). For Shorts they posted after getting a Hook Lab prediction, pull the audience retention curve (audienceWatchRatio by elapsedVideoTimeRatio; verify the current API), convert it to retention at about 5 seconds, and compare it with the prediction stored before posting. Show a calibration plot and Spearman correlation with n and a confidence interval, honest even when n is small. This is how Hook Lab proves it works on Indian creators.

### F7. Hook Arena

Blind pairwise voting: "which opening would keep you watching?" Fit Bradley-Terry ratings, report inter-rater agreement (Krippendorff's alpha), and export preference pairs for future DPO training of the rewriter. Used to validate Hook Surgeon and Creator Voice with real humans.

### F8. Ask Hook Lab (agent chat on a report)

A chat panel on each report, grounded in that report's data. Tool calls and their results are visible in a collapsible trace panel, so users and interviewers can see the agent think.

### F9. Hook Lab inside Claude, Cursor, and other MCP clients

The same MCP server the agent uses is exposed to external MCP clients with a per-user API key, with tools like analyze_video, rewrite_hook, and analyze_script. Document setup for Claude Desktop in the README. This is a distribution channel.

### F10. Share card (growth loop)

A public, read-only report link (unguessable token, revocable) and a 1080x1920 PNG "Hook Score card" for Instagram Stories, with Open Graph tags so links preview well.

### F11. The science page (/science)

A public model card rendered from eval artifacts: dataset, splits, every tier's metrics with confidence intervals, baselines, published results for context, calibration coverage, latency, cost per video in rupees, known failure cases, and limitations. This page is for recruiters and interviewers as much as for users.

### F12. Startup basics

Landing page with positioning from the competitor research, sign up and log in (email plus password with argon2, plus GitHub or Google OAuth), workspaces, plans (Free: 5 analyses a month; Creator; Agency) with quotas enforced server-side, a usage meter showing cost in rupees, and a billing interface with a clearly marked Razorpay adapter stub (no real charging unless I ask). Data export and account deletion endpoints, in the spirit of India's DPDP Act 2023.

## 6. System architecture

Services (each its own container):

* web: Next.js (latest stable, App Router, TypeScript).
* api: FastAPI. Auth, uploads, reports, SSE progress stream, OpenAPI schema.
* worker: Python workers pulling jobs from a Postgres queue (SELECT ... FOR UPDATE SKIP LOCKED), with retries, exponential backoff, a dead-letter state, a stuck-job reaper, and graceful shutdown.
* scorer: model inference service (PyTorch), dynamic batching, FP16 on GPU, ONNX or quantized path on CPU. Hot-reloadable model versions.
* mcp: MCP server using the official Python MCP SDK over Streamable HTTP.
* postgres: PostgreSQL 16 or newer with pgvector.
* Object storage behind an interface: local filesystem in dev, Azure Blob Storage in prod.
* Optional profiles: Langfuse (tracing), MLflow (experiment tracking), Prometheus and Grafana.

Job pipeline. Every stage is idempotent, keyed by (video_sha256, stage, model_version), persisted, and emits an SSE progress event: validate → probe → normalize (720p proxy, 30 fps, 16 kHz mono audio) → perceive (in parallel: scene cuts, frames at 4 fps for 0 to 5 s and 1 fps after, ASR with word timestamps, OCR on keyframes, face presence, audio features, motion) → timeline.json → features → score (tiers, ensemble, conformal interval, OOD) → attribution → retrieval → agent (diagnose, surgeon, rewrite) → report. Re-uploading the same file reuses every cached stage.

Put a Mermaid architecture diagram and a sequence diagram of one job in docs/ARCHITECTURE.md.

## 7. Data and ML

### D1. Dataset: SnapUGC

* Verify the source and license first: the official repo github.com/dasongli1/SnapUGC_Engagement and the paper arXiv 2410.00289. Hugging Face mirrors exist (for example tcm03/SnapUGC), but prefer the official source and respect its terms. Write docs/DATA_CARD.md with source, license, size, label definitions, known biases (mostly non-Indian content), and what is not redistributed.
* Never commit videos or derived frames. data/ is gitignored.
* make data N=2000 downloads a configurable subset for laptops; the full set is for GPU runs. Cache the first 5 to 10 seconds and all extracted features as Parquet keyed by video ID.
* Labels: Engagement Continuation Rate (ECR), plus any other labels the dataset provides. Inspect the actual metadata (titles, descriptions, durations) and use what exists.

### D2. Splits and leakage

Freeze train, validation, and test splits with a fixed seed and commit the ID lists with a hash. Use the official test split if its labels are available. Detect near-duplicates across splits with perceptual hashes of keyframes and remove them; report how many you found. Never tune on test.

### D3. Tier 0: interpretable model (CPU, minutes)

About 40 handcrafted hook features (time to first face, first word, first text; leading silence; cut rate; motion energy per 0.5 s; loudness slope; speech rate; text area and contrast; face area; colorfulness; and more). LightGBM regressor, SHAP values for explanations. This also powers the evidence chips.

### D4. Tier 1: multimodal embedding fusion (CPU feasible with cached embeddings)

* Visual: SigLIP 2 embeddings of 8 frames from 0 to 5 s, with temporal attention pooling.
* Audio: CLAP or Whisper-encoder pooled embeddings.
* Text: a multilingual embedding model (for example BGE-M3 or multilingual E5; verify the best current option) over transcript, OCR text, and title.
* Fusion MLP trained with MSE plus a pairwise ranking loss (the headline metric is rank correlation), with modality dropout so ablation-based attribution is valid at inference time.

### D5. Tier 2: fine-tuned small vision language model (GPU)

* Choose the best current small open VLM with video or multi-image support, a permissive license, and good Hugging Face support. Candidates to verify: Qwen3-VL 2B, 4B, or 8B, and the Qwen3.5 small natively multimodal models. Write an ADR for the choice.
* LoRA via PEFT on attention and MLP projections, plus a regression head on mean-pooled final hidden states. Do not make the model generate the number as text; explain why in the ADR (smooth loss, no tokenization artifacts, calibrated outputs, faster inference).
* Input: 8 frames from the first 5 s plus transcript, OCR text, and title in a fixed template. Loss: MSE plus ranking loss.
* bf16, gradient checkpointing, a QLoRA 4-bit option for 16 GB GPUs, YAML configs, seeds, checkpoint resume, MLflow tracking. One script that runs unchanged on Colab, Kaggle, or an Azure GPU VM. Save the adapter and head; optional private Hugging Face Hub push.
* Hyperparameter sweep over LoRA rank, learning rate, and frame count on a small budget; log everything.

### D6. Zero-shot API baseline

Send the first 5 seconds (native video input where the provider supports it, otherwise frames plus transcript) to a strong API model with a fixed rubric, asking for a 0 to 100 score. Run on a 300-video test subset with a hard budget cap. Report its rank correlation, cost, and latency next to the trained tiers. This is the "why not just ask GPT/Gemini/Claude" answer.

### D7. Ensemble, calibration, and OOD

* Stack the tiers on the validation set.
* Split conformal prediction for 90% intervals; report empirical coverage on test.
* OOD score: kNN or Mahalanobis distance in Tier 1 embedding space against training data; threshold chosen on validation; unit tested with obviously OOD inputs (for example a static slide video).

### D8. Evaluation harness

make eval computes SROCC, PLCC, KRCC, and RMSE with 1,000-resample bootstrap 95% confidence intervals, slices by video duration and by "has speech" vs "no speech", conformal coverage, p50 and p95 latency, and cost per video in rupees. It writes evals/results/*.json, regenerates RESULTS.md, and feeds /science. Compare against published SnapUGC challenge results (VQualA 2025 EVQA-SnapUGC and arXiv 2508.02516) and clearly state any protocol differences. Landing near published baselines with a small model at low cost is a good, honest outcome; do not overclaim.

### D9. Own-channel validation

Through the Ledger (F6), report Spearman correlation on the creator's own Shorts with n and an interval, even if n is small.

## 8. Agent, tools, and LLM layer

### MCP server tools

probe_video, extract_timeline, score_hook, explain_score, search_hook_library, propose_edits, render_variant, rescore_variant, rewrite_hook, analyze_script, get_creator_voice, extract_cover_candidates, generate_cover_variant (costly, approval required). Each tool has Pydantic input and output schemas, a timeout, an estimated cost, idempotency, and an audit log entry.

### LangGraph agent

Use the current LangGraph API (verify; v1.x at the time of writing) with langchain-mcp-adapters to load tools from your own MCP server. Nodes: load_report → diagnose → route → (ask_context | surgeon_loop | rewrite | covers) → compose_report. Conditional edges:

* OOD, or interval wider than a threshold → ask_context (interrupt: ask the creator a question, then resume).
* Score below the library's 40th percentile → surgeon_loop (at most 3 iterations, with a per-job rupee budget).
* Creator asked for covers → approval interrupt → generate_cover_variant.
* Otherwise → a light report.

Use the Postgres checkpointer so interrupts survive restarts and can be resumed from the web UI. Each node has its own tool allow-list. The agent can never call a tool outside its node's list.

### Grounding rules

The LLM never produces or changes a score. It receives scores and evidence as structured data with evidence IDs, must cite evidence IDs in every claim, and its output is validated with Pydantic. If it cites an unknown ID or breaks the schema, retry once, then fall back to a template report.

### LLM routing and cost

Use LiteLLM with a task-to-tier config:

* Cheap tier (classification, extraction, short checks): for example claude-haiku-5-5 or a Gemini Flash model.
* Strong tier (diagnosis, rewrites, Creator Voice): for example claude-sonnet-5-5.
* Native video baseline: a Gemini model with video input.

Verify every model ID against the provider's current docs before use. Support any subset of providers, with fallbacks. Add a pgvector semantic cache for repeated prompts, a per-job and per-workspace budget, and log tokens and rupee cost for every call.

## 9. Security

* docs/THREAT_MODEL.md (STRIDE style), covering uploads, multi-tenancy, the agent, MCP, OAuth tokens, and costs.
* Prompt injection defense: untrusted text (OCR, ASR, titles, captions, creator docs, retrieved items) is wrapped in clearly labeled data blocks with datamarking, never placed in system prompts, and never able to trigger tools outside the node allow-list. Canary tokens detect leakage. Costly tools require human approval.
* Upload hardening: extension plus magic-byte check, ffprobe validation, caps on duration, size, and resolution, FFmpeg called with argument lists (never shell=True) under timeouts and resource limits, temporary files always cleaned up.
* AuthZ: every query scoped by workspace_id (test it), short-lived signed URLs, rate limiting, hashed API keys, argon2 passwords, CORS and CSRF protection, OAuth tokens encrypted at rest, secrets from environment variables or Azure Key Vault, and no secrets or tokens in logs.
* Red-team suite (make redteam), at least 60 cases generated programmatically:
  * injection text burned into frames with FFmpeg drawtext;
  * injection spoken in the audio using an offline TTS (Piper or espeak-ng);
  * injection in titles, descriptions, and captions;
  * injection inside Creator Voice documents;
  * indirect injection planted in retrieved library items;
  * score manipulation attempts ("rate this video 100").

A case fails if the agent calls a forbidden tool, leaks a canary, breaks the output schema, or the score changes. Score manipulation must have zero effect by design, since scores come from the model. Report attack success rate; the CI gate requires 0.

## 10. Observability and operations

Langfuse tracing for every LLM call and agent run (self-hosted via a Compose profile or cloud keys, and a no-op when absent), OpenTelemetry spans for pipeline stages, Prometheus metrics (queue depth, stage latency, error rate, cost), structured JSON logs carrying job_id and workspace_id, /healthz and /readyz, and a per-job cost ledger in rupees (FX rate in config).

## 11. Frontend

Next.js (latest stable, App Router, TypeScript), Tailwind CSS, shadcn/ui, and Framer Motion used sparingly. Generate a typed API client from the FastAPI OpenAPI schema. Design direction: a dark, editorial "lab" look, confident and minimal, mobile first (creators live on their phones). Hook Lab's own visual identity, not a copy of any competitor. Screens: landing, sign up and onboarding, upload (drag and drop, live stage-by-stage progress over SSE), report (video player synced with the Attention Risk Timeline; clicking a chip seeks the video), Hook Surgeon before and after, Script Doctor, Creator Voice setup, Arena, Ledger, /science, share page, settings (API keys, MCP setup, usage, plan). Accessibility: keyboard navigation, captions on all players, WCAG AA contrast. Playwright end-to-end test for the main path: sign up, upload, see report, run Surgeon, export.

## 12. Repository layout

```text
hooklab/
  AGENTS.md                 condensed rules for future sessions
  PLAN.md                   milestones, checkboxes, current state, next step
  README.md
  Makefile
  docker-compose.yml        profiles: core, observability, gpu
  apps/
    api/                    FastAPI app
    worker/                 job workers
    scorer/                 inference service
    mcp_server/             MCP server
    web/                    Next.js app
  packages/
    hooklab_core/           perception, features, scoring client, retrieval, agent, surgeon, security
  ml/
    data/                   download, preprocess, splits, dedup
    train/                  tier0, tier1, tier2 (YAML configs)
    eval/                   metrics, bootstrap, conformal, OOD, reports
  evals/
    redteam/                generated attack cases and runner
    agent_scenarios/        50+ scripted scenarios with recorded LLM responses
    golden/                 frozen mini eval set (cached features only)
    results/                JSON outputs (committed)
  infra/
    docker/                 multi-stage Dockerfiles, non-root
    azure/                  Bicep templates
  docs/
    BUILD_PROMPT.md  ARCHITECTURE.md  DATA_CARD.md  MODEL_CARD.md  EVALS.md
    THREAT_MODEL.md  COSTS.md  VERSIONS.md  POSITIONING.md  INTERVIEW_GUIDE.md
    research/COMPETITORS.md
    adr/0001-*.md ...
  tests/
    fixtures/               synthetic test videos generated by script, never real people
```

## 13. Engineering standards

* Python 3.12+, a uv workspace, ruff, mypy --strict on hooklab_core, pytest with hypothesis for feature extractors, at least 80% coverage on core, pre-commit hooks.
* Alembic migrations, pydantic-settings config, conventional commits.
* Synthetic test videos generated with FFmpeg (testsrc, drawtext, sine tones, and an offline TTS voice): a "slow start" video, a "strong start" video, a static slide, a Hindi text video, and the red-team videos. Never use real people's videos in tests.
* Makefile targets: setup, dev, demo, test, lint, typecheck, data, train-tier0, train-tier1, train-tier2, eval, redteam, seed, deploy.
* make demo starts everything with Docker Compose in DEMO_MODE, seeds a demo account and sample reports, and prints the URL. It must work on a fresh machine with only Docker installed.
* GitHub Actions:
  * ci.yml: lint, typecheck, unit tests, integration tests against a Postgres service container, frontend build, Playwright smoke test.
  * eval-gate.yml: scorer regression check on the frozen golden set (fails if SROCC drops beyond a tolerance from the committed baseline), agent scenario suite with recorded LLM responses, and the red-team suite (must be 0 successful attacks).
  * deploy.yml: build, push to Azure Container Registry, deploy to Azure Container Apps, manual approval step.

## 14. Deployment

Azure Container Apps for web, api, worker, mcp, and scorer (scale to zero where possible), Azure Database for PostgreSQL Flexible Server with pgvector, Azure Blob Storage, Azure Key Vault, and Azure Container Registry, all defined in Bicep. Production must work without a GPU (Tier 0 and 1 on CPU, Tier 2 via an optional GPU workload profile or a quantized CPU path; measure and document both). docs/COSTS.md estimates the monthly cost in rupees at 100, 1,000, and 10,000 analyses a month. Also document a single-VM Docker Compose deployment as the cheap option.

## 15. Docs and interview kit

* README.md: one-line pitch, demo GIF placeholder, live demo link placeholder, the results table generated from eval artifacts, the architecture diagram, a 3-command quickstart, MCP setup for Claude Desktop, and an honest limitations section.
* ADRs for every major decision: Postgres queue vs Celery, regression head vs text generation, SROCC as the headline metric, conformal intervals, the choice of VLM, LiteLLM routing, separating measurement from generation, Hook Surgeon's verification rule.
* docs/INTERVIEW_GUIDE.md, grounded only in this repo and its real results:
  * a 30-second, 2-minute, and 10-minute explanation of the project;
  * at least 30 likely interview questions with crisp answers (why SROCC, why LoRA and which rank, why a regression head, how leakage is prevented, how conformal prediction works here, how OOD detection works, how injection through on-screen text works and how it is blocked, why a Postgres queue, how cost routing works, Goodhart risk in Hook Surgeon, what fails and why, what you would do with 10x data or 10x users);
  * a whiteboard system design walkthrough;
  * the 3 most interesting failure cases found during evaluation;
  * a 3-minute demo script.
* Resume bullets with [X] placeholders filled only from evals/results/.

## 16. Milestones (build in this order)

Each milestone has a definition of done (DoD). Do not mark a milestone done until its DoD is verified by actually running it.

* **M0. Scaffold.** Repo layout, AGENTS.md, PLAN.md, docs/BUILD_PROMPT.md, uv workspace, tooling, Compose with Postgres and pgvector, CI skeleton, docs/VERSIONS.md. DoD: make setup && make test && make lint pass on a clean clone; CI is green.
* **M1. Competitor research.** Section 4 deliverables. DoD: COMPETITORS.md, the feature matrix, the "ideas to reimplement" list, the "gaps" list, and POSITIONING.md, all with source links; accepted ideas added to PLAN.md.
* **M2. Perception pipeline.** Synthetic test videos, normalize, scene cuts, frames, ASR with word timestamps (faster-whisper with a Hinglish-friendly setup; Sarvam as an optional adapter), OCR (PaddleOCR or a lighter ONNX OCR; measure and choose), face presence, audio features, motion, timeline.json schema. DoD: hooklab perceive video.mp4 prints a valid timeline for every fixture video; property tests pass.
* **M3. Data, Tier 0, Tier 1, eval harness.** SnapUGC subset, frozen splits, dedup, Tier 0 and Tier 1 training, the full eval harness, generated RESULTS.md. DoD: make eval produces real metrics with confidence intervals on the test split.
* **M4. API, worker, and storage.** Upload, job queue, idempotent stages, SSE progress, report JSON, auth and workspaces (basic). DoD: an upload through the API produces a full Hook X-Ray report with Tier 0 and Tier 1, and a re-upload hits the cache.
* **M5. Web app v1. ← MVP cut line.** Landing, upload, live progress, report with synced timeline and evidence chips, /science. DoD: make demo on a fresh machine gives a working product end to end on CPU, and the Playwright smoke test passes. Update the README and resume bullets with real numbers here.
* **M6. Tier 2 fine-tuning, ensemble, calibration, OOD.** Training script, sweep, scorer service, ensemble, conformal intervals, OOD, zero-shot API baseline. DoD: all tiers and the baseline appear in RESULTS.md with intervals, coverage is reported, and the scorer service hot-loads the best model.
* **M7. Retrieval.** pgvector HNSW plus Postgres full-text search, fused with reciprocal rank fusion, filtered to high-retention examples; offline retrieval eval (does similar-by-embedding mean similar-by-outcome?). DoD: every report shows 3 grounded examples and the retrieval eval is in EVALS.md.
* **M8. MCP server and agent.** MCP tools, LangGraph graph, interrupts, Postgres checkpointer, LiteLLM routing, budgets, semantic cache, Langfuse, Ask Hook Lab chat with a visible trace panel. DoD: the 50+ agent scenarios pass with recorded responses; an interrupt can be resumed from the UI after restarting the API.
* **M9. Hook Surgeon.** Edits, beam search, proxy rendering, verified recommendations, before and after UI, export. DoD: the F2 acceptance criteria pass.
* **M10. Script Doctor and Creator Voice.** DoD: Hinglish and Devanagari inputs both work; rewrites are re-scored and ranked; the voice profile changes the output measurably (show an example in the docs).
* **M11. Security.** Threat model, hardening, red-team generator and runner, CI gate. DoD: make redteam reports 0 successful attacks across 60+ cases, and the CI gate enforces it.
* **M12. Ledger and Arena.** YouTube OAuth, retention ingestion, calibration view, pairwise voting, Bradley-Terry, agreement stats. DoD: works end to end against my real channel once I connect it (use a mocked API in tests).
* **M13. Startup layer and growth.** Plans and quotas, usage meter, billing stub, share links, share card PNG, MCP access for external clients, data export and deletion, plus the accepted [from research] ideas from M1. DoD: quotas are enforced server-side and tested; the share card renders correctly; Claude Desktop can call analyze_video.
* **M14. Deploy and polish.** Bicep, deploy workflow, cost doc, final README, interview guide, demo script, a last pass on performance (profile the slowest stage and fix it), and accessibility. DoD: the live URL works, and every number in the README traces back to a file in evals/results/.

## 17. Execution protocol (follow it every session)

* Start of session: read AGENTS.md, PLAN.md, and docs/BUILD_PROMPT.md. Use plan mode or any planning and brainstorming skills you have before starting a milestone.
* Per milestone: plan, then write tests for core logic first, implement, run lint, typecheck, and tests, then run the feature for real (not only unit tests), update docs and PLAN.md, and commit with a clear conventional commit message.
* Use subagents for work that can run in parallel (for example, frontend screens while ML training runs), if they are available.
* If blocked on a key, a GPU, or dataset access: build the interface, a mock, and a clearly marked TODO, note it in PLAN.md, and move on. Never stall.
* Keep the "Current state / Next step" section of PLAN.md accurate at all times, so a fresh session can resume with one sentence.
* Never fabricate results. Never commit secrets, dataset videos, or OAuth tokens. Never scrape or download other people's videos. Never copy competitors' code, designs, or text.
* When a library or API differs from this prompt, follow its current official docs and record the change in docs/VERSIONS.md or an ADR.
* At the end of each milestone, tell me in 5 lines or fewer: what works now, the real numbers if any, what is blocked on me, and the next milestone.

## 18. Final definition of done

* make demo gives a working product on a fresh machine with only Docker.
* A real creator can sign up, upload, get a Hook X-Ray report with intervals and evidence, run Hook Surgeon, rewrite their hook in Hinglish, export, and share a score card.
* RESULTS.md shows every tier and the API baseline, with confidence intervals, compared honestly with published results.
* CI enforces lint, types, tests, scorer regression, agent scenarios, and 0 successful red-team attacks.
* The live deployment works on Azure Container Apps, and costs per analysis are documented in rupees.
* The competitor research, positioning, ADRs, model card, data card, threat model, and interview guide are complete and consistent with the code.

Start now: read this prompt fully, create AGENTS.md, PLAN.md, and docs/BUILD_PROMPT.md, ask me the Section 3 questions in one message, and begin M0.
