# Hook Lab Python services: one image for the API, the worker and the MCP server (they share
# hooklab_core and differ only in the command), plus a separate seed image for `make demo`.
#
#   docker build -f infra/docker/python.Dockerfile --target app  -t hooklab-python .
#   docker build -f infra/docker/python.Dockerfile --target seed -t hooklab-seed .
#
# Multi-stage and non-root. Model weights are not baked in: pinned files are fetched on first use
# into the /models volume (hooklab_core.model_store checks every sha256). Trained Tier 0 and Tier 1
# weights are never in the image; Compose mounts them read-only when they exist on the host.

ARG PYTHON_IMAGE=python:3.13-slim
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.13.13

FROM ${UV_IMAGE} AS uv

# Runtime libraries only: FFmpeg for every media read, libgomp for LightGBM and ONNX Runtime.
FROM ${PYTHON_IMAGE} AS base
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg libgomp1 \
    && rm -rf /var/lib/apt/lists/*
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/opt/venv/bin:$PATH

FROM base AS builder
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv
WORKDIR /src
# Third-party dependencies first, from the lock alone, so code edits do not reinstall them.
COPY pyproject.toml uv.lock ./
COPY packages/hooklab_core/pyproject.toml packages/hooklab_core/README.md packages/hooklab_core/
COPY apps/api/pyproject.toml apps/api/README.md apps/api/
COPY apps/worker/pyproject.toml apps/worker/README.md apps/worker/
COPY apps/mcp_server/pyproject.toml apps/mcp_server/README.md apps/mcp_server/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-default-groups --all-packages --no-install-workspace
COPY packages/hooklab_core packages/hooklab_core
COPY apps/api apps/api
COPY apps/worker apps/worker
COPY apps/mcp_server apps/mcp_server
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-default-groups --all-packages --no-editable

# The seed adds Piper TTS (GPL-3.0, run as a separate process) to render the sample videos.
FROM builder AS seed-builder
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-default-groups --group demo-seed --all-packages --no-editable

FROM base AS runtime-base
RUN useradd --create-home --uid 10001 hooklab \
    && mkdir -p /app/data/models /data/storage /models \
    && chown -R hooklab:hooklab /app /data /models
WORKDIR /app
ENV HOOKLAB_STORAGE_DIR=/data/storage \
    HOOKLAB_CACHE_DIR=/models \
    HOOKLAB_TIER0_MODEL_DIR=/app/data/models/tier0 \
    HOOKLAB_TIER1_MODEL_DIR=/app/data/models/tier1 \
    HOOKLAB_DEMO_MODE=true

FROM runtime-base AS app
COPY --from=builder /opt/venv /opt/venv
USER hooklab
EXPOSE 8000 8001
CMD ["uvicorn", "hooklab_api.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM runtime-base AS seed
# Pillow draws the Devanagari captions with raqm, which loads FriBiDi at run time.
USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends libfribidi0 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=seed-builder /opt/venv /opt/venv
COPY scripts/seed_demo.py /app/seed_demo.py
RUN mkdir -p /seed && chown hooklab:hooklab /seed
USER hooklab
CMD ["python", "/app/seed_demo.py"]
