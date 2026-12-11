# infra

* `postgres/init/`: SQL run once by the local Compose Postgres (extensions).
* `docker/`: multi-stage, non-root Dockerfiles behind `make demo` (M5). `python.Dockerfile` builds one image for the API, worker and MCP server (target `app`) and a seed image (target `seed`) that adds Piper for the synthetic sample videos, so the GPL text to speech never ships in the application image. `web.Dockerfile` builds the Next.js app and serves it with `next start`. Compose services, volumes and the fixed web proxy address are in `docker-compose.yml`.
* `azure/`: Bicep for Container Apps, Postgres Flexible Server, Blob Storage, Key Vault and ACR (M14).
