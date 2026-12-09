# hooklab-api

FastAPI service: sign up and log in (bearer tokens), raw body video upload with the M2 checks, job status, live progress over Server-Sent Events, and Hook X-Ray reports. Every read is scoped to the token's workspace. It never runs a model; the worker does.

```bash
make dev    # uvicorn with reload on http://127.0.0.1:8000, OpenAPI docs at /docs
```

| Route | What it does |
| --- | --- |
| `POST /v1/auth/signup`, `/login`, `/logout`, `GET /v1/me` | Accounts and tokens |
| `POST /v1/videos?filename=x.mp4` | Upload (raw body); returns `job_id` and `events_url` |
| `GET /v1/videos/{id}` | Upload metadata |
| `GET /v1/jobs/{id}`, `GET /v1/jobs/{id}/events` | Status, and the SSE progress stream |
| `GET /v1/reports/{id}` | The report: score block, timeline, limitations |
| `GET /healthz`, `GET /readyz` | Liveness, and database plus storage readiness |
