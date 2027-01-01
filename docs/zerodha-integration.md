# Zerodha Integration Contract

Zerodha Kite Connect is the only broker/data provider in scope. This integration is read-only and paper-trading focused.

## Dashboard login

1. Configure the backend environment variables listed in `backend/.env.example`.
2. Register `ZERODHA_REDIRECT_URL` exactly in the Kite Developer Console. The redirect must point to `/api/zerodha/callback`.
3. Run database migrations before starting the API.
4. Enter the backend `ZERODHA_DASHBOARD_TOKEN` in Dashboard → Zerodha Connection to unlock controls.
5. Click Connect with Zerodha and complete the Kite login.
6. The callback exchanges the short-lived request token server-side and stores the resulting session encrypted in PostgreSQL.

Endpoints:
- `POST /api/zerodha/login` (Bearer dashboard token required) returns the official Kite login URL.
- `GET /api/zerodha/callback` validates signed, time-limited OAuth state and exchanges the request token.
- `GET /api/zerodha/status` checks the current Kite profile/session.
- `POST /api/zerodha/refresh` renews the session only when Zerodha issued an eligible refresh token.
- `DELETE /api/zerodha/session` removes the saved encrypted session.

## Credentials and token safety

- Keep `ZERODHA_API_KEY`, `ZERODHA_API_SECRET`, `ZERODHA_TOKEN_ENCRYPTION_KEY`, `ZERODHA_OAUTH_STATE_SECRET`, and `ZERODHA_DASHBOARD_TOKEN` only in the backend environment. The dashboard token protects connection controls.
- Generate a Fernet key with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
- Use a long random value for `ZERODHA_OAUTH_STATE_SECRET`.
- Never commit credentials or put API secrets/access tokens in frontend environment variables.
- Session tokens are encrypted before being stored in the existing PostgreSQL `system_settings` row.

## Daily token policy

Kite access tokens normally expire the following morning. Zerodha only provides refresh tokens to certain approved platforms. If a refresh token is present, the backend attempts renewal automatically after the login date rolls over. If no refresh token was issued, the user must click Connect with Zerodha and complete Kite login again for the new trading day. Background login without user authorization is not supported.

## Read-only market data

- `GET /api/market-data/instruments?q=REL&exchange=NSE` searches NSE cash-equity instruments and resolves tokens automatically. The instrument list is cached in process memory for one hour.
- `GET /api/market-data/historical` returns normalized OHLCV candles.
- Historical requests are limited to 365 days and supported intervals are validated.
- Market-data availability depends on the Kite Connect app's entitlement.
- The adapter exposes no order placement, modification or cancellation methods.
- Live WebSocket streaming and durable instrument-master synchronization are not implemented yet.
