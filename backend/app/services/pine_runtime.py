"""Deterministic evaluator for the GOLD WAVE PRO v3.0 Pine indicator and legacy EMA subset.

This is deliberately a small, audited Pine subset, not an arbitrary Pine interpreter.
"""
import math
import re

from app.schemas.pine_runtime import PineBacktestRequest, PineBacktestResponse, PineBacktestTrade


class PineSubsetError(ValueError):
    pass


def _ema(values: list[float], length: int) -> list[float]:
    alpha = 2.0 / (length + 1)
    out, current = [], values[0]
    for value in values:
        current = alpha * value + (1 - alpha) * current
        out.append(current)
    return out


def _rma(values: list[float], length: int) -> list[float]:
    out = [math.nan] * len(values)
    if len(values) <= length:
        return out
    current = sum(values[1:length + 1]) / length
    out[length] = current
    for i in range(length + 1, len(values)):
        current = (current * (length - 1) + values[i]) / length
        out[i] = current
    return out


def _rsi(closes: list[float], length: int) -> list[float]:
    changes = [0.0] + [closes[i] - closes[i - 1] for i in range(1, len(closes))]
    gains = [max(x, 0.0) for x in changes]
    losses = [max(-x, 0.0) for x in changes]
    avg_g, avg_l = _rma(gains, length), _rma(losses, length)
    return [50.0 if math.isnan(g) or math.isnan(l) else
            (100.0 if l == 0 else 100 - 100 / (1 + g / l))
            for g, l in zip(avg_g, avg_l)]


def _atr(high: list[float], low: list[float], close: list[float], length: int) -> list[float]:
    tr = [high[0] - low[0]]
    for i in range(1, len(close)):
        tr.append(max(high[i] - low[i], abs(high[i] - close[i - 1]), abs(low[i] - close[i - 1])))
    return _rma(tr, length)


def _dmi(high: list[float], low: list[float], close: list[float],
         length: int, smooth: int) -> tuple[list[float], list[float], list[float]]:
    plus, minus, tr = [0.0], [0.0], [high[0] - low[0]]
    for i in range(1, len(close)):
        up, down = high[i] - high[i - 1], low[i - 1] - low[i]
        plus.append(up if up > down and up > 0 else 0.0)
        minus.append(down if down > up and down > 0 else 0.0)
        tr.append(max(high[i] - low[i], abs(high[i] - close[i - 1]), abs(low[i] - close[i - 1])))
    atr, p, m = _rma(tr, length), _rma(plus, length), _rma(minus, length)
    pdi, mdi = [], []
    for a, pv, mv in zip(atr, p, m):
        pdi.append(0.0 if math.isnan(a) or a == 0 or math.isnan(pv) else 100 * pv / a)
        mdi.append(0.0 if math.isnan(a) or a == 0 or math.isnan(mv) else 100 * mv / a)
    dx = [0.0 if x + y == 0 else 100 * abs(x - y) / (x + y) for x, y in zip(pdi, mdi)]
    return pdi, mdi, _rma(dx, smooth)


def _param(source: str, label: str, default: float, cast):
    match = re.search(r'\b(\w+)\s*=\s*input\.(?:int|float)\(\s*' +
                      re.escape(str(int(default) if cast is int else default)) +
                      r'\s*,\s*"' + re.escape(label) + r'"', source)
    if not match:
        # Match by the input label; the first argument is the Pine default.
        match = re.search(r'\b(\w+)\s*=\s*input\.(?:int|float)\(\s*([-\d.]+)\s*,\s*"' +
                          re.escape(label) + r'"', source)
        if match:
            return cast(float(match.group(2)))
        return cast(default)
    return cast(default)


def _input_value(source: str, label: str, default, cast):
    m = re.search(r'\b\w+\s*=\s*input\.(?:int|float|bool)\(\s*([^,]+)\s*,\s*"' +
                  re.escape(label) + r'"', source)
    return cast(m.group(1).strip()) if m else cast(default)


def _is_gold_wave(source: str) -> bool:
    required = ['"GOLD WAVE PRO v3.0', 'ta.dmi(', 'ta.vwap(hlc3)', 'barstate.isconfirmed',
                'Target 2 RR', 'SL ATR Multiplier']
    return all(token in source for token in required)


def _legacy(payload: PineBacktestRequest) -> PineBacktestResponse:
    source = payload.pine_source
    cleaned = "\n".join(line.split("//", 1)[0] for line in source.splitlines())
    ema = re.findall(r"^(\w+)\s*=\s*ta\.ema\(close,\s*(\d+)\)\s*$", cleaned, re.MULTILINE)
    cross = re.findall(r"^(\w+)\s*=\s*ta\.(crossover|crossunder)\((\w+),\s*(\w+)\)\s*$", cleaned, re.MULTILINE)
    if not re.search(r"^\s*//@version=6\s*$", source, re.MULTILINE):
        raise PineSubsetError("Only Pine Script v6 source is supported.")
    if not re.search(r"\bstrategy\s*\(", cleaned) or len(ema) != 2 or len(cross) != 2:
        raise PineSubsetError("Unsupported Pine source. Use GOLD WAVE PRO v3.0 or the supported two-EMA strategy subset.")
    if "plot(" in cleaned or "plot (" in cleaned:
        raise PineSubsetError("Unsupported Pine statement: plot()")
    if cleaned.count("strategy.entry(") != 1 or cleaned.count("strategy.close(") != 1:
        raise PineSubsetError("Supported subset requires one conditional long entry and one conditional close.")
    names = {n: int(v) for n, v in ema}
    if len(names) != 2 or any(a not in names or b not in names for _, _, a, b in cross):
        raise PineSubsetError("Legacy EMA cross signals must reference two declared EMA variables.")
    return _run_legacy_ema(payload, names, cross)


def _run_legacy_ema(payload, names, crosses):
    candles = payload.candles
    if len(candles) < max(names.values()) + 2:
        raise PineSubsetError("Not enough candles for the requested EMA lengths.")
    closes = [c.close for c in candles]
    lines = {n: _ema(closes, l) for n, l in names.items()}
    sig = {}
    for name, kind, left, right in crosses:
        a, b = lines[left], lines[right]
        for i in range(1, len(candles)):
            hit = a[i-1] <= b[i-1] and a[i] > b[i] if kind == "crossover" else a[i-1] >= b[i-1] and a[i] < b[i]
            if hit:
                sig[i] = "entry_long" if kind == "crossover" else "close_long"
    return _simulate(payload, sig, {}, {}, {}, "pine-v6-ema-cross-subset-v2",
                     ["strategy()", "ta.ema(close, length)", "ta.crossover()", "ta.crossunder()",
                      "legacy long entry/close", "simulator percentage stop loss/take profit"])


def _simulate(payload, signal_map, stop_map, t1_map, t2_map, runtime, features):
    candles = payload.candles
    trades, signals, position = [], [], None
    equity = peak = payload.initial_capital
    max_dd = 0.0
    for i, typ in sorted(signal_map.items()):
        signals.append({"type": typ, "signal_time": candles[i].timestamp,
                        "fill_time": candles[i + 1].timestamp if i + 1 < len(candles) else None,
                        "signal_close": candles[i].close})
    for i, candle in enumerate(candles):
        if position:
            side, entry = position["side"], position["entry"]
            stop, t1, t2 = position["sl"], position["t1"], position["t2"]
            sl_hit = candle.low <= stop if side == "long" else candle.high >= stop
            t2_hit = candle.high >= t2 if side == "long" else candle.low <= t2
            t1_hit = candle.high >= t1 if side == "long" else candle.low <= t1
            exit_price, reason = None, ""
            if sl_hit:
                exit_price, reason = stop, "stop_loss"
            elif t2_hit:
                exit_price, reason = t2, "target_2"
            elif t1_hit:
                exit_price, reason = t1, "target_1"
            if exit_price is not None:
                pnl = (exit_price - entry) * payload.quantity * (1 if side == "long" else -1)
                equity += pnl
                trades.append(PineBacktestTrade(side=side, entry_time=position["time"], exit_time=candle.timestamp,
                    entry_price=round(entry, 4), exit_price=round(exit_price, 4), quantity=payload.quantity,
                    pnl=round(pnl, 2), exit_reason=reason))
                position = None
        if position is None and i in stop_map:
            side, entry, sl, t1, t2 = stop_map[i]
            position = {"side": side, "entry": entry, "sl": sl, "t1": t1, "t2": t2,
                        "time": candle.timestamp}
        elif position is None and signal_map.get(i) in ("entry_long", "entry_short") and i + 1 < len(candles):
            side = "long" if signal_map[i] == "entry_long" else "short"
            entry = candles[i + 1].open
            sf, tf = payload.stop_loss_pct / 100, payload.take_profit_pct / 100
            position = {"side": side, "entry": entry,
                "sl": entry * (1 - sf if side == "long" else 1 + sf),
                "t1": entry * (1 + tf if side == "long" else 1 - tf),
                "t2": entry * (1 + tf if side == "long" else 1 - tf),
                "time": candles[i + 1].timestamp}
        peak = max(peak, equity)
        if peak:
            max_dd = max(max_dd, (peak - equity) / peak * 100)
    if position:
        last = candles[-1]
        side, entry = position["side"], position["entry"]
        pnl = (last.close - entry) * payload.quantity * (1 if side == "long" else -1)
        equity += pnl
        trades.append(PineBacktestTrade(side=side, entry_time=position["time"], exit_time=last.timestamp,
            entry_price=round(entry, 4), exit_price=last.close, quantity=payload.quantity,
            pnl=round(pnl, 2), exit_reason="end_of_data"))
    wins, losses = sum(t.pnl > 0 for t in trades), sum(t.pnl < 0 for t in trades)
    net = round(sum(t.pnl for t in trades), 2)
    return PineBacktestResponse(runtime=runtime, total_trades=len(trades), winning_trades=wins,
        losing_trades=losses, win_rate_pct=round(wins / len(trades) * 100, 2) if trades else 0,
        net_pnl=net, ending_capital=round(payload.initial_capital + net, 2),
        max_drawdown_pct=round(max_dd, 2), trades=trades, signals=signals, supported_features=features)


def _gold_wave(payload: PineBacktestRequest) -> PineBacktestResponse:
    src, candles = payload.pine_source, payload.candles
    if not re.search(r"^\s*//@version=6\s*$", src, re.MULTILINE) or not re.search(r"\bindicator\s*\(", src):
        raise PineSubsetError("GOLD WAVE requires its Pine Script v6 indicator declaration.")
    # Read only the named input defaults from the supplied GOLD WAVE source.
    fast_len = _input_value(src, "EMA Fast", 9, int)
    slow_len = _input_value(src, "EMA Slow", 21, int)
    trend_len = _input_value(src, "EMA Trend", 50, int)
    rsi_len = _input_value(src, "RSI Length", 14, int)
    buy_rsi = _input_value(src, "Buy RSI", 55, float)
    sell_rsi = _input_value(src, "Sell RSI", 45, float)
    adx_len = _input_value(src, "ADX Length", 14, int)
    adx_smooth = _input_value(src, "ADX Smoothing", 14, int)
    min_adx = _input_value(src, "Minimum ADX", 18, float)
    use_vwap = _input_value(src, "VWAP Filter", True, lambda x: x.lower() == "true")
    atr_len = _input_value(src, "ATR Length", 14, int)
    sl_mult = _input_value(src, "SL ATR Multiplier", 1.5, float)
    rr1 = _input_value(src, "Target 1 RR", 1.0, float)
    rr2 = _input_value(src, "Target 2 RR", 2.0, float)
    periods = [fast_len, slow_len, trend_len, rsi_len, adx_len, adx_smooth, atr_len]
    if any(x < 2 or x > 500 for x in periods) or sl_mult <= 0 or rr1 <= 0 or rr2 <= rr1:
        raise PineSubsetError("GOLD WAVE input lengths must be 2–500; risk multipliers must be positive and T2 RR greater than T1 RR.")
    if len(candles) < max(periods) * 3:
        raise PineSubsetError(f"Not enough candles. GOLD WAVE needs at least {max(periods) * 3} candles for indicator warm-up.")
    if use_vwap and any(c.volume is None for c in candles):
        raise PineSubsetError("VWAP filter is enabled, but candle volume is missing. Fetch Zerodha historical candles with volume.")
    if use_vwap and not any((c.volume or 0) > 0 for c in candles):
        raise PineSubsetError("VWAP filter is enabled, but Zerodha returned zero volume for every candle. Select the actual MCX GOLD futures contract and fetch its historical data.")
    h, l, c = ([getattr(x, field) for x in candles] for field in ("high", "low", "close"))
    ef, es, et = _ema(c, fast_len), _ema(c, slow_len), _ema(c, trend_len)
    rsi, atr = _rsi(c, rsi_len), _atr(h, l, c, atr_len)
    _pdi, _mdi, adx = _dmi(h, l, c, adx_len, adx_smooth)
    vwaps, pv_sum, vol_sum, session_day = [], 0.0, 0.0, None
    for candle in candles:
        # Pine ta.vwap(hlc3) resets at each trading session/date.
        day = candle.timestamp[:10]
        if day != session_day:
            pv_sum, vol_sum, session_day = 0.0, 0.0, day
        vol = float(candle.volume or 0)
        pv_sum += ((candle.high + candle.low + candle.close) / 3) * vol
        vol_sum += vol
        vwaps.append(pv_sum / vol_sum if vol_sum else math.nan)
    signals, stops = {}, {}
    for i in range(1, len(candles)):
        bull = c[i] > et[i] and ef[i] > es[i]
        bear = c[i] < et[i] and ef[i] < es[i]
        vwap_bull = not use_vwap or (not math.isnan(vwaps[i]) and c[i] > vwaps[i])
        vwap_bear = not use_vwap or (not math.isnan(vwaps[i]) and c[i] < vwaps[i])
        buy = ef[i-1] <= es[i-1] and ef[i] > es[i] and bull and rsi[i] >= buy_rsi and adx[i] >= min_adx and vwap_bull
        sell = ef[i-1] >= es[i-1] and ef[i] < es[i] and bear and rsi[i] <= sell_rsi and adx[i] >= min_adx and vwap_bear
        if buy or sell:
            side = "long" if buy else "short"
            entry = c[i]
            risk = atr[i] * sl_mult
            if math.isnan(risk) or risk <= 0:
                continue
            sl = entry - risk if buy else entry + risk
            t1 = entry + risk * rr1 if buy else entry - risk * rr1
            t2 = entry + risk * rr2 if buy else entry - risk * rr2
            signals[i] = "entry_long" if buy else "entry_short"
            stops[i] = (side, entry, sl, t1, t2)
    return _simulate(payload, signals, stops, {}, {}, "gold-wave-pro-v3-subset-v1",
        ["GOLD WAVE PRO v3.0 signal conditions", "EMA fast/slow/trend", "Wilder RSI", "Wilder ATR",
         "DMI/ADX (Wilder smoothing)", "session-cumulative volume-weighted VWAP", "long and short",
         "ATR stop loss", "T1/T2 risk-reward exits; stop loss has same-bar priority",
         "visual plots, dashboard and alerts are ignored by backtest"])


def execute_pine_subset(payload: PineBacktestRequest) -> PineBacktestResponse:
    """Run the recognized GOLD WAVE source or the backwards-compatible EMA subset."""
    if _is_gold_wave(payload.pine_source):
        if not re.search(r"\\bindicator\\s*\\(", payload.pine_source):
            raise PineSubsetError("GOLD WAVE source must use indicator(...), not strategy(...). Replace the saved draft with the original GOLD WAVE PRO v3.0 indicator source.")
        return _gold_wave(payload)
    return _legacy(payload)
