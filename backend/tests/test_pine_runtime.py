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

GOLD_WAVE_SOURCE = """//@version=6
indicator("GOLD WAVE PRO v3.0", overlay=true)
fastLen = input.int(9, "EMA Fast")
slowLen = input.int(21, "EMA Slow")
trendLen = input.int(50, "EMA Trend")
rsiLen = input.int(14, "RSI Length")
buyRSI = input.int(55, "Buy RSI")
sellRSI = input.int(45, "Sell RSI")
adxLen = input.int(14, "ADX Length")
adxSmooth = input.int(14, "ADX Smoothing")
minADX = input.float(18, "Minimum ADX")
useVWAP = input.bool(true, "VWAP Filter")
atrLen = input.int(14, "ATR Length")
slMult = input.float(1.5, "SL ATR Multiplier")
rr1 = input.float(1.0, "Target 1 RR")
rr2 = input.float(2.0, "Target 2 RR")
v = ta.vwap(hlc3)
[plusDI, minusDI, adxValue] = ta.dmi(adxLen, adxSmooth)
buySignal = barstate.isconfirmed
"""


def gold_candles(with_volume=True):
    result = []
    price = 2000.0
    for i in range(180):
        price += (1.2 if (i // 12) % 2 == 0 else -1.0) + (0.2 if i % 3 == 0 else -0.1)
        result.append(Candle(
            timestamp=f"2027-01-01T09:{i:03d}:00",
            open=price - 0.2, high=price + 1.0, low=price - 1.0, close=price,
            volume=1000 + i if with_volume else None,
        ))
    return result


def test_gold_wave_indicator_subset_accepts_ohlcv_and_returns_runtime():
    payload = PineBacktestRequest(pine_source=GOLD_WAVE_SOURCE, candles=gold_candles())
    result = execute_pine_subset(payload)
    assert result.runtime == "gold-wave-pro-v3-subset-v1"
    assert "session-cumulative volume-weighted VWAP" in result.supported_features


def test_gold_wave_vwap_requires_volume_when_enabled():
    payload = PineBacktestRequest(pine_source=GOLD_WAVE_SOURCE, candles=gold_candles(False))
    with pytest.raises(PineSubsetError, match="candle volume is missing"):
        execute_pine_subset(payload)



def test_gold_wave_rejects_strategy_declaration_with_clear_message():
    source = GOLD_WAVE_SOURCE.replace('indicator("GOLD WAVE PRO v3.0"', 'strategy("GOLD WAVE PRO v3.0"')
    with pytest.raises(PineSubsetError, match="must use indicator"):
        execute_pine_subset(PineBacktestRequest(pine_source=source, candles=gold_candles()))


def test_gold_wave_rejects_all_zero_volume_when_vwap_enabled():
    candles_with_zero_volume = [
        Candle(timestamp=c.timestamp, open=c.open, high=c.high, low=c.low,
               close=c.close, volume=0)
        for c in gold_candles()
    ]
    payload = PineBacktestRequest(pine_source=GOLD_WAVE_SOURCE, candles=candles_with_zero_volume)
    with pytest.raises(PineSubsetError, match="zero volume for every candle"):
        execute_pine_subset(payload)
