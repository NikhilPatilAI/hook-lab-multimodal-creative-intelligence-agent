# Architecture

What is built today is marked (built). Everything else is the planned shape from `docs/BUILD_PROMPT.md` section 6, with the milestone that adds it.

## Services

```mermaid
flowchart LR
    browser["browser"] -->|"httpOnly session cookie"| web
    web["web (Next.js, built)"] -->|HTTPS, bearer token| api
    mcp["mcp (M8)"] --> api
    api["api (FastAPI, built)"] -->|jobs, events, reports| pg[("Postgres 16 + pgvector (built)")]
    api -->|uploads| store[("object storage: local (built), Azure Blob (M14)")]
    worker["worker (built)"] -->|claim with SKIP LOCKED, heartbeat, events| pg
    worker -->|read upload| store
    worker -->|score| scorer["scorer (M6); today NoModelScorer"]
```

* **Postgres is the queue, the stage cache, the report store and the accounts** (non-negotiable 11). No broker.
* **api** never runs a model. It validates uploads, stores them, queues a job and streams progress.
* **web** holds no data. Server actions sign in and keep the API token in an httpOnly cookie; a streaming proxy (`/api/hl/...`) adds the bearer token for the calls the browser makes itself: the raw upload, Server-Sent Events and the video file with Range requests ([ADR 0007](adr/0007-web-app.md)).
* **worker** runs one job at a time (perception already uses every core), with the engines loaded once per process. Add workers to scale; `SKIP LOCKED` keeps them off each other's jobs.

## One job

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as API
    participant P as Postgres
    participant S as Storage
    participant W as Worker
    C->>A: POST /v1/videos?filename=… (raw body)
    A->>A: stream to temp file under the size cap, then extension, magic bytes, ffprobe, caps
    A->>S: put videos/ab/<sha256>.mp4 (skipped when already stored)
    A->>P: upsert video (workspace, sha256), insert job (queued) and event
    A-->>C: 202 {job_id, events_url}
    C->>A: GET /v1/jobs/{id}/events (SSE)
    W->>P: claim oldest due job (FOR UPDATE SKIP LOCKED)
    loop every stage: validate, normalize, visual, audio, asr, keyframes
        W->>P: stage cache lookup (sha256, stage, version)
        W->>P: store result on a miss; insert job event
        A-->>C: event: stage
    end
    W->>W: score (NoModelScorer until M3), build report
    W->>P: one transaction: insert report, mark job succeeded (only if it still holds the lock)
    A-->>C: event: done {report_id}
    C->>A: GET /v1/reports/{id}
```

## Failure handling (built)

| Situation | What happens |
| --- | --- |
| Upload is not a video, or outside the caps | Rejected by the API with 400, 413, 415 or 422; no job is created |
| A stored file fails perception (decode error, rejected by checks) | Job `failed`, never retried |
| Any other error (database blip, crash in a stage) | Job back to `queued` after `min(cap, base · 2^(attempt−1))` seconds |
| Retries used up | Job `dead` (the dead letter) |
| Worker dies or hangs | Heartbeat stops; any worker's reaper requeues the job after 120 s |
| A stalled worker finishes after its job was reaped | Its result is discarded: every write checks `locked_by` |
| API and workers start together | Migrations take turns on a Postgres advisory lock |

## Isolation

Every read of videos, jobs and reports filters on the workspace of the bearer token; another workspace's id answers 404, not 403, so ids cannot be probed. Tokens are stored only as SHA-256; passwords as argon2id. The stage cache is shared across workspaces because it is keyed by the file's own hash: a hit returns only data derived from a file the uploader already holds.

## Agent (M8)

```text
browser ──/api/hl──▶ API ──▶ AgentService ──▶ LangGraph graph ──▶ ToolGateway ──▶ tool registry
                      │            │                │                  │ allow-list per node, audit
                      │            │                └─▶ LlmService ─▶ budgets, ledger, cache, LiteLLM
                      │            └─▶ PostgresSaver (checkpoints, interrupts survive restarts)
Claude Desktop ──▶ MCP server (API key) ─────────────────────────────▶ tool registry
```

* **Analyze graph:** `load_report → diagnose → route → ask_context (interrupt) | covers (approval interrupt) | rewrite | surgeon_loop → compose_report`. Route on the score block only: out of distribution or a wide interval asks the creator for context.
* **Chat graph:** `load_report → respond`, at most 3 tool steps per turn, one thread per conversation.
* **Untrusted text** (transcript, on-screen text, tool results) reaches the model only inside datamarked data blocks; the system prompt holds rules and a per-run canary.
* **Grounding:** schema, evidence ids, no score-like numbers, no canary. One retry with the cache bypassed, then the template.
* **Concurrency:** a thread is claimed with a conditional update before it runs; a second resume gets 409.
* Details and the reasons: [ADR 0008](adr/0008-agent-mcp-and-checkpoints.md).

## Measured

* Upload to report over real HTTP, real engines, one worker: [evals/results/api_roundtrip.md](../evals/results/api_roundtrip.md).
* Perception stage times: [evals/results/perception_timings.md](../evals/results/perception_timings.md).
* Agent scenarios with recorded responses: [evals/results/agent_scenarios.md](../evals/results/agent_scenarios.md).
