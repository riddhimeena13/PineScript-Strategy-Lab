from pydantic import BaseModel, Field, model_validator


class Candle(BaseModel):
    timestamp: str = Field(min_length=1, max_length=64)
    open: float = Field(gt=0)
    high: float = Field(gt=0)
    low: float = Field(gt=0)
    close: float = Field(gt=0)
    volume: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_ohlc(self):
        if self.high < max(self.open, self.close, self.low):
            raise ValueError("high must be the greatest OHLC value")
        if self.low > min(self.open, self.close, self.high):
            raise ValueError("low must be the smallest OHLC value")
        return self


class BacktestRequest(BaseModel):
    candles: list[Candle] = Field(min_length=3, max_length=50_000)
    fast_ema: int = Field(default=9, ge=2, le=500)
    slow_ema: int = Field(default=21, ge=3, le=1_000)
    rsi_length: int = Field(default=14, ge=2, le=500)
    rsi_filter: bool = False
    stop_loss_pct: float = Field(default=1.0, gt=0, le=50)
    take_profit_pct: float = Field(default=2.0, gt=0, le=100)
    quantity: float = Field(default=1, gt=0, le=1_000_000)
    initial_capital: float = Field(default=100_000, gt=0)

    @model_validator(mode="after")
    def validate_periods(self):
        if self.fast_ema >= self.slow_ema:
            raise ValueError("fast_ema must be smaller than slow_ema")
        if any(self.candles[i].timestamp <= self.candles[i - 1].timestamp for i in range(1, len(self.candles))):
            raise ValueError("candles must be ordered by strictly increasing timestamp")
        return self


class BacktestTrade(BaseModel):
    side: str
    entry_time: str
    exit_time: str
    entry_price: float
    exit_price: float
    quantity: float
    pnl: float
    exit_reason: str


class BacktestResponse(BaseModel):
    engine: str = "ema-crossover-v1"
    mode: str = "backtest-only"
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate_pct: float
    net_pnl: float
    ending_capital: float
    max_drawdown_pct: float
    trades: list[BacktestTrade]
