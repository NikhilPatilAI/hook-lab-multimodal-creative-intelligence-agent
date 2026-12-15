# Hook Lab task runner.
# Recipes stay one-liners so they behave the same under sh, bash and cmd. Real logic lives in
# Python (scripts/ and the hooklab CLI) so every target also works on Windows (run from Git Bash).

UV ?= uv
# Docker CLI for make demo. On a machine where Docker lives in WSL: make demo DOCKER="wsl docker"
DOCKER ?= docker
PYTHON ?= python3
WEIGHTS_TAG ?= weights-v1
COMPOSE := $(DOCKER) compose
RUN := $(UV) run
VIDEO ?=
N ?= 2000

.DEFAULT_GOAL := help

.PHONY: help setup dev worker db-upgrade demo test test-fast test-integration lint format typecheck check eval-surgeon eval-text eval-voice eval-checklist eval-hook-types eval-arena eval-tier2 costs \
	fixtures perceive versions data train-tier0 train-tier1 train-tier2 eval agent-evals eval-retrieval library redteam seed demo-down demo-reset weights deploy mcp 	web-install web web-build web-check e2e openapi sample-report

help: ## List every target
	@$(RUN) python scripts/make_help.py Makefile

setup: ## Install the uv workspace and the git pre-commit hooks
	$(UV) sync --all-packages
	$(RUN) pre-commit install

dev: ## API with auto reload on http://127.0.0.1:8000 (run make worker beside it)
	$(RUN) uvicorn hooklab_api.main:app --reload --host 127.0.0.1 --port 8000

worker: ## One analysis worker pulling jobs from the Postgres queue
	$(RUN) hooklab-worker

db-upgrade: ## Apply database migrations (the API and workers also do this on start)
	$(RUN) hooklab db upgrade

test: ## Full test suite with the 80% coverage floor on hooklab_core
	$(RUN) pytest --cov --cov-report=term-missing:skip-covered

test-fast: ## Tests without the local model runs (ASR, OCR, faces)
	$(RUN) pytest -m "not slow"

test-integration: ## Integration tests only (needs HOOKLAB_DATABASE_URL)
	$(RUN) pytest -m integration

lint: ## Ruff lint plus format check
	$(RUN) ruff check .
	$(RUN) ruff format --check .

format: ## Apply ruff fixes and formatting
	$(RUN) ruff check --fix .
	$(RUN) ruff format .

typecheck: ## mypy --strict on hooklab_core and the API
	$(RUN) mypy

check: lint typecheck test ## Everything CI runs for Python

fixtures: ## Generate the synthetic test videos into tests/fixtures/generated
	$(RUN) hooklab fixtures

perceive: ## Print the timeline of a video: make perceive VIDEO=path/to/video.mp4
	$(RUN) hooklab perceive "$(VIDEO)"

versions: ## Regenerate the locked version table in docs/VERSIONS.md
	$(RUN) python scripts/gen_versions.py

web-install: ## Install the web app's npm dependencies (apps/web)
	npm --prefix apps/web ci

web: ## Web app dev server on http://127.0.0.1:3000 (run make dev and make worker beside it)
	npm --prefix apps/web run dev

web-build: ## Production build of the web app
	npm --prefix apps/web run build

web-check: ## Web lint, typecheck and unit tests
	npm --prefix apps/web run lint && npm --prefix apps/web run typecheck && npm --prefix apps/web test

e2e: ## Playwright smoke test against the running API, worker and web app
	npm --prefix apps/web run e2e

openapi: ## Export the API schema and regenerate the typed web client
	$(RUN) python scripts/export_openapi.py && npm --prefix apps/web run gen:api

sample-report: ## Regenerate the landing page sample report from the slow_start fixture
	$(RUN) python scripts/export_sample_report.py

demo: ## Whole product in DEMO_MODE with Docker Compose on CPU, seeded; prints the URL and login (needs only Docker)
	$(COMPOSE) --profile core up -d --build --wait && $(COMPOSE) --profile seed run --rm --build seed

demo-down: ## Stop the make demo stack (keeps its data)
	$(COMPOSE) --profile core --profile seed down

demo-reset: ## Stop the make demo stack and delete its database, uploads, models and demo login
	$(COMPOSE) --profile core --profile seed down --volumes

weights: ## Download the published Tier 0 and Tier 1 weights (gh with access to the repo) and install them into data/models
	gh release download $(WEIGHTS_TAG) --repo NikhilPatilAI/hook-lab-multimodal-creative-intelligence-agent -D data/weights --clobber && $(PYTHON) scripts/install_weights.py data/weights/hooklab-$(WEIGHTS_TAG).tar.gz --sums data/weights/SHA256SUMS

data: ## Download a SnapUGC subset: make data N=2000 (M3)
	@$(RUN) python scripts/milestone_gate.py M3 data

train-tier0: ## Train the interpretable LightGBM tier (M3)
	$(RUN) python ml/train/tier0.py

embed: ## Cache Tier 1 embeddings of the SnapUGC clips (hours on a laptop CPU; resumable)
	$(RUN) python ml/data/embed.py

train-tier1: ## Train Tier 1 fusion on the embedding cache and stack it on Tier 0 (needs torch)
	uv run --group train python ml/train/tier1.py && $(RUN) python ml/eval/results.py

train-tier2: ## Fine-tune the Tier 2 VLM on Kaggle T4s (pack and upload first: ml/train/kaggle_tier2.py dataset) (M6)
	$(RUN) --with kaggle python ml/train/kaggle_tier2.py push train

eval-tier2: ## Pull the Kaggle Tier 2 run, score it against the served stack, refresh RESULTS.md (M6)
	$(RUN) --with kaggle python ml/train/kaggle_tier2.py pull train && $(RUN) python ml/eval/tier2.py data/models/tier2_runs/train && $(RUN) python ml/eval/results.py

costs: ## Monthly Azure cost at 100, 1,000 and 10,000 analyses from list prices (M14)
	$(RUN) python ml/eval/costs.py

eval: ## Metrics with bootstrap CIs, writes evals/results and RESULTS.md (M3)
	$(RUN) python ml/train/tier0.py && $(RUN) python ml/eval/results.py

mcp: ## MCP server for Claude Desktop and other clients on http://127.0.0.1:8001/mcp (M8)
	$(RUN) hooklab-mcp

agent-evals: ## Recorded agent scenarios, writes evals/results/agent_scenarios (M8)
	$(RUN) python scripts/agent_scenarios.py

library: ## Build the hook library from the perceived SnapUGC train and val videos and load it (needs HOOKLAB_DATABASE_URL) (M7)
	$(RUN) python ml/data/library.py && $(RUN) hooklab library ingest data/snapugc/library.jsonl

eval-retrieval: ## Retrieval eval (cross-language matching, outcome once M3 lands), writes evals/results (M7)
	$(RUN) python scripts/eval_retrieval.py

eval-surgeon: ## Hook Surgeon acceptance and null-edit noise margin on the fixtures, writes evals/results (M9)
	$(RUN) python ml/eval/surgeon.py

eval-text: ## Script Doctor's text-only score: SROCC, interval, null-edit margin, writes the calibration asset (M10)
	$(RUN) python ml/eval/text_branch.py

eval-voice: ## Creator Voice effect on synthetic personas (style distance with vs without a voice) (M10)
	$(RUN) python ml/eval/creator_voice.py

eval-checklist: ## Measured brand checklist on the hook library, writes evals/results and the asset (M13)
	$(RUN) python ml/eval/checklist.py

eval-hook-types: ## Hook types (question, number, ...) and how each ranks in the hook library, writes evals/results and the asset (M7)
	$(RUN) python ml/eval/hook_types.py

eval-arena: ## Hook Arena Goodhart check: people vs the model, blind tests vs Creator Voice (M12)
	$(RUN) python ml/eval/arena.py

redteam: ## Prompt injection and score manipulation suite, fails on any success (M11)
	$(RUN) python scripts/redteam.py

seed: ## Seed the demo account and sample reports into the running make demo stack
	$(COMPOSE) --profile seed run --rm seed

deploy: ## Deploy to Azure Container Apps (M14)
	@$(RUN) python scripts/milestone_gate.py M14 deploy
