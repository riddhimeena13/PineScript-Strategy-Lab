from app.schemas.backtest import Candle
from app.schemas.pine_runtime import PineBacktestRequest
from app.services.pine_runtime import PineSubsetError, execute_pine_subset


SOURCE = """//@version=6
strategy("EMA Cross", overlay=true)
fast = ta.ema(close, 3)
slow = ta.ema(close, 5)
longSignal = ta.crossover(fast, slow)
shortSignal = ta.crossunder(fast, slow)
if longSignal
    strategy.entry("Long", strategy.long)
if shortSignal
    strategy.close("Long")
"""


def candles():
    prices = [10, 9, 8, 7, 6, 5, 6, 7, 8, 9, 10, 11]
    return [
        Candle(timestamp=f"2027-01-01T09:{i:02d}:00", open=p, high=p + 1,
               low=p - 1, close=p)
        for i, p in enumerate(prices)
    ]


def test_supported_ema_strategy_returns_signals():
    result = execute_pine_subset(SOURCE, candles())
    assert result["runtime"] == "pine-v6-ema-cross-subset-v1"
    assert {item["type"] for item in result["signals"]} <= {"entry_long", "close_long"}


def test_unsupported_pine_features_are_rejected():
    with pytest.raises(PineSubsetError, match="Unsupported Pine statement"):
        execute_pine_subset(SOURCE + "\nplot(close)\n", candles())


def test_non_v6_source_is_rejected():
    with pytest.raises(PineSubsetError, match="Pine Script v6"):
        execute_pine_subset(SOURCE.replace("//@version=6", "//@version=5"), candles())
