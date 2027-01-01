# PineScript Strategy Lab

A local-first strategy research and backtesting workspace using Zerodha Kite Connect market data. The application supports a deliberately limited Pine Script v6 subset, historical backtesting, strategy versioning, and paper-only simulation.

## Product and safety boundaries

- **Broker/data provider:** Zerodha Kite Connect only.
- **Initial market scope:** NSE cash-equity instruments.
- **Pine support:** documented parser/runtime subset, not the complete TradingView Pine Script compiler.
- **Backtesting:** deterministic EMA crossover engine and supported Pine-subset runtime.
- **Broker execution:** paper/research only. No live broker order placement is implemented.
- **Persistence:** PostgreSQL is the durable store; Redis is available for cache/coordination.
- **Zerodha authentication:** OAuth callback and encrypted session storage are implemented. Actual login requires the user's own Kite app credentials and registered redirect URL.

## Repository layout

- `frontend/`: Next.js + TypeScript dashboard, strategy editor, backtesting and Zerodha connection settings.
- `backend/`: FastAPI API, strategy/version models, compiler validation, backtest runtime and Zerodha adapters.
- `backend/tests/`: backend unit and API tests.
- `docs/`: integration and implementation notes.
- `docker-compose.yml`: local PostgreSQL and Redis services.

## Local setup (Windows PowerShell)

### 1. Prerequisites

Install:
- Python 3.12
- Node.js 20 or newer
- Docker Desktop with Docker Compose
- Git

Clone the repository and open its root folder:

```powershell
git clone https://github.com/riddhimeena13/PineScript-Strategy-Lab.git
cd PineScript-Strategy-Lab
```

### 2. Configure local environment files

```powershell
Copy-Item backend/.env.example backend/.env
Copy-Item frontend/.env.example frontend/.env.local
```

Edit `backend/.env` for local PostgreSQL/Redis values. For Zerodha OAuth testing, fill in the Kite API key and secret and configure the redirect URL exactly as registered in the Kite Developer Console. Generate a Fernet encryption key:

```powershell
cd backend
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
cd ..
```

Set the generated value as `ZERODHA_TOKEN_ENCRYPTION_KEY`. Also set a strong random `ZERODHA_OAUTH_STATE_SECRET` and `ZERODHA_DASHBOARD_TOKEN`. Keep all secrets in the backend environment only; never commit them or send them in chat.

For initial local development without Zerodha credentials, leave the Zerodha values blank. Strategy editing and local/sample-data backtesting can still be exercised; Zerodha endpoints require a valid configured session.

### 3. Start PostgreSQL and Redis

```powershell
docker compose up -d postgres redis
```

### 4. Install backend and apply migrations

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
alembic upgrade head
```

Start the API in this terminal:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

If PowerShell blocks virtual-environment activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal and activate again.

### 5. Start frontend

Open a second terminal from the repository root:

```powershell
cd frontend
npm install
npm run dev
```

Open:
- Frontend: http://localhost:3000
- Backend health: http://127.0.0.1:8000/api/health
- API documentation: http://127.0.0.1:8000/docs

## Implemented capabilities

- Strategy CRUD and immutable strategy versions.
- Monaco-based Pine editor and basic Pine v6 source validation.
- Pine-subset backtest endpoint with strict rejection of unsupported syntax.
- Deterministic EMA crossover backtest endpoint.
- Zerodha NSE instrument search and historical OHLCV data adapter.
- Zerodha OAuth login URL, signed callback state, encrypted PostgreSQL session storage, connection status and disconnect controls.
- Dashboard Zerodha Connection page protected by a backend dashboard token.
- Backend tests, Ruff lint and frontend production build in GitHub Actions.

## Important limitations

- The Pine runtime supports only its explicitly documented subset; it is not a full Pine v6 compiler and does not guarantee TradingView-equivalent results for arbitrary scripts.
- The current Pine runtime supports a narrow long-only EMA crossover/close pattern with configured percentage stop-loss/take-profit. Unsupported statements are rejected.
- Zerodha refresh tokens are not available to every Kite Connect app. If Zerodha does not issue one, the user must complete interactive login again when the access token expires.
- Paper Trading v1 is manual price-marking only: there is no continuous WebSocket feed or automatic background SL/Target watcher. SL/Target checks run when a price snapshot is submitted. Triggered exits are simulated at the configured level and do not model slippage, brokerage, taxes or market impact.\n- Complete NIFTY 50 universe automation, scanner and analytics workflows are not represented as complete features.
- Actual Zerodha OAuth and market-data access cannot be verified by CI without the user's credentials, registered redirect URL and applicable Kite Connect entitlements.
- Never add real broker order-placement calls without a separately approved product and safety review.

## Tests

Backend:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
ruff check app tests
pytest -q
```

Frontend production build:

```powershell
cd frontend
npm run build
```
