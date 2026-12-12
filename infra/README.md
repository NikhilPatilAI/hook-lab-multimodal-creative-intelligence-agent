# infra

* `postgres/init/`: SQL run once by the local Compose Postgres (extensions).
* `docker/`: multi-stage, non-root Dockerfiles behind `make demo` (M5). `python.Dockerfile` builds one image for the API, worker and MCP server (target `app`) and a seed image (target `seed`) that adds Piper for the synthetic sample videos, so the GPL text to speech never ships in the application image. `web.Dockerfile` builds the Next.js app and serves it with `next start`. Compose services, volumes and the fixed web proxy address are in `docker-compose.yml`.
* `azure/main.bicep`: Container Apps (web, API, worker on a Postgres queue scaler, MCP), private Postgres Flexible Server with pgvector, Azure Files for uploads and weights, Key Vault, ACR, Log Analytics (M14, ADR 0017). Compile check: `az bicep build --file infra/azure/main.bicep`. Deploys only through `.github/workflows/deploy.yml`, by hand, with an approval; steps in `docs/DEPLOY.md`, costs in `docs/COSTS.md`.
