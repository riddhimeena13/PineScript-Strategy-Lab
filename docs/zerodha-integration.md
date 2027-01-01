# Zerodha Integration Contract

Zerodha Kite Connect is the only broker/data provider in scope.

Initial integration requirements:
- Credentials and access tokens remain backend-only.
- Never commit API keys, secrets or access tokens.
- Instrument master is synchronized and stored locally; users never enter instrument tokens manually.
- Historical candle API is used for historical data, subject to provider limits.
- WebSocket is used for live market data; candle construction is owned by the market-data module.
- Reconnects, stale data and subscription limits must be observable and tested.

Safety boundary: this application is paper-only. The Zerodha adapter must not implement or call order placement, modification or cancellation endpoints.
