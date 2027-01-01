"""Restricted Pine v6 strategy subset evaluator with deterministic paper fills."""
import re

from app.schemas.pine_runtime import PineBacktestRequest, PineBacktestResponse, PineBacktestTrade

EMA = re.compile(r"^(\w+)\s*=\s*ta\.ema\(close,\s*(\d{1,3})\)\s*$", re.MULTILINE)
CROSS = re.compile(
    r"^(\w+)\s*=\s*ta\.(crossover|crossunder)\((\w+),\s*(\w+)\)\s*$",
    re.MULTILINE,
)
ENTRY = re.compile(
    r'^if\s+(\w+)\n\s*strategy\.entry\(["\']\w+["\'],\s*strategy\.long\)\s*$',
    re.MULTILINE,
)
CLOSE = re.compile(
    r'^if\s+(\w+)\n\s*strategy\.close\(["\']\w+["\']\)\s*$',
    re.MULTILINE,
)


class PineSubsetError(ValueError):
    pass


def _ema(values: list[float], length: int) -> list[float]:
    alpha = 2 / (length + 1)
    current = values[0]
    output = []
    for value in values:
        current = alpha * value + (1 - alpha) * current
        output.append(current)
    return output


def execute_pine_subset(payload: PineBacktestRequest) -> PineBacktestResponse:
    """Evaluate two EMA cross signals; fill at next open and apply protective SL/TP."""
    source, candles = payload.pine_source, payload.candles
    cleaned = "\n".join(line.split("//", 1)[0] for line in source.splitlines())
    assignments, crosses = EMA.findall(cleaned), CROSS.findall(cleaned)
    entries, exits = ENTRY.findall(cleaned), CLOSE.findall(cleaned)
    entry_calls = re.findall(r"\\bstrategy\\s*\\.\\s*entry\\s*\\(", cleaned)
    close_calls = re.findall(r"\\bstrategy\\s*\\.\\s*close\\s*\\(", cleaned)
    if not re.search(r"^\s*//@version=6\s*$", source, re.MULTILINE):
        raise PineSubsetError("Only Pine Script v6 source is supported.")
    if not re.search(r"\bstrategy\s*\(", cleaned):
        raise PineSubsetError("Pine runtime requires a strategy() declaration.")
    if (len(assignments) != 2 or len(crosses) != 2 or len(entries) != 1 or len(exits) != 1
            or len(entry_calls) != 1 or len(close_calls) != 1):
        raise PineSubsetError(
            "Supported subset requires two EMA assignments, one crossover, one crossunder, "
            "one conditional long entry, and one conditional close."
        )
    ema_map = {name: int(length) for name, length in assignments}
    if len(ema_map) != 2 or any(not 2 <= length <= 500 for length in ema_map.values()):
        raise PineSubsetError("Use two distinct EMA variables with lengths from 2 to 500.")
    cross_map = {name: (kind, left, right) for name, kind, left, right in crosses}
    if len(cross_map) != 2 or {value[0] for value in cross_map.values()} != {
        "crossover", "crossunder"
    }:
        raise PineSubsetError("Define one crossover and one crossunder signal.")
    if any(left not in ema_map or right not in ema_map or left == right
           for _, left, right in cross_map.values()):
        raise PineSubsetError("Cross signals must reference the two EMA variables.")
    entry_name, exit_name = entries[0], exits[0]
    if (entry_name not in cross_map or exit_name not in cross_map
            or cross_map[entry_name][0] != "crossover"
            or cross_map[exit_name][0] != "crossunder"):
        raise PineSubsetError("Long entry must use crossover; close must use crossunder.")
    allowed = re.compile(
        r'^\s*(?://@version=6|strategy\s*\(.*|\w+\s*=\s*ta\.ema\(close,\s*\d+\)|'
        r'\w+\s*=\s*ta\.(?:crossover|crossunder)\(\w+,\s*\w+\)|'
        r'if\s+\w+|strategy\.(?:entry|close)\(.*)\s*$'
    )
    for line in cleaned.splitlines():
        if line.strip() and not allowed.match(line):
            raise PineSubsetError(f"Unsupported Pine statement: {line.strip()[:80]}")
    if len(candles) < max(ema_map.values()) + 2:
        raise PineSubsetError("Not enough candles for the requested EMA lengths.")

    values = [item.close for item in candles]
    signal_by_index: dict[int, str] = {}
    for name, (kind, left, right) in cross_map.items():
        fast, slow = _ema(values, ema_map[left]), _ema(values, ema_map[right])
        for index in range(1, len(candles)):
            crossed = (
                fast[index - 1] <= slow[index - 1] and fast[index] > slow[index]
                if kind == "crossover"
                else fast[index - 1] >= slow[index - 1] and fast[index] < slow[index]
            )
            if crossed:
                signal_by_index[index] = "entry_long" if name == entry_name else "close_long"

    signals = [
        {
            "type": signal_type,
            "signal_time": candles[index].timestamp,
            "fill_time": candles[index + 1].timestamp if index + 1 < len(candles) else None,
            "signal_close": candles[index].close,
        }
        for index, signal_type in sorted(signal_by_index.items())
    ]

    trades: list[PineBacktestTrade] = []
    position: dict[str, float | str] | None = None
    equity = payload.initial_capital
    peak = equity
    max_drawdown = 0.0
    stop_fraction = payload.stop_loss_pct / 100
    target_fraction = payload.take_profit_pct / 100

    for index, candle in enumerate(candles):
        if position is not None:
            entry = float(position["entry_price"])
            stop_price = entry * (1 - stop_fraction)
            target_price = entry * (1 + target_fraction)
            exit_price = None
            reason = ""
            if candle.low <= stop_price:
                exit_price, reason = stop_price, "stop_loss"
            elif candle.high >= target_price:
                exit_price, reason = target_price, "take_profit"
            elif signal_by_index.get(index - 1) == "close_long":
                exit_price, reason = candle.open, "pine_close_signal"
            if exit_price is not None:
                pnl = (exit_price - entry) * payload.quantity
                equity += pnl
                trades.append(PineBacktestTrade(
                    side="long", entry_time=str(position["entry_time"]),
                    exit_time=candle.timestamp, entry_price=round(entry, 4),
                    exit_price=round(exit_price, 4), quantity=payload.quantity,
                    pnl=round(pnl, 2), exit_reason=reason,
                ))
                position = None

        if position is None and signal_by_index.get(index) == "entry_long" and index + 1 < len(candles):
            next_candle = candles[index + 1]
            position = {"entry_price": next_candle.open, "entry_time": next_candle.timestamp}

        peak = max(peak, equity)
        if peak > 0:
            max_drawdown = max(max_drawdown, (peak - equity) / peak * 100)

    if position is not None:
        last = candles[-1]
        entry = float(position["entry_price"])
        pnl = (last.close - entry) * payload.quantity
        equity += pnl
        trades.append(PineBacktestTrade(
            side="long", entry_time=str(position["entry_time"]), exit_time=last.timestamp,
            entry_price=round(entry, 4), exit_price=last.close, quantity=payload.quantity,
            pnl=round(pnl, 2), exit_reason="end_of_data",
        ))

    wins = sum(trade.pnl > 0 for trade in trades)
    losses = sum(trade.pnl < 0 for trade in trades)
    net_pnl = sum(trade.pnl for trade in trades)
    return PineBacktestResponse(
        runtime="pine-v6-ema-cross-subset-v2",
        total_trades=len(trades),
        winning_trades=wins,
        losing_trades=losses,
        win_rate_pct=round(wins / len(trades) * 100, 2) if trades else 0.0,
        net_pnl=round(net_pnl, 2),
        ending_capital=round(payload.initial_capital + net_pnl, 2),
        max_drawdown_pct=round(max_drawdown, 2),
        trades=trades,
        signals=signals,
        supported_features=[
            "strategy()", "ta.ema(close, length)", "ta.crossover()", "ta.crossunder()",
            "strategy.entry(..., strategy.long)", "strategy.close()",
            "percentage stop loss and take profit (simulator settings)",
        ],
    )
