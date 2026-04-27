# ADR-1106: Belovodye task flow workspace

- Status: Accepted
- Date: 2026-04-27
- Deciders: avm
- Supersedes:
- Superseded by:

## Related ADRs

- [ADR-1101](./1101-fastapi-served-task-workspace.md)
- [ADR-1103](./1103-sync-merge-policy.md)
- [ADR-1104](./1104-mcp-tool-adapter.md)

## Context

The task workspace must communicate a local-first orchestration mesh rather
than a generic task board. The UI needs to show task flow, integration state and
realtime events while staying inside the vendored `ww-ui-kit` design system and
the FastAPI-served SSR/runtime model.

## Decision

Use the `ww-ui-kit` Belovodye theme as the runtime theme for the frontend.
Render the workspace as a single control-plane surface with:

- a top project selector and command band;
- Kanban columns styled as task-flow channels;
- task cards with status aura, provider glyphs and sync-state indicators;
- a topology strip above the board to show flow distribution;
- a realtime activity timeline fed by SSE task, sync, integration and MCP
  events.

Interaction animation remains in the frontend feature layer. Domain models,
integration adapters and sync merge logic do not receive UI state.

## Consequences

The board reads as a living task-flow system while preserving the existing
Clean Architecture boundaries. Realtime visual pulse state is local UI state and
can be replaced later by richer animation primitives without changing backend
contracts.

## Alternatives considered

- keeping the neutral light dashboard treatment from the template;
- building a separate frontend container for a richer UI runtime;
- adding visualization state to task domain objects;
- replacing `ww-ui-kit` with bespoke components.

## Follow-up work

- [ ] add a graph mode for explicit task relationships once relation data
      exists
- [ ] replace provider glyph fallbacks with approved icon assets if the design
      system adds them
- [ ] add event filters for high-volume integration streams
