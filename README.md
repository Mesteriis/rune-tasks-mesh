# Runa Task Mesh

Runa Task Mesh is a local-first task orchestration and integration control
plane. PostgreSQL is the local source of truth; Jira, GitHub, GitLab, Gitea,
TeamCity and Telegram are integration surfaces.

This project is based on `Mesteriis/fullstack-template` and keeps its backend
bounded-context layout, async Unit of Work, repository/query-service split,
strict typing and ADR-driven governance. The browser workspace uses vendored
`ww-ui-kit` Vue components and styles, but the production runtime is one
FastAPI-served app container.

## What Is Implemented

- Project groups and projects
- Task columns and tasks
- External link persistence model
- Kanban board read model with batched columns, tasks and links
- Task create, update and move commands with explicit commits
- Integration adapter protocol and registry
- External link command API and webhook normalization path
- Sync merge policy with last-write-wins, local-priority and external-priority
  strategies
- Provider pull orchestration and normalized external-update ingestion
- MCP-style tool descriptors and call adapter for `create_task`,
  `update_task`, `move_task` and `sync_task`
- Minimal Telegram command service for `/task create`, `/task list` and
  `/task move`, backed by thread-to-task external links
- Internal async event dispatcher
- SSE stream at `/api/v1/events/stream`
- FastAPI-served Vue workspace at `/`
- Belovodye-themed Kanban control plane with drag/drop moves, optimistic
  updates, top project selector, task-flow topology strip, provider sync
  indicators and realtime activity timeline

## Architecture

```text
src/
  backend/
    api/
    apps/
      projects/
      integrations/
      tasks/
      sync/
      system/
    core/
    runtime/
    main.py
  frontend/
    app/
    pages/
    features/
    entities/
    shared/
```

Layering rules:

- domain models are framework-free dataclasses/enums;
- writes go through repositories and explicit Unit of Work commits;
- reads go through query services and typed read models;
- API handlers stay thin transport adapters;
- sync and integration logic must stay outside the domain layer.

## Local Runtime

1. Create `.env`:

   ```bash
   make init-env
   ```

2. Start PostgreSQL, Redis and the FastAPI app:

   ```bash
   docker compose --env-file .env up --build
   ```

3. Open:

   - App workspace: `http://localhost:8000/`
   - API docs: `http://localhost:8000/docs`
   - Health endpoint: `http://localhost:8000/api/v1/system/health`
   - Metadata: `http://localhost:8000/api/meta`
   - SSE stream: `http://localhost:8000/api/v1/events/stream`

Manual development still uses the template tooling:

```bash
cd src/backend && uv run uvicorn main:app --reload
cd src/frontend && pnpm dev
```

## Quality Gates

Backend:

```bash
uv run --project src/backend ruff check src/backend tests
uv run --project src/backend mypy src/backend/apps/projects src/backend/apps/tasks src/backend/apps/integrations src/backend/apps/sync src/backend/core/events
uv run --project src/backend pytest
```

Frontend:

```bash
pnpm --dir src/frontend lint
pnpm --dir src/frontend type-check
pnpm --dir src/frontend test:unit
pnpm --dir src/frontend build
```

Docker:

```bash
docker build -f docker/Dockerfile --target backend .
```

## Slice Status

- Slice 1: core models, migrations and CRUD API
- Slice 2: FastAPI-served Kanban workspace with SSE client
- Slice 3: integration adapter base and external-link orchestration
- Slice 4: sync engine and merge policies
- Slice 5: MCP adapter tools
- Slice 6: Telegram bot adapter
- Design slice: Belovodye task-flow workspace over the FastAPI-served UI

See the product ADRs under `docs/adr/product/` for the current architecture
decisions.
