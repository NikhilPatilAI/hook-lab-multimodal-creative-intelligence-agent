# ADR 0006: Postgres queue, stage cache and report store

* Status: accepted
* Date: 2026-12-09

## Context

M4 needs a job queue with retries, a dead letter and recovery from dead workers; a stage cache shared by every worker (M2's cache was a local folder); report storage; and basic accounts. The spec says Postgres is the queue (non-negotiable 11).

## Decision

* **SQLAlchemy Core with psycopg 3, no ORM.** Queries stay visible SQL, and every workspace scoped read is one function in `hooklab_core.db.repo` that takes `workspace_id`. Alembic migrations live inside the package and run from code (`hooklab db upgrade`, or on start of the API and each worker under an advisory lock). A test fails if the migrations and the declared tables drift apart.
* **Queue in a `jobs` table.** Claim with `UPDATE … WHERE id = (SELECT … FOR UPDATE SKIP LOCKED LIMIT 1)`; statuses `queued`, `running`, `succeeded`, `failed`, `dead`; exponential backoff; heartbeats plus a reaper in every worker; every write after the claim checks `locked_by`; the report insert and the `succeeded` update share one transaction.
* **Progress as rows in `job_events`,** polled every 0.5 s by the SSE endpoint, rather than `LISTEN/NOTIFY`. Rows survive reconnects (`Last-Event-ID` resumes) and need no extra connection per stream; half a second of latency is invisible next to 40 s of perception.
* **Stage cache in `stage_results`** keyed by (video_sha256, stage, version) as JSONB, behind the same `StageStore` protocol as the file cache, so `perceive` takes either.
* **Raw body uploads** (`POST /v1/videos?filename=…`, `application/octet-stream`) instead of multipart. FastAPI parses a multipart body to a spooled file before any dependency runs, so a size cap could not stop an oversize upload early; a raw stream is counted as it arrives.
* **Opaque bearer tokens** stored as SHA-256 with a 30 day expiry, rather than JWTs: revocation is one delete, and logout works.
* **The score comes only from a `Scorer`.** Until M3, `NoModelScorer` returns `status: unavailable` with the reason; `ScoreResult` refuses a number without a 90% interval.

## Consequences

* A worker runs one job at a time; throughput scales by adding workers. Real path on this laptop: 41.2 s from upload to report, 2.5 s for a re-upload served from the cache ([evals/results/api_roundtrip.md](../../evals/results/api_roundtrip.md)).
* Browsers' `EventSource` cannot send an `Authorization` header; the web app (M5) reads the stream with `fetch`.
* Not yet built: rate limits and quotas (M11, M13), OAuth sign in (M13), Azure Blob storage (M14), OpenTelemetry spans and Prometheus metrics (section 10).
