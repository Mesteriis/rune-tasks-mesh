# ADR-1100: Local-first task mesh source of truth

- Status: Accepted
- Date: 2026-04-27
- Deciders: avm
- Supersedes:
- Superseded by:

## Related ADRs

- [ADR-0018](../architecture/0018-enforce-typed-contracts-and-unit-of-work-owned-persistence.md)
- [ADR-0019](../architecture/0019-centralize-persistence-behind-repositories-query-services-and-exhaustive-layer-contracts.md)
- [ADR-0003](../architecture/0003-event-driven-internal-integration.md)

## Context

Runa Task Mesh is a local-first task orchestration platform. External systems
such as Jira, GitHub, GitLab, Gitea, TeamCity and Telegram are integration
surfaces. They must not become the canonical state store for project, task,
column or task-link lifecycle.

The domain needs to support normal task management while also preserving enough
metadata for sync, conflict detection and future automation tools.

## Decision

PostgreSQL stores the canonical local model for project groups, projects,
kanban columns, tasks and external task links.

The backend uses separate bounded contexts under `src/backend/apps`:

- `projects` owns project groups and projects;
- `tasks` owns columns, local tasks and task-facing read models;
- later slices add `integrations`, `sync`, MCP and Telegram adapters around
  this local model.

The task write path goes through application services, repositories and an
explicit Unit of Work. Read-heavy screens use query services and immutable read
models so kanban board loading can batch columns, tasks and links without N+1
queries.

## Consequences

Local task state remains available and authoritative even when integrations are
offline or disagree. External updates must be merged into local state through
application-level sync policies instead of overwriting domain objects directly.

The initial model is intentionally more formal than a CRUD board, but the
separation keeps sync and adapter concerns out of the domain layer.

## Alternatives considered

- treating an external tracker as the source of truth;
- storing tasks only as opaque provider payloads;
- reading board data through per-column task queries;
- putting sync policy decisions directly into SQL persistence code.

## Follow-up work

- [ ] add integration adapter contracts and provider-neutral external task DTOs
- [ ] add async sync orchestration and conflict strategies
- [ ] expose MCP and Telegram command surfaces through application services
