# hooklab-api

FastAPI service. Today it serves `/healthz` and `/readyz`; M4 adds auth, workspaces, uploads, the Postgres job queue, reports and the SSE progress stream.

```bash
make dev    # uvicorn with reload on http://127.0.0.1:8000
```
