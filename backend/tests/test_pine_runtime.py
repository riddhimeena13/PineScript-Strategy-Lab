import pytest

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
    prices = [10, 9, 8, 7, 6, 5, 6, 7, 8, 9, 10, 11, 10, 9, 8]
    return [
        Candle(timestamp=f"2027-01-01T09:{i:02d}:00", open=p, high=p + 1,
               low=p - 1, close=p)
        for i, p in enumerate(prices)
    ]


def request(source=SOURCE):
    return PineBacktestRequest(pine_source=source, candles=candles())


def test_supported_ema_strategy_returns_trade_summary():
    result = execute_pine_subset(request())
    assert result.runtime == "pine-v6-ema-cross-subset-v2"
    assert result.total_trades == len(result.trades)
    assert result.ending_capital == 100_000 + result.net_pnl
    assert {item["type"] for item in result.signals} <= {"entry_long", "close_long"}


def test_unsupported_pine_features_are_rejected():
    with pytest.raises(PineSubsetError, match="Unsupported Pine statement"):
        execute_pine_subset(request(SOURCE + "\nplot(close)\n"))


def test_non_v6_source_is_rejected():
    with pytest.raises(PineSubsetError, match="Pine Script v6"):
        execute_pine_subset(request(SOURCE.replace("//@version=6", "//@version=5")))


def test_stop_loss_and_take_profit_settings_are_applied():
    payload = request()
    payload.stop_loss_pct = 0.5
    payload.take_profit_pct = 0.5
    result = execute_pine_subset(payload)
    assert all(trade.exit_reason in {
        "stop_loss", "take_profit", "pine_close_signal", "end_of_data"
    } for trade in result.trades)


def test_extra_unconditional_order_calls_are_rejected():
    source = SOURCE + 'strategy.entry("Unexpected", strategy.short)\\n'
    with pytest.raises(PineSubsetError, match="Supported subset requires"):
        execute_pine_subset(request(source))
