# Versions

Every pinned version, model ID and image, with the date it was checked against its official source (PyPI, npm, Hugging Face, Docker Hub, GitHub releases). Exact Python pins live in `uv.lock`; the table below is generated from it.

## Python packages

<!-- BEGIN GENERATED: python -->
Locked by `uv.lock`, regenerated 2026-12-10 with `make versions`.

| Package | Locked version | Declared by |
| --- | --- | --- |
| alembic | 1.20.1 | hooklab-core |
| argon2-cffi | 25.1.0 | hooklab-core |
| cryptography | 51.0.1 (PyPI latest, 2026-12-12) | hooklab-core |
| fastapi | 0.166.0 | hooklab-api |
| faster-whisper | 1.2.1 | hooklab-core |
| httpx2 | 2.18.1 | hooklab |
| huggingface-hub | 2.6.0 | hooklab-core |
| hypothesis | 6.170.35 | hooklab |
| jsonschema | 4.26.0 | hooklab |
| langfuse | 5.3.0 | hooklab-core |
| langgraph | 1.2.25 | hooklab-core |
| langgraph-checkpoint-postgres | 3.2.1 | hooklab-core |
| litellm | 1.112.1 | hooklab-core |
| mcp | 2.3.0 | hooklab-core |
| mypy | 2.4.1 | hooklab |
| numpy | 2.5.5 | hooklab-core |
| onnxruntime | 1.32.0 | hooklab-core |
| opencv-python-headless | 5.1.0.95 | hooklab-core |
| pillow | 13.0.0 | hooklab-core |
| piper-tts | 1.9.0 | hooklab-core |
| pre-commit | 4.7.0 | hooklab |
| psycopg | 3.3.10 | hooklab-core |
| psycopg-pool | 3.3.4 | hooklab-core |
| pydantic | 2.14.4 | hooklab-core |
| pydantic-settings | 2.16.4 | hooklab-core |
| pytest | 9.2.0 | hooklab |
| pytest-cov | 7.1.0 | hooklab |
| pytest-timeout | 2.4.0 | hooklab |
| python-multipart | 0.0.34 | hooklab-api |
| rapidocr | 3.10.1 | hooklab-core |
| ruff | 0.17.6 | hooklab |
| sqlalchemy | 2.1.10 | hooklab-core |
| tokenizers | 0.23.3 | hooklab-core |
| typer | 0.29.3 | hooklab-core |
| uvicorn | 0.56.0 | hooklab-api |
<!-- END GENERATED: python -->

## Toolchain

| Tool | Version | Checked | Source |
| --- | --- | --- | --- |
| Python | 3.13 (floor 3.12) | 2026-12-09 | local 3.13.12; every planned library ships cp313 wheels on PyPI |
| uv | 0.13.13 | 2026-12-09 | PyPI `uv`, also pinned in `.github/workflows/ci.yml` |
| uv_build backend | >=0.13,<0.14 | 2026-12-09 | PyPI `uv-build` 0.13.13 |
| ffmpeg / ffprobe | 8.0.1 local (gyan.dev full build); Ubuntu 24.04 apt in CI | 2026-12-09 | local `ffmpeg -version` |
| GNU make | 4.4.1 local (winget `ezwinports.make`) | 2026-12-09 | winget |

## Web app (npm, `apps/web`)

Exact pins in `apps/web/package.json` and `package-lock.json`. Checked against npm on 2026-12-09.

| Package | Version | Notes |
| --- | --- | --- |
| Node.js | 22.23.2 local | npm 11.5.1 |
| next | 16.5.1 | App Router; `eslint-config-next` 16.5.1 (flat config) |
| react, react-dom | 19.3.1 | |
| typescript | 5.9.3 | 7.0.2 is latest, but openapi-typescript 7 needs ^5 and eslint-config-next needs <6.1 (ADR 0007) |
| eslint | 9.39.5 | 10 is latest, but the import, jsx-a11y and react plugins in eslint-config-next do not support it yet |
| tailwindcss, @tailwindcss/postcss | 4.3.5 | |
| openapi-typescript | 7.13.0 | generates `src/lib/api/schema.d.ts` from `openapi.json` |
| openapi-fetch | 0.17.0 | typed client |
| vitest | 5.1.2 | unit tests; needs the `@rolldown/binding-*` optional deps recorded in the lockfile |
| @playwright/test | 1.65.2 | smoke test runs in the Edge that ships with Windows (`channel: msedge`); CI uses Playwright's own Chromium |
| @axe-core/playwright | 4.14.1 (npm latest, checked 2026-12-12) | WCAG 2.2 AA audit of public and signed-in screens at 1440 and 390 px in CI (`e2e/a11y.spec.ts`) |
| geist | 1.9.2 | self-hosted Geist Sans and Mono (body, controls, data) |
| Unbounded (font files) | Google Fonts, variable 200 to 900, latin and latin-ext WOFF2 | display face for headings, fetched 2026-12-10, `apps/web/src/fonts`, SIL OFL 1.1 |
| lucide-react | 1.89.0 | icons |
| clsx, tailwind-merge, class-variance-authority | 2.1.1, 3.7.3, 0.7.1 | shadcn-style class helpers |
| server-only | 0.0.1 | keeps session and config modules out of client bundles |

## Containers and CI

| Item | Version | Checked | Source |
| --- | --- | --- | --- |
| Postgres with pgvector | `pgvector/pgvector:1.0.0-pg17` | 2026-12-09 | Docker Hub tags; pg17 chosen for parity with Azure Flexible Server |
| Python base image | `python:3.13-slim` (Python 3.13.18, Debian 13, ffmpeg 7.1.6 from Debian) | 2026-12-11 | Docker Hub; `infra/docker/python.Dockerfile` |
| Node base image | `node:22-slim` (Node 22.24) | 2026-12-11 | Docker Hub; `infra/docker/web.Dockerfile` |
| uv image | `ghcr.io/astral-sh/uv:0.13.13` | 2026-12-11 | GitHub Container Registry, same uv as CI |
| Docker Engine, Compose | 29.1.3 and 2.40.3 (dev laptop, WSL); 29.10.2 and v5.8.1 (fresh VM test) | 2026-12-11 | Docker apt repository |
| actions/checkout | v7 (v7.0.1) | 2026-12-09 | GitHub releases |
| astral-sh/setup-uv | v10 (v10.4.2) | 2026-12-09 | GitHub releases |
| actions/cache | v6 (v6.1.0) | 2026-12-09 | GitHub releases |
| pre-commit-hooks | v6.0.0 | 2026-12-09 | GitHub releases |
| actions/setup-node | v7 (v7.2.0), Node 22 | 2026-12-12 | GitHub releases; `web` and `a11y` CI jobs |
| actions/upload-artifact | v7 (v7.0.2) | 2026-12-12 | GitHub releases; perf workflow |

## Models

Every model file is fetched once into the cache (`HOOKLAB_CACHE_DIR`, default `%LOCALAPPDATA%\hooklab` on Windows), into a plain folder named after the repository and commit, and verified before use (ADR 0005). Checked 2026-12-09.

| Use | Model | Source and pin | Integrity check |
| --- | --- | --- | --- |
| ASR (default) | Whisper small, CTranslate2 int8 | HF `Systran/faster-whisper-small` @ `536b0662742c02347bc0e980a01041f333bce120` | complete snapshot marker |
| ASR (CI, slow machines) | Whisper tiny | HF `Systran/faster-whisper-tiny` @ `d90ca5fe260221311c53c58e660288d3deb8d356` | complete snapshot marker |
| ASR (option) | Whisper base | HF `Systran/faster-whisper-base` @ `ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66` | complete snapshot marker |
| Voice activity | Silero VAD | bundled inside faster-whisper 1.2.1 | package hash in `uv.lock` |
| ASR (optional, paid) | Sarvam `saaras:v4`, `codemix` mode | REST API, no local file | `TODO(blocked)`: needs a key |
| Text detection | PP-OCRv6 det small (multilingual) | RapidOCR 3.10.1 model list (ModelScope v3.10.0), `PP-OCRv6_det_small.onnx` | SHA-256 `090f04abcd9d9a7498bc4ebf677e4cb9bdce1fe4197ddb7e529f1ef44e1ff94f` |
| Text recognition (Latin) | PP-OCRv5 rec mobile `en` | same, `en_PP-OCRv5_rec_mobile.onnx` | SHA-256 `c3461add59bb4323ecba96a492ab75e06dda42467c9e3d0c18db5d1d21924be8` |
| Text recognition (Devanagari) | PP-OCRv5 rec mobile `devanagari` | same, `devanagari_PP-OCRv5_rec_mobile.onnx` | SHA-256 `d6f0a906580e3fa6b324a318718f1f31f268b6ea8ef985f91c2012a37f52c91e` |
| Face presence | YuNet 2023mar | HF `opencv/face_detection_yunet` @ `3cc26e7f1014a5ee5d74a42acee58bafc9d0a310`, `face_detection_yunet_2023mar.onnx` | SHA-256 `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4` |
| Text embeddings (retrieval, semantic cache) | multilingual-e5-small (MIT, 384 dims), official ONNX export, fp32 | HF `intfloat/multilingual-e5-small` @ `614241f622f53c4eeff9890bdc4f31cfecc418b3`, `onnx/model.onnx` and `onnx/tokenizer.json` (checked 2026-12-10) | SHA-256 `ca456c06b3a9505ddfd9131408916dd79290368331e7d76bb621f1cba6bc8665` (model), `0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39` (tokenizer) |
| Fixture speech (tests only) | Piper `en_US-libritts_r-medium` | HF `rhasspy/piper-voices` @ `7e394cbe8861b97c4b4bccbae60f2ce57dcd916f` | SHA-256 `10bb85e071d616fcf4071f369f1799d0491492ab3c5d552ec19fb548fac13195` (model), git blob `f877428b44f80af0017343815f453d7830a22864` (config) |
| Fixture fonts (committed) | Noto Sans Bold, Noto Sans Devanagari Bold (static Bold cut) | `google/fonts` @ `1179807583d55291a13604e30b6affd988d08bb4`, built by `scripts/build_fonts.py` | source SHA-256 checked in the script; OFL 1.1 |

## Agent and LLM (M8)

| Item | Version or ID | Checked | Source and notes |
| --- | --- | --- | --- |
| mcp | 2.3.0 | 2026-12-10 | PyPI; `MCPServer` over Streamable HTTP. `langchain-mcp-adapters` 0.3.2 still pins `mcp<2`, so it is not used (ADR 0008) |
| langgraph | 1.2.25 | 2026-12-10 | PyPI; sync graphs, `interrupt` and `Command(resume=...)` |
| langgraph-checkpoint-postgres | 3.2.1 | 2026-12-10 | PyPI; sync `PostgresSaver` on a psycopg-pool `ConnectionPool`; owns its own tables |
| litellm | 1.112.1 | 2026-12-10 | PyPI; imported lazily, only models with a key and a price are routed to |
| langfuse | 5.3.0 | 2026-12-10 | PyPI; `start_observation`, no-op without keys, sends ids, tokens and costs only |
| Cheap tier | `claude-haiku-5-5` | 2026-12-10 | Anthropic model table: $0.10 input, $0.50 output per million tokens for prompts of 100K tokens or fewer ($0.50 and $2.50 above; Hook Lab prompts are far below that) |
| Strong tier | `claude-sonnet-5-5` | 2026-12-10 | Anthropic model table: $2 input, $10 output per million tokens |
| USD to INR | 85 | n/a | operator setting `HOOKLAB_USD_INR` for the rupee ledger, not a measured rate |
| pgvector column | `vector(n)` declared in `db/tables.py` | 2026-12-10 | no Python client library; the extension ships with the Postgres image |
| mcp-remote (docs only) | 0.18.1 | 2026-12-10 | npm; bridges Claude Desktop to the HTTP MCP server. Not a dependency; referenced in the setup text on `/api-keys` |

## Perception runtime

| Package | Version | Checked | Notes |
| --- | --- | --- | --- |
| faster-whisper | 1.2.1 | 2026-12-09 | CTranslate2 4.9.2 |
| rapidocr | 3.10.1 | 2026-12-09 | ONNX Runtime 1.32.0 |
| opencv-python-headless | 5.1.0.95 | 2026-12-09 | core dependency; OpenCV 5 has `FaceDetectorYN` but no `CascadeClassifier` |
| huggingface-hub | 2.6.0 | 2026-12-09 | downloads into plain folders (`local_dir`), see ADR 0005 |
| piper-tts | 1.9.0 | 2026-12-09 | `synth` extra, fixtures only |
| pillow | 13.0.0 | 2026-12-10 | `synth` extra; its wheel bundles raqm 0.11.0, FriBiDi 1.0.16 and HarfBuzz 14.5.0 (read from `PIL.features` on this laptop), used to draw shaped Devanagari captions |

## Training and models (M3)

| Item | Version | Checked | Notes |
| --- | --- | --- | --- |
| lightgbm | 4.7.0 | 2026-12-11 | `model` extra; TreeSHAP via `pred_contrib`, no `shap` package |
| scipy | 1.18.1 | 2026-12-11 | `model` extra; Spearman, Pearson, Kendall |
| SigLIP 2 vision tower, `onnx-community/siglip2-base-patch16-224-ONNX` | rev `dedd1e3`, `onnx/vision_model.onnx` (fp32, SHA-256 pinned) | 2026-12-11 | Apache-2.0, export of `google/siglip2-base-patch16-224`; Tier 1 frames |
| Whisper-small encoder (`Systran/faster-whisper-small`, already pinned) | rev `536b066`, int8 | 2026-12-11 | Tier 1 audio embedding, 10 s window (ADR 0011) |
| torch (CPU build, `download.pytorch.org/whl/cpu`) | 2.15.0+cpu | 2026-12-11 | `train` dependency group only; never in CI or app images |
| Azure OpenAI deployment `gpt-6-sol` | model version 2026-09-22, API 2024-10-21 | 2026-12-10 | eastus2, $2 in and $10 out per 1M tokens (Azure retail prices API) |
| astral-sh/setup-uv | v10.4.2 | 2026-12-10 | CI; no floating `v10` tag exists |
| Docker Engine (WSL Ubuntu, apt) | 29.1.3, Compose 2.40.3 | 2026-12-10 | local `make demo` |
| Azure VM for perception | Standard_F64as_v6, Ubuntu 24.04 | 2026-12-11 | eastus2, sponsorship credits, $4.371 per hour list |

## Tier 2 (M6, ADR 0016; Kaggle only, never in the lock file or an image)

| Item | Version | Checked | Notes |
| --- | --- | --- | --- |
| `Qwen/Qwen3-VL-2B-Instruct` (chosen) | rev `89644892e4d85e24eaac8bacfd4f463576704203` | 2026-12-12 | Apache-2.0, Hugging Face |
| `Qwen/Qwen3.5-2B` (probed) | rev `15852e8c16360a2fea060d615a32b45270f8a8fc` | 2026-12-12 | Apache-2.0; no fast linear attention kernel on a T4 |
| `Qwen/Qwen3.5-0.8B` (probed) | rev `2fc06364715b967f1860aea9cf38778875588b17` | 2026-12-12 | Apache-2.0 |
| transformers | 5.27.1 | 2026-12-12 | pip installed in the Kaggle kernel by `ml/train/tier2.py` |
| peft | 0.22.0 | 2026-12-12 | LoRA |
| torchvision | 0.29.2 | 2026-12-12 | needed by the Qwen3-VL processor; matches torch 2.15.0 for the local CPU smoke |
| kaggle (CLI) | 2.2.5 | 2026-12-12 | `uv run --with kaggle`; GPU T4 x2, private dataset and kernels |

## Deployment (M14, ADR 0017; compiled, not deployed)

| Item | Version | Checked | Notes |
| --- | --- | --- | --- |
| Bicep CLI | 0.46.1 | 2026-12-12 | `az bicep build` with no warnings (0.49.2 is out) |
| `Microsoft.App/containerApps` | API 2025-01-01 | 2026-12-12 | needed for `scale.cooldownPeriod` |
| `Microsoft.App/managedEnvironments` | API 2024-03-01 | 2026-12-12 | workload profiles, custom virtual network |
| `Microsoft.DBforPostgreSQL/flexibleServers` | API 2024-08-01, Postgres 16, B1ms | 2026-12-12 | private subnet, `azure.extensions` VECTOR, PG_TRGM |
| azure/login | v3 (v3.1.0, 2026-09-10) | 2026-12-12 | OIDC |
| docker/setup-buildx-action, docker/build-push-action | v4 (4.4.1), v7 (7.4.0) | 2026-12-12 | deploy workflow |
| Azure Retail Prices API | Central India, INR | 2026-12-12 | inputs to `ml/eval/costs.py` |

## Outside APIs not yet connected

| API | What is used | Checked | Notes |
| --- | --- | --- | --- |
| Instagram API media insights | `reels_skip_rate` on `REELS` media: share of initial views skipped in the first 3 s, "estimated and in development", added 2025-12-03 | 2026-12-13 | Meta developer docs and changelog. `ledger/instagram.py` only; TODO(blocked): no Meta app, so the Graph API version is not pinned |

## Benchmark only (never in the lock file)

| Package | Version | Checked | Notes |
| --- | --- | --- | --- |
| kaggle (CLI) | 2.2.5 | 2026-12-11 | PyPI, released 2026-10-22; run with `uv tool run --from kaggle==2.2.5 --with six` because it imports `six` without declaring it. Token in `%USERPROFILE%\.kaggle\kaggle.json` (legacy key, created 2026-12-11) |
| paddleocr | 3.8.0 | 2026-12-09 | run by `scripts/ocr_benchmark.py` in an isolated `uv run --isolated` environment |
| paddlepaddle | 3.3.1 | 2026-12-09 | CPU wheel for cp313 win_amd64 on PyPI |
