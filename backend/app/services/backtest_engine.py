from app.schemas.backtest import BacktestRequest, BacktestResponse, BacktestTrade


def ema(values: list[float], length: int) -> list[float]:
    alpha = 2 / (length + 1)
    result: list[float] = []
    current = values[0]
    for value in values:
        current = alpha * value + (1 - alpha) * current
        result.append(current)
    return result


def rsi(values: list[float], length: int) -> list[float | None]:
    result: list[float | None] = [None] * len(values)
    if len(values) <= length:
        return result
    gains = [max(values[i] - values[i - 1], 0.0) for i in range(1, len(values))]
    losses = [max(values[i - 1] - values[i], 0.0) for i in range(1, len(values))]
    avg_gain = sum(gains[:length]) / length
    avg_loss = sum(losses[:length]) / length

    def value(gain: float, loss: float) -> float:
        if loss == 0:
            return 100.0 if gain > 0 else 50.0
        return 100 - 100 / (1 + gain / loss)

    result[length] = value(avg_gain, avg_loss)
    for index in range(length + 1, len(values)):
        avg_gain = (avg_gain * (length - 1) + gains[index - 1]) / length
        avg_loss = (avg_loss * (length - 1) + losses[index - 1]) / length
        result[index] = value(avg_gain, avg_loss)
    return result


def run_backtest(request: BacktestRequest) -> BacktestResponse:
    candles = request.candles
    closes = [c.close for c in candles]
    fast = ema(closes, request.fast_ema)
    slow = ema(closes, request.slow_ema)
    momentum = rsi(closes, request.rsi_length)

    trades: list[BacktestTrade] = []
    position: dict[str, float | str] | None = None
    equity = request.initial_capital
    peak = equity
    max_drawdown = 0.0

    for index in range(1, len(candles)):
        candle = candles[index]
        crossed_up = fast[index - 1] <= slow[index - 1] and fast[index] > slow[index]
        crossed_down = fast[index - 1] >= slow[index - 1] and fast[index] < slow[index]

        if position is not None:
            entry = float(position["entry_price"])
            stop = entry * (1 - request.stop_loss_pct / 100)
            target = entry * (1 + request.take_profit_pct / 100)
            exit_price: float | None = None
            reason = ""
            # Conservative intrabar assumption: if both levels are touched, stop wins.
            if candle.low <= stop:
                exit_price, reason = stop, "stop_loss"
            elif candle.high >= target:
                exit_price, reason = target, "take_profit"
            elif crossed_down:
                exit_price, reason = candle.close, "opposite_signal"

            if exit_price is not None:
                pnl = (exit_price - entry) * request.quantity
                equity += pnl
                trades.append(
                    BacktestTrade(
                        side="long",
                        entry_time=str(position["entry_time"]),
                        exit_time=candle.timestamp,
                        entry_price=entry,
                        exit_price=exit_price,
                        quantity=request.quantity,
                        pnl=round(pnl, 2),
                        exit_reason=reason,
                    )
                )
                position = None

        if (
            position is None
            and crossed_up
            and (not request.rsi_filter or (momentum[index] is not None and momentum[index] > 50))
            and index + 1 < len(candles)
        ):
            # Signal is evaluated on close; fill is the next candle open.
            next_candle = candles[index + 1]
            position = {"entry_price": next_candle.open, "entry_time": next_candle.timestamp}

        peak = max(peak, equity)
        if peak > 0:
            max_drawdown = max(max_drawdown, (peak - equity) / peak * 100)

    if position is not None:
        last = candles[-1]
        entry = float(position["entry_price"])
        pnl = (last.close - entry) * request.quantity
        equity += pnl
        trades.append(
            BacktestTrade(
                side="long",
                entry_time=str(position["entry_time"]),
                exit_time=last.timestamp,
                entry_price=entry,
                exit_price=last.close,
                quantity=request.quantity,
                pnl=round(pnl, 2),
                exit_reason="end_of_data",
            )
        )

    wins = sum(trade.pnl > 0 for trade in trades)
    losses = sum(trade.pnl < 0 for trade in trades)
    net_pnl = sum(trade.pnl for trade in trades)
    return BacktestResponse(
        total_trades=len(trades),
        winning_trades=wins,
        losing_trades=losses,
        win_rate_pct=round(wins / len(trades) * 100, 2) if trades else 0.0,
        net_pnl=round(net_pnl, 2),
        ending_capital=round(request.initial_capital + net_pnl, 2),
        max_drawdown_pct=round(max_drawdown, 2),
        trades=trades,
    )
