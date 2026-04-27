# ADR-1107: Local/external task groups and TaskQ backups

- Status: Accepted
- Date: 2026-04-27
- Deciders: avm
- Supersedes:
- Superseded by:

## Related ADRs

- [ADR-0010](../architecture/0010-use-taskiq-redis-streams-and-postgresql.md)
- [ADR-1100](./1100-local-first-task-mesh-source-of-truth.md)
- [ADR-1102](./1102-integration-adapter-boundary.md)
- [ADR-1103](./1103-sync-merge-policy.md)
- [ADR-1106](./1106-belovodye-task-flow-workspace.md)

## Context

Runa Task Mesh must remain useful when every external provider is unreachable.
The local system owns task identity, task state and recovery data. External
systems can mirror local state, emit updates and receive pushed changes, but
they must never become the primary source of truth.

The product also needs automatic recovery snapshots without blocking request
handling or mixing backup logic into sync.

## Decision

Project groups carry the integration policy:

- `type = local` means the group is internal, requires no external links and is
  skipped by the sync engine;
- `type = external` means the group can use integration adapters;
- `sync_enabled` can only be true for external groups.

The sync engine reads the group policy before merging external updates. Local
groups return a no-op sync result and keep PostgreSQL as the only source of
truth.

Backups are handled by a separate backup bounded context and TaskQ/Taskiq
runtime:

- `backup_queue` runs full backup jobs and retries failures;
- `sync_queue` runs group sync and failed-sync retry jobs;
- a scheduler process enqueues periodic full backups;
- backups export versioned JSON files for groups, projects, columns, tasks,
  external relations and system events;
- backup content is hashed before publication;
- identical snapshots complete without creating duplicate git commits;
- a git adapter commits and optionally pushes snapshots via SSH or token-backed
  HTTPS.

Backup completion and failure are persisted as system events and emitted to the
SSE event bus as `backup_completed` and `backup_failed`.

## Consequences

The system can operate fully offline and recover from its own backup snapshots.
External provider outages degrade sync behavior only; they do not prevent task
creation, task movement, local group operation or backup export.

Backup and sync now have separate runtime ownership, queues and UI status
signals. Operators can run, scale and retry them independently.

## Alternatives considered

- treating external systems as primary stores for external groups;
- allowing local groups to carry external links opportunistically;
- running backups inline from HTTP requests;
- using filesystem snapshots without a versioned git publication layer;
- sharing one queue for sync and backup jobs.

## Follow-up work

- [ ] add restore tooling that validates a backup manifest before import
- [ ] store TaskQ job execution history beyond backup run records
- [ ] add incremental JSONL event exports once event volume warrants it
