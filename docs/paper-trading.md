# Paper Trading Contract

Paper trading consumes live Zerodha market data but must never transmit orders to Zerodha.

Required state machine: signal -> virtual order -> fills -> position -> exit -> closed trade.

Reliability:
- PostgreSQL is authoritative for sessions, orders, fills, positions, events and checkpoints.
- Use durable idempotency keys and transactional state transitions.
- Restore runtime and positions after restart; never blindly replay old ticks into duplicate orders.
- Halt new entries on stale/missing feed or unresolved instrument mapping.
- Stopping a strategy blocks new entries; risk monitoring remains active for existing virtual positions until closed or explicitly handled.
