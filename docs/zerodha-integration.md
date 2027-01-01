# Zerodha Integration Contract

Zerodha Kite Connect is the only broker/data provider in scope.

## Implemented read-only market data

- Backend-only credentials: `ZERODHA_API_KEY` and `ZERODHA_ACCESS_TOKEN`.
- `GET /api/market-data/instruments?q=REL&exchange=NSE` searches the NSE equity instrument master and resolves instrument tokens automatically. The instrument list is cached in process memory for one hour.
- `GET /api/market-data/historical` accepts an instrument token, date range and supported candle interval and returns normalized OHLCV candles.
- The Backtesting Lab can search symbols, select an instrument and fetch historical candles without manual token entry.
- The adapter uses the official `kiteconnect` Python SDK. SDK calls run in a worker thread so they do not block the async API event loop.

## Backend setup

Copy the variables from `backend/.env.example` into the backend `.env` file and configure the API key and current access token there. Never place either value in frontend environment variables or commit them. Kite access tokens expire and must be refreshed through the normal Kite login/session process; an OAuth/login callback flow is not yet implemented in this phase.

Historical data availability depends on the Kite Connect app's market-data entitlement. API errors are returned as a clear service error; they are not replaced with fabricated candles.

## Current boundaries and next work

- Initial instrument search is restricted to NSE cash-equity instruments.
- The instrument master cache is process-local; durable daily synchronization into PostgreSQL is a follow-up task.
- Historical requests are limited to 365 days per request and supported intervals are validated.
- Live WebSocket market data, durable instrument master sync and automated token login/refresh are not yet implemented.
- Paper-only safety: this adapter exposes no order placement, modification or cancellation methods. Do not add them.
