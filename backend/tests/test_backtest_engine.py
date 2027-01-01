from app.schemas.backtest import BacktestRequest, Candle
from app.services.backtest_engine import ema, rsi, run_backtest


def test_ema_returns_one_value_per_input() -> None:
    values = ema([10.0, 11.0, 12.0, 13.0], 2)
    assert len(values) == 4
    assert values[0] == 10.0
    assert values[-1] > values[-2]


def test_rsi_is_bounded_and_detects_uptrend() -> None:
    values = rsi([float(i) for i in range(1, 20)], 5)
    assert values[5] == 100.0
    assert all(value is None or 0 <= value <= 100 for value in values)


def test_backtest_returns_metrics_and_closes_open_position() -> None:
    prices = [10, 9, 8, 9, 10, 12, 13, 12, 11]
    candles = [
        Candle(timestamp=f"2027-01-01T09:{i:02d}:00Z", open=p, high=p + 0.5, low=p - 0.5, close=p)
        for i, p in enumerate(prices)
    ]
    request = BacktestRequest(
        candles=candles,
        fast_ema=2,
        slow_ema=3,
        rsi_length=2,
        stop_loss_pct=10,
        take_profit_pct=20,
    )
    result = run_backtest(request)
    assert result.mode == "backtest-only"
    assert result.total_trades == len(result.trades)
    assert result.ending_capital == request.initial_capital + result.net_pnl
    assert result.total_trades >= 1
    assert result.trades[-1].exit_reason in {"opposite_signal", "end_of_data", "stop_loss", "take_profit"}
