# M4 plan: API, worker and storage

* Spec: `docs/BUILD_PROMPT.md` sections 6 (architecture, job pipeline), 9 (AuthZ), 10 (health), 13 (Alembic, pydantic-settings).
* DoD: an upload through the API produces a full Hook X-Ray report, and a re-upload hits the cache.
* Blocked part: the Tier 0 and Tier 1 scores need M3 (SnapUGC terms). The report carries a score block with `status: "unavailable"` and the reason, through a `Scorer` interface that M3 fills. No number is shown until a trained model produces it. `TODO(blocked)` in `scoring.py`.

## Decisions

* **Postgres is the queue, the stage cache and the report store** (non-negotiable 11). SQLAlchemy Core (no ORM) with psycopg 3, Alembic migrations kept inside `hooklab_core.db` and run by `hooklab db upgrade`, so the API, the worker and the tests share one schema.
* **Queue:** `jobs` table claimed with `UPDATE ... WHERE id = (SELECT ... FOR UPDATE SKIP LOCKED LIMIT 1)`. Statuses `queued`, `running`, `succeeded`, `failed` (bad input, never retried) and `dead` (retries used up: the dead letter). Exponential backoff `min(cap, base * 2^(attempt-1))`. Every update after the claim checks `locked_by`, so a worker whose job was reaped cannot overwrite it. A heartbeat thread runs during each job; the reaper requeues running jobs whose heartbeat is stale.
* **Progress:** every stage writes a row to `job_events`; the SSE endpoint (`fastapi.sse`, native in FastAPI 0.166) streams them with `Last-Event-ID` resume and ends on a terminal status.
* **Stage cache:** `stage_results` keyed by (video_sha256, stage, version), the same contract as the M2 file cache, behind a `StageStore` protocol the pipeline accepts. Content addressed and shared across workspaces: a hit reveals only derived data of a file the uploader already holds (threat model note).
* **Storage:** `Storage` protocol, `LocalStorage` for dev. Keys are validated (no traversal). Azure Blob lands with deploy in M14.
* **Auth (basic, M13 completes it):** email plus password (argon2id), one workspace per sign up, opaque bearer tokens stored only as SHA-256, 30 day expiry. Every query on videos, jobs and reports takes `workspace_id`; another workspace's id gives 404.
* **Upload:** streamed to a temp file with the byte cap enforced while reading, then the M2 checks (extension, magic bytes, ffprobe, caps). Same file in the same workspace reuses the video row; every upload queues a new job, and cached stages make it fast.
* **Worker:** `apps/worker` (`hooklab-worker`), one job at a time per process, engines loaded once, SIGINT and SIGTERM finish the current job then exit.

## Tasks (tests first in each)

1. Settings, dependencies, `db` tables and the first migration; integration fixture with a throwaway schema per test.
2. `auth.py` (passwords, tokens) and `storage.py` (local, key safety). Unit tests.
3. `queue.py`: enqueue, claim, heartbeat, succeed, fail with backoff, dead letter, reaper, events. Integration tests including two workers and a reaped job.
4. `PgStageCache` and the `StageStore` protocol in the pipeline. Integration test: second run is all cache hits.
5. `scoring.py` and `report.py`: report from a timeline, unavailable score. Unit tests.
6. `jobs.py` (run one analysis job) and the worker loop with heartbeat, reaper and shutdown. Integration test with stub engines.
7. API: sign up, log in, upload, job status, SSE, report, `/readyz`. Tests: full path, cross-workspace 404, oversize and fake uploads rejected.
8. Real run: uvicorn plus worker plus real engines on a fixture, then a re-upload; record the timings. Docs: `ARCHITECTURE.md` (Mermaid diagrams), ADR 0006, README, PLAN.
