from datetime import time
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class GlobalSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trading_mode: Literal["PAPER"] = "PAPER"
    trading_enabled: bool = True
    live_trading_enabled: Literal[False] = False

    default_quantity: Decimal = Field(default=Decimal(1), gt=0, max_digits=12, decimal_places=2)
    default_stop_loss_pct: Decimal = Field(default=Decimal(1), gt=0, le=50)
    default_take_profit_pct: Decimal = Field(default=Decimal(2), gt=0, le=100)

    account_capital: Decimal = Field(default=Decimal(100000), gt=0, max_digits=14, decimal_places=2)
    max_open_positions: int = Field(default=3, ge=1, le=100)
    max_daily_trades: int = Field(default=10, ge=1, le=500)
    max_daily_loss: Decimal = Field(default=Decimal(5000), gt=0, max_digits=14, decimal_places=2)
    daily_profit_target: Decimal = Field(default=Decimal(10000), gt=0, max_digits=14, decimal_places=2)
    risk_per_trade_pct: Decimal = Field(default=Decimal(1), gt=0, le=10)
    max_capital_allocation: Decimal = Field(default=Decimal(100000), gt=0, max_digits=14, decimal_places=2)

    market_hours_only: bool = True
    market_open: time = time(9, 15)
    market_close: time = time(15, 30)
    timezone: Literal["Asia/Kolkata"] = "Asia/Kolkata"

    @model_validator(mode="after")
    def validate_market_hours(self):
        if self.market_open >= self.market_close:
            raise ValueError("market_open must be earlier than market_close")
        return self
