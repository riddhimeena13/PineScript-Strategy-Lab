# Pine Script Support Contract

The project implements a deliberately scoped Pine Script v6 subset (Option B), not full TradingView compatibility.

Each feature must be added with:
- grammar and AST coverage,
- static/type validation,
- deterministic runtime semantics,
- unit tests and reference fixtures,
- documented differences from TradingView.

Initial target categories: strategy()/indicator() declarations, primitive inputs, OHLCV/time series, arithmetic/boolean expressions, assignments, if/else, selected ta.* indicators and crossover functions, and selected strategy order functions.

Do not silently ignore unsupported syntax or functions. Report source line/column and a clear diagnostic. Historical and paper modes must share the same runtime implementation.
