# Architecture

## Architectural approach

Start with a modular monolith. Keep domain boundaries explicit so high-load components can later be extracted into workers/services without prematurely introducing distributed-system complexity.

## Runtime flow

1. The frontend submits an immutable strategy version for compilation.
2. The compiler validates the supported Pine subset and emits a typed intermediate representation.
3. A controlled runtime evaluates that representation against ordered bars.
4. Backtesting supplies historical bars and a deterministic fill simulator.
5. Paper trading supplies completed/live bars and a paper-only broker emulator.
6. Both modes use the same strategy runtime and strategy version; fill assumptions are explicitly mode-specific.

## Core modules

- API/application: authentication, strategy management, compiler, backtest, paper, instruments, settings.
- Pine engine: lexer, parser, AST, type checker, IR, runtime, built-in functions.
- Market data: Zerodha adapter, instrument registry, historical service, WebSocket manager, tick and candle engines.
- Backtesting: runner, order/fill simulation, costs, metrics.
- Paper trading: paper broker, order/position state machine, risk checks, recovery.
- Persistence: repositories and PostgreSQL models.
- Coordination: Redis for ephemeral cache and job coordination only.

## Critical invariants

- Never execute arbitrary generated Python with unrestricted eval/exec.
- Unsupported Pine features must fail compilation with line/column diagnostics.
- No lookahead: strategy decisions cannot read future bars.
- Strategy versions and completed trade records are immutable.
- No duplicate order from repeated events: durable idempotency keys and unique constraints.
- Stale or missing market data blocks new entries.
- Backtests and paper sessions record source hash, engine version, inputs, timeframe, data range and fill assumptions.
- Paper mode must not invoke broker order-placement APIs.
- Store timestamps in UTC; render in Asia/Kolkata.
