# ADR-1110: System integrity governance

- Status: Accepted
- Date: 2026-04-27
- Deciders: avm
- Supersedes:
- Superseded by:

## Related ADRs

- [ADR-1100](./1100-local-first-task-mesh-source-of-truth.md)
- [ADR-1107](./1107-local-external-groups-and-taskq-backups.md)
- [ADR-1108](./1108-observable-restore-consistent-task-mesh.md)
- [ADR-1109](./1109-deterministic-event-replay-and-domain-hardening.md)

## Context

Runa Task Mesh is self-owned infrastructure. It must detect corruption before it
propagates, explain degraded operation, and prove that backup, restore and event
replay produce deterministic state. A health endpoint is not enough once local
state is the source of truth.

## Decision

The system owns a pure integrity engine in the system bounded context. It
validates the canonical hierarchy `IntegrationGroup -> Project -> Task`, checks
orphan columns and external links, detects duplicate external identifiers, and
rejects invalid entity versions. The same engine computes a deterministic
`state_hash` by sorting entities and excluding volatile timestamps from the
hash input.

Drift detection compares the live snapshot hash with the hash produced by
replaying task events. A mismatch emits `drift_detected`; a passing run emits
`drift_check_completed`.

Backups are verified immediately after export. The backup command reloads the
written snapshot payload, validates invariants, computes a state hash and marks
the run `corrupted` if verification fails. Restore validates snapshot metadata,
invariants and event replay before replacing the database.

Self-diagnostics run from the backup queue. They perform invariant checks,
drift checks, queue governance and backup corruption checks, then emit explicit
events such as `invariant_violation`, `queue_overflow`, `backup_corruption` and
`drift_detected`.

Queue governance is status-driven. The system exposes queue depth, dead-letter
pressure, stuck running jobs and a derived system mode through
`/api/v1/system/status`. Chaos controls can inject dropped task events,
duplicate queued jobs, interrupted backups and interrupted sync runs so the
diagnostic path can be tested deliberately.

## Consequences

The mesh no longer relies on operators noticing silent inconsistencies. Backup,
restore, replay and queue execution all leave durable evidence when they become
unsafe. Sync failures with a group id isolate that integration group by disabling
sync before the failed run is recorded.

The UI can show an integrity panel with system mode, queue health, drift status,
latest invariant check and state hash. This makes the control plane's internal
state visible without coupling UI code to domain validation logic.

## Alternatives considered

- Checking invariants only during restore.
- Including timestamps in the state hash.
- Letting diagnostics fail hard instead of emitting corruption events.
- Treating chaos injection as external test harness behavior only.

Those options were rejected because they either hide live drift, create unstable
hashes, or make resilience behavior harder to exercise in normal environments.

## Follow-up work

- [ ] expose a read-only replay comparison endpoint for operator inspection
- [ ] add per-adapter circuit breaker state once real external providers are
  enabled
