# Phase 1 — Foundation

## Scope

- Monorepo layout and developer documentation.
- Next.js TypeScript frontend shell.
- FastAPI service shell and health endpoint.
- Typed application configuration.
- PostgreSQL and Redis local infrastructure.
- Initial CI checks.

## Acceptance checklist

- [x] Backend installs and starts in CI.
- [x] Initial settings models and Alembic migration are present.
- [ ] `GET /api/health` returns service health.
- [ ] Frontend dependencies install and production build succeeds (CI verification pending).\n- [x] Strategy CRUD API and immutable source-version persistence added.\n- [x] Strategy list and Monaco editor screens added.
- [ ] PostgreSQL and Redis start via Docker Compose.
- [ ] CI runs backend tests and frontend build.
- [ ] No broker credentials or real-order code are present.
- [ ] Environment examples contain placeholders only.

## Phase 2 progress\n\nThe first strategy-management slice is now present: create/list/read/update metadata/archive endpoints, immutable source versions with SHA-256 hashes, a strategy list screen and a Monaco-based editor. Compiler validation is not yet implemented; the editor currently provides syntax colouring only.\n\n## Not included in Phase 1

No Pine compiler, real Zerodha session handling, market feed, backtest results, paper order simulation or real trading. These belong to later phases and must be implemented with dedicated tests.
