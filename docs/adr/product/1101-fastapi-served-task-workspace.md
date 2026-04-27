# ADR-1101: FastAPI-served task workspace

- Status: Accepted
- Date: 2026-04-27
- Deciders: avm
- Supersedes:
- Superseded by:

## Related ADRs

- [ADR-1100](./1100-local-first-task-mesh-source-of-truth.md)
- [ADR-0023](../architecture/0023-layer-the-frontend-into-app-pages-features-entities-and-shared.md)
- [ADR-0024](../architecture/0024-introduce-a-ui-adapter-layer-ready-for-external-kits.md)

## Context

Runa Task Mesh needs a local operator workspace without a separate frontend
runtime container. The template already provides a layered Vue app, while the
project requirement says FastAPI must serve the browser surface.

## Decision

The frontend remains a layered Vue application under `src/frontend`, uses
vendored `ww-ui-kit` source for workspace components and styling, and is built
into static assets that the FastAPI backend serves from the same container.

FastAPI owns `/api/*` and `/api/v1/events/stream`; non-API browser routes fall
back to the built frontend shell. The first workspace screen is the task mesh
kanban board, with project selection, task creation, drag/drop moves,
optimistic updates and an SSE-backed activity feed.

## Consequences

Local Docker starts PostgreSQL, Redis and one backend app container. The same
origin serves API calls, realtime events and frontend assets, so the local
runtime avoids proxy/container drift.

The frontend build remains testable with the template's Vite tooling, but the
deployment unit is backend-owned.

## Alternatives considered

- keeping the template's separate nginx frontend container;
- replacing the Vue app with handwritten server templates;
- importing the UI kit from npm instead of vendoring the provided repository;
- omitting SSE until external sync was implemented.

## Follow-up work

- [ ] add browser-level smoke coverage once the sync and seed flows settle
- [ ] connect sync engine events to the same SSE stream
- [ ] document production asset caching policy
