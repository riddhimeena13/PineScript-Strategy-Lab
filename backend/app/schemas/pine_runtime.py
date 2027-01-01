from pydantic import BaseModel, Field, model_validator

from app.schemas.backtest import Candle


class PineBacktestRequest(BaseModel):
    pine_source: str = Field(min_length=1, max_length=200_000)
    candles: list[Candle] = Field(min_length=5, max_length=50_000)
    stop_loss_pct: float = Field(default=1.0, gt=0, le=50)
    take_profit_pct: float = Field(default=2.0, gt=0, le=100)
    quantity: float = Field(default=1.0, gt=0, le=1_000_000)
    initial_capital: float = Field(default=100_000, gt=0)

    @model_validator(mode="after")
    def validate_candles(self):
        if any(self.candles[i].timestamp <= self.candles[i - 1].timestamp
               for i in range(1, len(self.candles))):
            raise ValueError("candles must be ordered by strictly increasing timestamp")
        return self


class PineBacktestTrade(BaseModel):
    side: str
    entry_time: str
    exit_time: str
    entry_price: float
    exit_price: float
    quantity: float
    pnl: float
    exit_reason: str


class PineBacktestResponse(BaseModel):
    runtime: str
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate_pct: float
    net_pnl: float
    ending_capital: float
    max_drawdown_pct: float
    trades: list[PineBacktestTrade]
    signals: list[dict]
    supported_features: list[str]
