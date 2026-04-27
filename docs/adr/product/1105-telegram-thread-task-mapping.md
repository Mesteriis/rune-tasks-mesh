# ADR-1105: Telegram thread task mapping

- Status: Accepted
- Date: 2026-04-27
- Deciders: avm
- Supersedes:
- Superseded by:

## Related ADRs

- [ADR-1100](./1100-local-first-task-mesh-source-of-truth.md)
- [ADR-1102](./1102-integration-adapter-boundary.md)

## Context

Telegram commands should create, list and move local tasks. Telegram threads are
external collaboration surfaces and must not become task ownership boundaries
inside the task domain.

## Decision

Represent Telegram thread membership with `ExternalLink` rows using
`provider=telegram`. The external id is a stable `chat_id:thread_id:task_id`
key, with `root` used when Telegram does not provide a thread id.

The Telegram bot service lives in the integration application layer. It parses
`/task create`, `/task list` and `/task move`, delegates task writes to the task
application service, and stores thread links through the integration repository.

## Consequences

Task entities remain provider-agnostic. Telegram list operations can load
thread-linked tasks with one explicit join query. Future Telegram message ids,
users and permissions can be added to the external snapshot without schema
changes.

## Alternatives considered

- adding Telegram fields directly to `Task`;
- creating a separate thread mapping table before broader provider needs are
  known;
- letting the Telegram adapter write task rows directly;
- treating Telegram as a source of truth for task state.

## Follow-up work

- [ ] add Telegram token verification for public webhooks
- [ ] add richer reply formatting once the bot transport is wired
- [ ] support project defaults per chat or thread

