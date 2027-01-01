from pydantic import BaseModel, Field

from app.schemas.backtest import Candle


class PineBacktestRequest(BaseModel):
    pine_source: str = Field(min_length=1, max_length=200_000)
    candles: list[Candle] = Field(min_length=5, max_length=50_000)


class PineBacktestResponse(BaseModel):
    runtime: str
    signals: list[dict]
    supported_features: list[str]
