# Hook Lab web app (Next.js), the same `next start` production server the Playwright tests run.
#
#   docker build -f infra/docker/web.Dockerfile -t hooklab-web .
#
# Multi-stage and non-root. The server reads the committed eval results for /science at request
# time from HOOKLAB_RESULTS_DIR, and reaches the API at HOOKLAB_API_URL.

ARG NODE_IMAGE=node:22-slim

FROM ${NODE_IMAGE} AS deps
WORKDIR /app/apps/web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --no-audit --no-fund

FROM deps AS build
ENV NEXT_TELEMETRY_DISABLED=1
COPY apps/web/ ./
RUN npm run build && npm prune --omit=dev --no-audit --no-fund

FROM ${NODE_IMAGE} AS web
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    HOOKLAB_RESULTS_DIR=/app/evals/results \
    HOOKLAB_API_URL=http://api:8000
WORKDIR /app/apps/web
COPY --from=build --chown=node:node /app/apps/web/package.json ./package.json
COPY --from=build --chown=node:node /app/apps/web/next.config.ts ./next.config.ts
COPY --from=build --chown=node:node /app/apps/web/src/lib/security-headers.ts ./src/lib/security-headers.ts
COPY --from=build --chown=node:node /app/apps/web/node_modules ./node_modules
COPY --from=build --chown=node:node /app/apps/web/.next ./.next
COPY --chown=node:node evals/results /app/evals/results
USER node
EXPOSE 3000
CMD ["node_modules/.bin/next", "start", "--port", "3000", "--hostname", "0.0.0.0"]
