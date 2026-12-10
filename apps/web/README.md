# Hook Lab web app

Next.js App Router app over the Hook Lab API. It holds no data: every read and write goes to the API (ADR 0007).

## Run it

Needs the API and a worker running (see the root README) and Node 22.

```bash
cp .env.example .env.local   # HOOKLAB_API_URL, default http://127.0.0.1:8000
npm ci
npm run dev                  # http://127.0.0.1:3000
```

## Checks

```bash
npm run lint && npm run typecheck && npm test   # or: make web-check from the repo root
npm run build
npm run e2e                                      # needs the API, a worker and this app running
HOOKLAB_SHOTS=<folder> npx playwright test screens   # optional: capture signed-in screens for review
```

The smoke test signs up a throwaway account, uploads the synthetic `slow_start.mp4` fixture, waits for the live stages and the report, clicks a finding and checks the video seeks. It runs in the Edge that ships with Windows; set `PLAYWRIGHT_CHANNEL=chromium` elsewhere.

## Where things are

* `src/app` pages: landing, `(auth)` sign up and log in, `upload`, `videos`, `reports/[id]`, `science`, and the `/api/hl/[...path]` streaming proxy.
* `src/lib` pure logic with unit tests: findings from evidence (`evidence.ts`), WebVTT captions (`vtt.ts`), upload checks (`upload.ts`), live stage progress (`stages.ts`), the proxy allow-lists (`proxy.ts`). Server-only: `session.ts`, `config.ts`, `results.ts`, `api/server.ts`.
* `src/components/report` the report view: player, timeline, findings, score card, safe area.
* `openapi.json` and `src/lib/api/schema.d.ts` are generated: `make openapi` from the repo root.
* `src/content/sample-report.json` is the landing sample, real output on a synthetic fixture: `make sample-report`.

## Rules this app keeps

* No number is typed in: scores come from the API, `/science` reads `evals/results/`, a missing result shows `TBD (run make eval)`.
* The token lives in an httpOnly cookie and never reaches page scripts.
* Interface copy is English; WCAG AA contrast on the glass; reduced motion stops the moving background.
