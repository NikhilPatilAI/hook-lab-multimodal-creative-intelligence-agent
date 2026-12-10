# ADR 0007: Web app shape, session handling and visual direction

* Status: accepted
* Date: 2026-12-09

## Context

M5 needs a web app over the M4 API: landing, sign up and log in, upload with live progress, a report with a player synced to the timeline, a list of past videos and `/science`. The spec pins Next.js, Tailwind, shadcn/ui and a typed client generated from the OpenAPI schema. The browser must stream large uploads, Server-Sent Events and video Range requests, and the bearer token must never be readable by page scripts.

## Decision

* **Next.js App Router as a thin backend for the frontend.** Server components and server actions call the API with a typed `openapi-fetch` client (types from `apps/web/openapi.json`, exported by `scripts/export_openapi.py`; a test fails when the committed schema drifts from the app).
* **Session in an httpOnly cookie (`hl_session`).** Sign up and log in are server actions; the token is set as `httpOnly`, `SameSite=Lax`, `Secure` in production, and never reaches client JavaScript. `?next=` redirects accept same-site paths only.
* **One streaming proxy, `/api/hl/[...path]`,** for the calls the browser makes itself (raw upload body with progress, SSE, the video file with Range). It adds `Authorization: Bearer` from the cookie, passes only `v1/` paths outside `v1/auth/` made of safe segments, forwards an allow-list of request and response headers, and never forwards an incoming `Authorization` or cookie. Unit tests pin the allow-lists.
* **Captions on every player** are WebVTT built in the browser from the transcript's word timings.
* **`/science` reads `evals/results/*.json` at request time.** A missing file renders `TBD (run make eval)`, never a typed-in number.
* **The landing sample is real pipeline output** on the synthetic `slow_start` fixture (`scripts/export_sample_report.py`), labelled as a sample. The video itself is not shipped; the sample player draws what the analysis measured at its timestamps.
* **Visual direction: glassmorphism, English UI copy.** Nikhil rejected the themed directions and asked for glass (frosted translucent panels over a vivid colour field), with Opus Clip and Submagic as the craft bar, ideas only (non-negotiable 8). Interface copy is English; Hinglish stays in the product's work on the creator's own content. Headings and the wordmark use Unbounded (self-hosted, OFL), picked by Nikhil on 2026-12-10 from a live comparison with Bricolage Grotesque and Funnel Display; body text, controls and data stay in Geist for fast reading. Contrast is held at WCAG AA on the glass, `prefers-reduced-motion` stops the drifting field, and a solid fallback replaces blur where `backdrop-filter` is missing.
* **Toolchain pins below the newest majors on purpose:** TypeScript 5.9.3 (openapi-typescript 7 needs ^5, eslint-config-next needs <6.1) and ESLint 9.39.5 (the plugins in eslint-config-next 16.5 do not support ESLint 10).

## Consequences

* The API stays the single source of truth for auth and workspace scoping; the web app holds no data of its own.
* The proxy is one more hop for video bytes. Fine for local and demo use; deployment (M14) can serve files through signed storage URLs instead.
* `make demo` (Docker Compose, fresh machine) is the remaining M5 DoD item and is blocked: this laptop has no Docker. Everything else in the DoD, including the Playwright smoke test against the real API, worker and web app, has been run.
