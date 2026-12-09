# Versions

Every pinned version, model ID and image, with the date it was checked against its official source (PyPI, npm, Hugging Face, Docker Hub, GitHub releases). Exact Python pins live in `uv.lock`; the table below is generated from it.

## Python packages

<!-- BEGIN GENERATED: python -->
Locked by `uv.lock`, regenerated 2026-12-09 with `make versions`.

| Package | Locked version | Declared by |
| --- | --- | --- |
| fastapi | 0.166.0 | hooklab-api |
| httpx2 | 2.18.1 | hooklab |
| hypothesis | 6.170.35 | hooklab |
| jsonschema | 4.26.0 | hooklab |
| mypy | 2.4.1 | hooklab |
| numpy | 2.5.5 | hooklab-core |
| pre-commit | 4.7.0 | hooklab |
| psycopg | 3.3.10 | hooklab |
| pydantic | 2.14.4 | hooklab-core |
| pydantic-settings | 2.16.4 | hooklab-core |
| pytest | 9.2.0 | hooklab |
| pytest-cov | 7.1.0 | hooklab |
| pytest-timeout | 2.4.0 | hooklab |
| ruff | 0.17.6 | hooklab |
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

## Containers and CI

| Item | Version | Checked | Source |
| --- | --- | --- | --- |
| Postgres with pgvector | `pgvector/pgvector:1.0.0-pg17` | 2026-12-09 | Docker Hub tags; pg17 chosen for parity with Azure Flexible Server |
| actions/checkout | v7 (v7.0.1) | 2026-12-09 | GitHub releases |
| astral-sh/setup-uv | v10 (v10.4.2) | 2026-12-09 | GitHub releases |
| actions/cache | v6 (v6.1.0) | 2026-12-09 | GitHub releases |
| pre-commit-hooks | v6.0.0 | 2026-12-09 | GitHub releases |

## Models

None pinned yet. Perception models are added in M2 with their Hugging Face repo and revision.
