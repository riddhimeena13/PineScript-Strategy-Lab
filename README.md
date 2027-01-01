# PineScript Strategy Lab

A Zerodha-market-data-only research platform for authoring a supported Pine Script v6 subset, historical backtesting, and live-data paper trading.

## Approved product constraints

- Pine Script engine: Option B — a documented parser/compiler/runtime subset.
- Broker: Zerodha Kite Connect only.
- Market: NSE Equity; NIFTY 50 is the initial universe.
- Testing: historical backtesting and live paper trading.
- Execution safety: paper-only. No live broker order placement is implemented or permitted.
- PostgreSQL is the durable source of truth. Redis is for cache/queue/coordination only.

## Repository layout

- `frontend/`: Next.js + TypeScript application.
- `backend/`: FastAPI application and modular trading engines.
- `docs/`: architecture, security, data and execution contracts.
- `docker-compose.yml`: local PostgreSQL and Redis services.

## Quick start

1. Copy `backend/.env.example` to `backend/.env` and adjust local values.
2. Copy `frontend/.env.example` to `frontend/.env.local`.
3. Start infrastructure:

   ```bash
   docker compose up -d postgres redis
   ```

4. Start backend:

   ```bash
   cd backend
   python -m venv .venv
   # Windows: .venv\\Scripts\\activate
   # Linux/macOS: source .venv/bin/activate
   pip install -e ".[dev]"
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```

5. Apply the initial database migration from the backend directory:

   ```bash
   alembic upgrade head
   ```

6. Start frontend in another terminal:

   ```bash
   cd frontend
   npm install
   npm run dev
   ```

Frontend: http://localhost:3000  
Backend health: http://127.0.0.1:8000/api/health  
API docs: http://127.0.0.1:8000/docs

## Current implementation status

Phase 1 foundation is committed as a starter application. It includes a FastAPI health endpoint, Next.js dashboard shell, PostgreSQL settings models and initial Alembic migration, Docker Compose infrastructure, and CI. The current starter is not a completed trading platform. Compiler, Zerodha authentication/data integration, historical backtesting, paper execution, scanner and analytics are planned phases and must not be represented as operational until implemented and tested.

## Safety

Never add real order-placement calls. Keep Zerodha credentials on the backend only. Do not commit secrets. Paper sessions and trading records must be persisted in PostgreSQL before any paper engine is activated.
