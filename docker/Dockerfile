# syntax=docker/dockerfile:1.7

FROM ghcr.io/astral-sh/uv:python3.11-bookworm-slim AS backend-builder

ENV UV_LINK_MODE=copy
ENV UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /build/backend

COPY src/backend/pyproject.toml src/backend/uv.lock ./
RUN uv sync --frozen --no-dev


FROM node:22-alpine AS frontend-builder

ARG APP__NAME=Runa\ Task\ Mesh
ARG APP__VERSION=0.1.0
ARG APP__ENVIRONMENT=local
ARG OBSERVABILITY__ENABLED=true
ARG OBSERVABILITY__ENVIRONMENT=
ARG OBSERVABILITY__SERVICE_NAME=
ARG OBSERVABILITY__SENTRY_ENABLED=false
ARG OBSERVABILITY__GLITCHTIP_DSN=
ARG OBSERVABILITY__TRACES_ENABLED=false
ARG OBSERVABILITY__OTLP_ENDPOINT=
ARG OBSERVABILITY__TRACE_SAMPLE_RATE=0.1
ARG VITE_API_BASE_URL=
ARG VITE_DEV_PROXY_TARGET=http://127.0.0.1:8000
ARG VITE_OBSERVABILITY_WEB_VITALS_ENABLED=false
ARG VITE_OBSERVABILITY_UI_TELEMETRY_ENABLED=false
ARG VITE_OBSERVABILITY_ROUTER_TELEMETRY_ENABLED=true
ARG VITE_OBSERVABILITY_REQUEST_CORRELATION_ENABLED=true
ARG VITE_OBSERVABILITY_SOURCEMAPS_ENABLED=false

ENV APP__NAME=${APP__NAME}
ENV APP__VERSION=${APP__VERSION}
ENV APP__ENVIRONMENT=${APP__ENVIRONMENT}
ENV OBSERVABILITY__ENABLED=${OBSERVABILITY__ENABLED}
ENV OBSERVABILITY__ENVIRONMENT=${OBSERVABILITY__ENVIRONMENT}
ENV OBSERVABILITY__SERVICE_NAME=${OBSERVABILITY__SERVICE_NAME}
ENV OBSERVABILITY__SENTRY_ENABLED=${OBSERVABILITY__SENTRY_ENABLED}
ENV OBSERVABILITY__GLITCHTIP_DSN=${OBSERVABILITY__GLITCHTIP_DSN}
ENV OBSERVABILITY__TRACES_ENABLED=${OBSERVABILITY__TRACES_ENABLED}
ENV OBSERVABILITY__OTLP_ENDPOINT=${OBSERVABILITY__OTLP_ENDPOINT}
ENV OBSERVABILITY__TRACE_SAMPLE_RATE=${OBSERVABILITY__TRACE_SAMPLE_RATE}
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
ENV VITE_DEV_PROXY_TARGET=${VITE_DEV_PROXY_TARGET}
ENV VITE_OBSERVABILITY_WEB_VITALS_ENABLED=${VITE_OBSERVABILITY_WEB_VITALS_ENABLED}
ENV VITE_OBSERVABILITY_UI_TELEMETRY_ENABLED=${VITE_OBSERVABILITY_UI_TELEMETRY_ENABLED}
ENV VITE_OBSERVABILITY_ROUTER_TELEMETRY_ENABLED=${VITE_OBSERVABILITY_ROUTER_TELEMETRY_ENABLED}
ENV VITE_OBSERVABILITY_REQUEST_CORRELATION_ENABLED=${VITE_OBSERVABILITY_REQUEST_CORRELATION_ENABLED}
ENV VITE_OBSERVABILITY_SOURCEMAPS_ENABLED=${VITE_OBSERVABILITY_SOURCEMAPS_ENABLED}

WORKDIR /workspace/src/frontend

RUN corepack enable

COPY src/frontend/package.json src/frontend/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

COPY src/frontend ./
RUN pnpm build


FROM python:3.11-slim AS backend

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/src/backend
ENV PATH=/opt/venv/bin:${PATH}

WORKDIR /app

RUN addgroup --system app && adduser --system --ingroup app app
# hadolint ignore=DL3008
RUN apt-get update \
    && apt-get install -y --no-install-recommends git openssh-client \
    && rm -rf /var/lib/apt/lists/*

COPY --from=backend-builder /opt/venv /opt/venv
COPY alembic.ini /app/alembic.ini
COPY migrations /app/migrations
COPY src/backend /app/src/backend
COPY --from=frontend-builder /workspace/src/frontend/dist /app/src/frontend/dist
COPY --chmod=755 docker/entrypoints/backend.sh /usr/local/bin/backend-entrypoint.sh
COPY --chmod=755 docker/runs/backend.sh /usr/local/bin/backend-run.sh
COPY --chmod=755 docker/runs/taskq-backup-scheduler.sh /usr/local/bin/taskq-backup-scheduler.sh
COPY --chmod=755 docker/runs/taskq-backup-worker.sh /usr/local/bin/taskq-backup-worker.sh
COPY --chmod=755 docker/runs/taskq-sync-worker.sh /usr/local/bin/taskq-sync-worker.sh

RUN mkdir -p /app/.runtime/backups && chown -R app:app /app/.runtime

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/api/v1/system/health')"

USER app

ENTRYPOINT ["/usr/local/bin/backend-entrypoint.sh"]
CMD ["/usr/local/bin/backend-run.sh"]
