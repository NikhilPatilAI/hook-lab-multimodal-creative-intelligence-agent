# ADR 0017: Azure deployment on Container Apps, with Azure Files instead of a Blob backend

Date: 2026-12-12. Status: accepted, not yet deployed (Nikhil: "don't deploy anything", 2026-12-12). Files: `infra/azure/main.bicep`, `.github/workflows/deploy.yml`, `docs/DEPLOY.md`, `docs/COSTS.md`.

## Context

Spec section 14 asks for Container Apps (web, API, worker, MCP, scorer; scale to zero where possible), Postgres Flexible Server with pgvector, Blob Storage, Key Vault and Container Registry, all in Bicep, a production path without a GPU, a cost document in rupees and a single VM option. Azure spend is allowed only on startup credits, quoted and confirmed first.

## Decision

* **One Bicep file, two passes.** Pass 1 (`deployApps=false`) creates the network, registry, database, vault, storage and the Container Apps environment; the images are pushed; pass 2 creates the apps on that image tag. A single pass would fail on images that do not exist yet.
* **Uploads and model files on Azure Files, mounted into the containers, not a Blob backend.** `hooklab_core.storage.LocalStorage` already does the safety work (key checks, no path escapes, atomic writes). Mounting a file share keeps that tested code path instead of shipping a new Blob client that has never run. The storage account is the spec's storage account; a native Blob backend behind the same `Storage` protocol is a later change if file share throughput becomes the limit. Three shares: `uploads` (read and write), `weights` (trained Tier 0 and Tier 1 files, read only, uploaded once by hand, never in an image) and `cache` (pinned model downloads, so a cold start does not download them again).
* **Postgres is private.** The server sits in a delegated subnet with a private DNS zone and public access disabled; only the Container Apps subnet reaches it. `azure.extensions` allows `VECTOR,PG_TRGM`; Alembic creates them as it does locally.
* **The API trusts its proxy by subnet.** Container Apps puts an ingress proxy in front of every app whose address changes. `HOOKLAB_TRUSTED_PROXIES` now accepts CIDR subnets (tested in `tests/api/test_rate_limits.py`), set to the infrastructure subnet, so per-IP rate limits see the visitor and not the proxy. A malformed entry trusts nobody.
* **The worker scales on the Postgres queue.** A KEDA `postgresql` rule counts queued and running jobs; the worker scales from zero when a job arrives and back to zero 300 s after the last one. No extra queue service (the boring infra rule).
* **Secrets live in Key Vault**, read by the apps through a user assigned identity (Key Vault Secrets User, AcrPull). The registry has no admin user. The deploy workflow logs in with OIDC (no client secret), runs only by hand, only after typing "deploy", and only through a GitHub environment that requires a reviewer.
* **No GPU and no scorer app.** Tier 0 and Tier 1 run in the worker on CPU. Tier 2 waits on its measured gain (ADR 0016); a serverless GPU app can be added then.
* **DEMO_MODE stays on unless an Azure AI Foundry key is passed.** Without keys the product still works on templates, as everywhere else.

## Consequences

* The template compiles with Bicep 0.46.1 with no warnings, but it has never been deployed, so resource level problems (quota, region availability of B1ms in a delegated subnet, KEDA reaching the private database) are unverified until the first deploy. The first deploy needs Nikhil's go and a cost quote against the credits.
* `docs/COSTS.md`: about INR 4,600 a month at 100 analyses, 8,900 at 1,000 and 39,400 at 10,000, where a single VM (about INR 13,900) becomes cheaper.
* Azure Files over SMB is slower than local disk for many small files; the uploads are single large files, so this is expected to be fine, not measured.
