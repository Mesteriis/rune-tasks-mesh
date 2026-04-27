# ADR-1109: Deterministic event replay and domain hardening

- Status: Accepted
- Date: 2026-04-27
- Deciders: avm
- Supersedes:
- Superseded by:

## Related ADRs

- [ADR-1100](./1100-local-first-task-mesh-source-of-truth.md)
- [ADR-1103](./1103-sync-merge-policy.md)
- [ADR-1107](./1107-local-external-groups-and-taskq-backups.md)
- [ADR-1108](./1108-observable-restore-consistent-task-mesh.md)

## Context

The task mesh must be predictable under duplicate delivery, interrupted workers
and restore attempts. Snapshot restore is necessary, but deterministic recovery
also needs a replayable event log and stricter identity boundaries for
integration groups and projects.

## Decision

`ProjectGroup` now carries the integration group metadata used by the control
plane:

- `provider`, nullable for local groups and required for external groups;
- `group_type`, either `local` or `external`;
- `sync_enabled`;
- `config`, stored as JSON.

`Project` carries `external_id` and `sync_enabled`. Synced projects must have an
external id, and local group projects cannot enable external sync. `Task`
contracts expose `entity_version` so clients and replay tooling can reason about
version-aware updates.

Task writes persist `task_created`, `task_updated` and `task_moved` events with
full task state. Sync writes persist `sync_completed` and `conflict_detected`.
Webhook ingestion persists `external_update_received`. Backup and restore keep
their `backup_completed`, `backup_failed`, `restore_completed` and
`restore_failed` events.

Event replay is deterministic: events are sorted by `occurred_at`,
`entity_version` and event id, then applied only when they advance the target
task version. Replay rejects events that reference missing projects or columns
and returns a stable state hash for comparison.

Queue duplicate handling is explicit. Duplicate enqueue attempts with the same
job id are ignored at the ledger level, and completed or dead-lettered jobs are
not claimed again by redelivery.

## Consequences

The system can now prove that the same snapshot plus the same event log produces
the same replayed task state. Duplicate sync deliveries do not rewrite already
observed external updates, and queue redelivery cannot silently rerun completed
or quarantined jobs.

The domain model is stricter. External groups must declare the provider they are
allowed to use, and adapter calls are rejected if the requested provider does
not match the task's integration group.

## Alternatives considered

- Keeping provider identity only on external links.
- Treating replay as a best-effort debugging utility without orphan validation.
- Allowing duplicate queue jobs to rely only on downstream idempotency.

Those alternatives were rejected because they leave recovery behavior implicit
and make deterministic operation harder to verify.

## Follow-up work

- [ ] add a replay inspection API when operators need to compare live state with
  replayed state without entering restore mode
- [ ] add stale-running job lease detection if workers can be terminated without
  Taskiq redelivery
