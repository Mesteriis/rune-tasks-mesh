# ADR-1103: Sync merge policy

- Status: Accepted
- Date: 2026-04-27
- Deciders: avm
- Supersedes:
- Superseded by:

## Related ADRs

- [ADR-1100](./1100-local-first-task-mesh-source-of-truth.md)
- [ADR-1102](./1102-integration-adapter-boundary.md)

## Context

External providers can emit changes through polling and webhooks. Runa Task
Mesh must decide whether each external update should modify the local task,
leave the local task untouched, or mark a conflict. This decision must be
testable without provider SDKs or database access.

## Decision

Place merge policy in `apps/sync/domain` as a pure service. The policy compares
the local task `updated_at`, the external task `updated_at`, and the external
link `last_sync_at`.

Supported strategies are:

- `last_write_wins`;
- `local_priority`;
- `external_priority`.

The sync application service owns orchestration: fetch updates from adapters,
load local task/link state, apply the merge decision, update external link sync
state, explicitly commit, and publish sync events.

## Consequences

Provider adapters only normalize external tasks and never decide merge policy.
Task domain entities remain free of sync orchestration. Conflict handling is
consistent for pull and webhook ingestion because both paths use the same sync
service.

## Alternatives considered

- placing merge logic inside each provider adapter;
- resolving all conflicts with last-write-wins only;
- writing webhook updates directly to task tables;
- making the task domain mutate itself based on external snapshots.

## Follow-up work

- [ ] persist sync run history once operational observability needs it
- [ ] expose operator-facing conflict resolution controls
- [ ] add retry/backoff scheduling for failed provider pulls

