# Hook Lab task runner.
# Recipes stay one-liners so they behave the same under sh, bash and cmd. Real logic lives in
# Python (scripts/ and the hooklab CLI) so every target also works on Windows (run from Git Bash).

UV ?= uv
RUN := $(UV) run
VIDEO ?=
N ?= 2000

.DEFAULT_GOAL := help

.PHONY: help setup dev worker db-upgrade demo test test-fast test-integration lint format typecheck check \
	fixtures perceive versions data train-tier0 train-tier1 train-tier2 eval redteam seed deploy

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

demo: ## Start everything in DEMO_MODE with Docker Compose (M5)
	@$(RUN) python scripts/milestone_gate.py M5 demo

data: ## Download a SnapUGC subset: make data N=2000 (M3)
	@$(RUN) python scripts/milestone_gate.py M3 data

train-tier0: ## Train the interpretable LightGBM tier (M3)
	@$(RUN) python scripts/milestone_gate.py M3 train-tier0

train-tier1: ## Train the multimodal embedding fusion tier (M3)
	@$(RUN) python scripts/milestone_gate.py M3 train-tier1

train-tier2: ## Fine-tune the small VLM tier on a GPU (M6)
	@$(RUN) python scripts/milestone_gate.py M6 train-tier2

eval: ## Metrics with bootstrap CIs, writes evals/results and RESULTS.md (M3)
	@$(RUN) python scripts/milestone_gate.py M3 eval

redteam: ## Prompt injection and score manipulation suite (M11)
	@$(RUN) python scripts/milestone_gate.py M11 redteam

seed: ## Seed the demo account and sample reports (M5)
	@$(RUN) python scripts/milestone_gate.py M5 seed

deploy: ## Deploy to Azure Container Apps (M14)
	@$(RUN) python scripts/milestone_gate.py M14 deploy
