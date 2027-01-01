"""Small, explicit Pine v6 execution subset. Unsupported syntax is rejected."""
import re

from app.schemas.backtest import Candle

EMA = re.compile(r"^(\w+)\s*=\s*ta\.ema\(close,\s*(\d{1,3})\)\s*$", re.M)
CROSS = re.compile(r"^(\w+)\s*=\s*ta\.(crossover|crossunder)\((\w+),\s*(\w+)\)\s*$", re.M)
ENTRY = re.compile(r'^if\s+(\w+)\n\s*strategy\.entry\(["\']\w+["\'],\s*strategy\.long\)\s*$', re.M)
CLOSE = re.compile(r'^if\s+(\w+)\n\s*strategy\.close\(["\']\w+["\']\)\s*$', re.M)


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


def execute_pine_subset(source: str, candles: list[Candle]) -> dict:
    """Run two EMA series and their crossover/crossunder long entry/exit conditions."""
    cleaned = "\n".join(line.split("//", 1)[0] for line in source.splitlines())
    assignments, crosses = EMA.findall(cleaned), CROSS.findall(cleaned)
    entries, exits = ENTRY.findall(cleaned), CLOSE.findall(cleaned)
    if not re.search(r"^\s*//@version=6\s*$", source, re.M):
        raise PineSubsetError("Only Pine Script v6 source is supported.")
    if not re.search(r"\bstrategy\s*\(", cleaned):
        raise PineSubsetError("Pine runtime requires a strategy() declaration.")
    if len(assignments) != 2 or len(crosses) != 2 or len(entries) != 1 or len(exits) != 1:
        raise PineSubsetError("Supported subset requires two EMA assignments, one crossover, "
                              "one crossunder, one long entry, and one close.")
    ema_map = {name: int(length) for name, length in assignments}
    if len(ema_map) != 2 or any(not 2 <= n <= 500 for n in ema_map.values()):
        raise PineSubsetError("Use two distinct EMA variables with lengths from 2 to 500.")
    cross_map = {name: (kind, left, right) for name, kind, left, right in crosses}
    if len(cross_map) != 2 or {v[0] for v in cross_map.values()} != {"crossover", "crossunder"}:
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
    signals = []
    for name, (kind, left, right) in cross_map.items():
        a, b = _ema(values, ema_map[left]), _ema(values, ema_map[right])
        for i in range(1, len(candles)):
            fired = (a[i - 1] <= b[i - 1] and a[i] > b[i]) if kind == "crossover" else (
                a[i - 1] >= b[i - 1] and a[i] < b[i])
            if fired:
                signals.append({
                    "type": "entry_long" if name == entry_name else "close_long",
                    "signal_time": candles[i].timestamp,
                    "fill_time": candles[i + 1].timestamp if i + 1 < len(candles) else None,
                    "signal_close": candles[i].close,
                })
    signals.sort(key=lambda item: item["signal_time"])
    return {
        "runtime": "pine-v6-ema-cross-subset-v1",
        "signals": signals,
        "supported_features": ["strategy()", "ta.ema(close, length)", "ta.crossover()",
                               "ta.crossunder()", "strategy.entry(..., strategy.long)",
                               "strategy.close()"],
    }
