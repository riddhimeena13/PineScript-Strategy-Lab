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
- [ ] Frontend dependencies install and production build succeeds (CI verification pending).
- [ ] PostgreSQL and Redis start via Docker Compose.
- [ ] CI runs backend tests and frontend build.
- [ ] No broker credentials or real-order code are present.
- [ ] Environment examples contain placeholders only.

## Not included in Phase 1

No Pine compiler, real Zerodha session handling, market feed, backtest results, paper order simulation or real trading. These belong to later phases and must be implemented with dedicated tests.
