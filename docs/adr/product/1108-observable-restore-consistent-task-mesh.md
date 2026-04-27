# ADR-1108: Observable restore and consistent backup task mesh

- Status: Accepted
- Date: 2026-04-27
- Deciders: avm
- Supersedes:
- Superseded by:

## Related ADRs

- [ADR-0010](../architecture/0010-use-taskiq-redis-streams-and-postgresql.md)
- [ADR-0021](../architecture/0021-centralize-backend-observability-bootstrap-and-structured-telemetry.md)
- [ADR-1100](./1100-local-first-task-mesh-source-of-truth.md)
- [ADR-1103](./1103-sync-merge-policy.md)
- [ADR-1107](./1107-local-external-groups-and-taskq-backups.md)

## Context

Local-first ownership is incomplete without proof that the system can diagnose
itself, export a consistent state, restore from that export alone and quarantine
failed background work. Backup and sync workers also need durable job metadata;
otherwise retry behavior is invisible and failed work cannot be inspected.

## Decision

The system context exposes operator state through:

- `/api/v1/system/status` for latest backup/sync timestamps, failed job count
  and queue depths;
- `/api/v1/system/health` for dependency readiness plus backup, sync and adapter
  component health;
- `/api/v1/system/metrics` for latest backup/sync durations and entity counts;
- `/api/v1/system/jobs/dead-letter` for jobs that exhausted retry attempts.

All mutable task mesh entities carry `entity_version`. Backup export runs in a
read-only repeatable-read transaction, captures a `snapshot_id`, a single
`created_at` timestamp and the current logical `snapshot_version`, then writes
that metadata into every JSON file and manifest.

Git backup commits use:

```text
backup: snapshot <snapshot_id>
```

The backup content hash covers every exported file. If the latest successful
backup has the same hash, the job completes without creating another commit.

Restore is owned by the backup bounded context. `SYSTEM__MODE=restore` runs the
restore flow at startup:

1. open or clone the configured backup repository;
2. load the latest snapshot;
3. validate snapshot metadata consistency and entity references;
4. replace local database state from the snapshot;
5. rebuild indexes;
6. emit `restore_completed`.

TaskQ/Taskiq jobs are recorded in PostgreSQL with job id, queue name, type,
payload, attempts, max attempts and last error. Retries use exponential backoff.
After the max attempt count, jobs move to `dead_letter`.

## Consequences

The system now exposes its own operational state without depending on external
providers. Operators can distinguish dependency readiness, backup degradation,
sync degradation, queue pressure and exhausted jobs.

Backups are safe to run while the application is live because they read one
database snapshot. Sync writes advance `entity_version` in later transactions
and cannot be mixed into the already-open backup snapshot.

Restore is destructive by design and is intended for explicit restore mode or
operator-triggered recovery. Validation fails before replacing data when a
snapshot contains orphaned projects, columns, tasks or external relations.

## Alternatives considered

- Relying on latest row timestamps instead of a logical snapshot version.
- Exporting files outside a database snapshot and accepting mixed versions.
- Using Taskiq retry middleware without a persistent job ledger.
- Restoring from external providers after failure.

Those alternatives were rejected because they weaken local-first ownership and
make recovery dependent on systems Runa Task Mesh explicitly treats as mirrors.

## Follow-up work

- [x] add deterministic event replay for snapshot plus event-log recovery
- [ ] add incremental JSONL exports when event volume warrants it
- [ ] expose per-provider isolation state once real external adapters are enabled
