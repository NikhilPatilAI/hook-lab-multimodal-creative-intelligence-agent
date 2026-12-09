# hooklab-worker

Pulls analysis jobs from the Postgres queue (`SELECT ... FOR UPDATE SKIP LOCKED`), runs perception with the shared Postgres stage cache, scores, and stores the report. Retries with exponential backoff, a dead-letter state, heartbeats with a stuck-job reaper, and graceful shutdown (Ctrl+C finishes the current job; a second one aborts it).

```bash
make worker                    # run until stopped
uv run hooklab-worker --drain  # exit once no job is due
```

Design: [docs/ARCHITECTURE.md](../../docs/ARCHITECTURE.md).
