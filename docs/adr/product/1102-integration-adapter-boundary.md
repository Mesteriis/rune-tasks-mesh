# ADR-1102: Integration adapter boundary

- Status: Accepted
- Date: 2026-04-27
- Deciders: avm
- Supersedes:
- Superseded by:

## Related ADRs

- [ADR-1100](./1100-local-first-task-mesh-source-of-truth.md)
- [ADR-1101](./1101-fastapi-served-task-workspace.md)

## Context

Runa Task Mesh treats Jira, GitHub, GitLab, Gitea, TeamCity and Telegram as
integration surfaces rather than authoritative task stores. Provider behavior
must not leak into the task domain or the local write model.

## Decision

Create a dedicated `apps/integrations` bounded context with:

- provider-facing `IntegrationAdapter` protocol for pull, push, update and
  webhook normalization;
- immutable `ExternalTask` and `ExternalRef` integration DTOs;
- an adapter registry owned by infrastructure;
- an application service that coordinates adapters, external links, explicit
  commits and event publication.

The task domain continues to own `Task` and `ExternalLink`. Integration
persistence is implemented with SQLAlchemy Core against the existing task
tables, not ORM models.

## Consequences

Provider adapters can be added without changing task application services.
Webhooks are normalized before entering sync orchestration. The local database
remains the source of truth; external systems only produce references and
update candidates.

Sync merge policy remains outside the adapter layer and belongs in the sync
bounded context.

## Alternatives considered

- implementing provider-specific code directly in task command services;
- treating external issue/task IDs as fields on `Task`;
- letting webhook handlers write task updates directly;
- using provider SDK objects as internal read/write models.

## Follow-up work

- [ ] add configured provider adapters for the required systems
- [ ] wire normalized external updates into the sync merge service
- [ ] add provider-level authentication and retry policy configuration

