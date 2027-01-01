# Backtesting Contract

Every run is reproducible from an immutable strategy version, source hash, engine version, inputs, instrument, timeframe, date range, dataset identity and fill/cost assumptions.

Requirements:
- Chronological bar processing with no future-data access.
- Explicit order timing and fill rules.
- Configurable slippage and current/date-appropriate charges.
- Conservative handling when both stop and target are touched in one OHLC bar and intrabar order is unknown.
- Record each simulated trade and each metric's calculation definition.
- Distinguish gross P&L, costs and net P&L.
