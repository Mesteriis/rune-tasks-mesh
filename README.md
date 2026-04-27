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
- Local and external group policies: local groups are fully offline and skipped
  by sync; external groups require integration adapters
- Task columns and tasks
- External link persistence model
- Kanban board read model with batched columns, tasks and links
- Task create, update and move commands with explicit commits
- Integration adapter protocol and registry
- External link command API and webhook normalization path
- Sync merge policy with last-write-wins, local-priority and external-priority
  strategies
- Provider pull orchestration and normalized external-update ingestion
- TaskQ/Taskiq-backed `sync_queue` and `backup_queue` workers with retry labels
- Versioned JSON backup snapshots for groups, projects, columns, tasks,
  relations and events
- Snapshot-consistent backups with shared `snapshot_id`, logical timestamp and
  `snapshot_version` metadata across every exported file
- Git backup adapter with content hashing, idempotent commits and optional push
  through SSH or token-backed HTTPS
- Restore mode and restore API that load the latest git snapshot, validate
  entity integrity, restore PostgreSQL and emit restore events
- System observability API for status, health, metrics and dead-letter jobs
- TaskQ/Taskiq job ledger with attempts, last error, exponential retry metadata
  and dead-letter state after retry exhaustion
- System integrity engine with invariant validation, deterministic state hashes,
  drift checks and explicit `corrupted` backup state
- Background self-diagnostics for invariants, drift, queue governance, backup
  integrity and current system mode
- Chaos controls for dropped task events, duplicate queued jobs and interrupted
  backup/sync workers
- MCP-style tool descriptors and call adapter for `create_task`,
  `update_task`, `move_task` and `sync_task`
- Minimal Telegram command service for `/task create`, `/task list` and
  `/task move`, backed by thread-to-task external links
- Internal async event dispatcher
- SSE stream at `/api/v1/events/stream`
- FastAPI-served Vue workspace at `/`
- Belovodye-themed Kanban control plane with drag/drop moves, optimistic
  updates, top project selector, task-flow topology strip, provider sync
  indicators, system integrity panel, backup/sync status and realtime activity
  timeline

## Architecture

```text
src/
  backend/
    api/
    apps/
      backup/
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
- backup logic stays in the backup bounded context and is executed only by
  background workers.

## Local Runtime

1. Create `.env`:

   ```bash
   make init-env
   ```

2. Start PostgreSQL, Redis, FastAPI and the TaskQ workers:

   ```bash
   docker compose --env-file .env up --build
   ```

3. Open:

   - App workspace: `http://localhost:8000/`
   - API docs: `http://localhost:8000/docs`
   - Health endpoint: `http://localhost:8000/api/v1/system/health`
   - Metadata: `http://localhost:8000/api/meta`
   - SSE stream: `http://localhost:8000/api/v1/events/stream`
   - Backup status: `http://localhost:8000/api/v1/backup/status`
   - Sync status: `http://localhost:8000/api/v1/sync/status`
   - System status: `http://localhost:8000/api/v1/system/status`
   - System metrics: `http://localhost:8000/api/v1/system/metrics`
   - DLQ inspection: `http://localhost:8000/api/v1/system/jobs/dead-letter`

Backup configuration:

```env
BACKUP__ENABLED=true
BACKUP__INTERVAL_SECONDS=86400
BACKUP__WORKTREE_PATH=.runtime/backups
BACKUP__REPOSITORY_URL=git@github.com:your-org/runa-task-mesh-backup.git
BACKUP__BRANCH=main
```

When `BACKUP__ENABLED=false`, backup jobs still export a local snapshot into
the worktree path but do not commit or push. Identical snapshots are detected by
content hash and do not create duplicate git commits. Every exported backup is
reloaded, validated against system invariants and assigned a deterministic
state hash before it can be completed.

Restore mode:

```env
SYSTEM__MODE=restore
```

When restore mode is enabled, startup clones or opens the configured backup
repository, loads the newest snapshot, validates group/project/column/task/link
integrity, validates replay drift when task events are present, restores the
database and records a `restore_completed` event.

Event replay is available inside the backup application layer for deterministic
snapshot plus event-log validation. Task events carry full task state and
`entity_version`, while replay applies only version-advancing events and rejects
orphan project or column references.

System integrity settings:

```env
SYSTEM__MODE=normal
SYSTEM__MAX_QUEUE_DEPTH=1000
SYSTEM__DLQ_ALERT_THRESHOLD=1
SYSTEM__STUCK_JOB_SECONDS=900
SYSTEM__CHAOS_MODE=false
SYSTEM__CHAOS_DROP_EVENTS=false
SYSTEM__CHAOS_DUPLICATE_JOBS=false
SYSTEM__CHAOS_INTERRUPT_BACKUP=false
SYSTEM__CHAOS_INTERRUPT_SYNC=false
```

Manual development still uses the template tooling:

```bash
cd src/backend && uv run uvicorn main:app --reload
cd src/frontend && pnpm dev
```

## Quality Gates

Backend:

```bash
cd src/backend
uv run ruff check api apps core runtime main.py tests
uv run ruff format --check api apps core runtime main.py tests
uv run mypy api apps core runtime tests
uv run lint-imports
uv run pytest --cov --cov-report=term-missing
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
- Resilience slice: local/external group policy, TaskQ sync/backup workers and
  git-backed recovery snapshots
- Observability/restore slice: snapshot isolation metadata, restore validation,
  system status/health/metrics APIs and TaskQ dead-letter tracking
- Determinism slice: strict integration group/project sync metadata, persistent
  task/sync/integration events, deterministic event replay and duplicate queue
  claim protection
- Integrity slice: invariant validation, deterministic state hashing,
  backup/restore verification, self-diagnostics, queue governance, chaos mode
  and the System Integrity Panel

See the product ADRs under `docs/adr/product/` for the current architecture
decisions.
