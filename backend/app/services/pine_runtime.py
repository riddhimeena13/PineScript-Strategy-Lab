"""Small, explicit Pine v6 execution subset. Unsupported syntax is rejected, never guessed."""
import re

from app.schemas.backtest import Candle

EMA_ASSIGNMENT = re.compile(
    r"^\s*(\w+)\s*=\s*ta\.ema\(close,\s*(\d{1,3})\)\s*$", re.MULTILINE
)
CROSS_ASSIGNMENT = re.compile(
    r"^\s*(\w+)\s*=\s*ta\.(crossover|crossunder)\((\w+),\s*(\w+)\)\s*$",
    re.MULTILINE,
)
ENTRY = re.compile(
    r'^\s*if\s+(\w+)\s*\n\s*strategy\.entry\(["\']\w+["\'],\s*strategy\.long\)\s*$',
    re.MULTILINE,
)
CLOSE = re.compile(
    r'^\s*if\s+(\w+)\s*\n\s*strategy\.close\(["\']\w+["\']\)\s*$',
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


def execute_pine_subset(source: str, candles: list[Candle]) -> dict:
    """Evaluate EMA crossover/crossunder long-only strategy subset on supplied OHLC candles."""
    cleaned = "\n".join(line.split("//", 1)[0] for line in source.splitlines())
    assignments = EMA_ASSIGNMENT.findall(cleaned)
    crosses = CROSS_ASSIGNMENT.findall(cleaned)
    entries = ENTRY.findall(cleaned)
    closes = CLOSE.findall(cleaned)

    if not re.search(r"^\s*//@version=6\s*$", source, re.MULTILINE):
        raise PineSubsetError("Only Pine Script v6 source is supported.")
    if not re.search(r"\bstrategy\s*\(", cleaned):
        raise PineSubsetError("Pine runtime requires a strategy() declaration.")
    if len(assignments) != 2 or len(crosses) != 2 or len(entries) != 1 or len(closes) != 1:
        raise PineSubsetError(
            "Supported subset: exactly two ta.ema(close, length) assignments, one "
            "ta.crossover/ta.crossunder assignment, one conditional strategy.entry(..., "
            "strategy.long), and one conditional strategy.close(...)."
        )

    names = {name for name, _ in assignments}
    ema_map = {name: int(length) for name, length in assignments}
    if not all(2 <= length <= 500 for length in ema_map.values()):
        raise PineSubsetError("EMA lengths must be between 2 and 500.")
    signal_name, cross_kind, left, right = crosses[0]
    if left not in names or right not in names or left == right:
        raise PineSubsetError("Crossover arguments must reference the two EMA variables.")
    if entries[0] != signal_name or closes[0] != signal_name:
        raise PineSubsetError("Entry and close conditions must use the crossover signal variable.")
    if len(candles) < max(ema_map.values()) + 2:
        raise PineSubsetError("Not enough candles for the requested EMA lengths.")

    values = [item.close for item in candles]
    first = _ema(values, ema_map[left])
    second = _ema(values, ema_map[right])
    signals = []
    for i in range(1, len(candles)):
        if cross_kind == "crossover":
            fired = first[i - 1] <= second[i - 1] and first[i] > second[i]
        else:
            fired = first[i - 1] >= second[i - 1] and first[i] < second[i]
        if fired:
            signals.append({
                "type": "entry_long" if cross_kind == "crossover" else "close_long",
                "signal_time": candles[i].timestamp,
                "fill_time": candles[i + 1].timestamp if i + 1 < len(candles) else None,
                "signal_close": candles[i].close,
            })
    return {"runtime": "pine-v6-ema-cross-subset-v1", "signals": signals,
            "supported_features": ["strategy()", "ta.ema(close, length)",
                                   "ta.crossover()", "ta.crossunder()",
                                   "strategy.entry(..., strategy.long)", "strategy.close()"]}
