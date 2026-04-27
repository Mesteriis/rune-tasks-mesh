# ADR-1104: MCP tool adapter

- Status: Accepted
- Date: 2026-04-27
- Deciders: avm
- Supersedes:
- Superseded by:

## Related ADRs

- [ADR-1100](./1100-local-first-task-mesh-source-of-truth.md)
- [ADR-1102](./1102-integration-adapter-boundary.md)
- [ADR-1103](./1103-sync-merge-policy.md)

## Context

Runa Task Mesh needs MCP-driven task creation, task updates, task moves and
sync actions. MCP is a transport/integration concern, not part of the task or
sync domain model.

## Decision

Implement an MCP-style tool adapter in `apps/integrations/application`. The
adapter exposes tool descriptors for `create_task`, `update_task`, `move_task`
and `sync_task`, validates tool arguments with typed Pydantic models, and
delegates to existing task and sync application services.

The first transport surface is an HTTP route under `/api/v1/integrations/mcp`
that lists and calls tools. This keeps the tool layer testable and ready to be
mounted behind a real MCP server transport without changing task or sync
services.

## Consequences

MCP clients use the same local-first command path as the UI and API. Tool
handlers do not bypass Unit of Work commits, task events or sync merge policy.

## Alternatives considered

- adding MCP-specific methods to task command services;
- exposing database repositories directly as tools;
- implementing only an HTTP API and calling it MCP-compatible without tool
  descriptors;
- adding an MCP runtime dependency before the local command surface was stable.

## Follow-up work

- [ ] mount these tool descriptors into a production MCP server transport
- [ ] add authorization policy for remote MCP clients
- [ ] add audit logging around tool calls once user identity is available

