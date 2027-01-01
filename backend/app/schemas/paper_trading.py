from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator


class PaperPositionCreate(BaseModel):
    symbol: str = Field(min_length=1, max_length=40)
    side: Literal["LONG", "SHORT"] = "LONG"
    quantity: Decimal = Field(gt=0, max_digits=18, decimal_places=6)
    entry_price: Decimal = Field(gt=0, max_digits=18, decimal_places=6)
    stop_loss: Decimal | None = Field(default=None, gt=0, max_digits=18, decimal_places=6)
    take_profit: Decimal | None = Field(default=None, gt=0, max_digits=18, decimal_places=6)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return value.strip().upper()

    @model_validator(mode="after")
    def validate_protection_levels(self):
        if self.side == "LONG":
            if self.stop_loss is not None and self.stop_loss >= self.entry_price:
                raise ValueError("LONG stop_loss must be below entry_price")
            if self.take_profit is not None and self.take_profit <= self.entry_price:
                raise ValueError("LONG take_profit must be above entry_price")
        else:
            if self.stop_loss is not None and self.stop_loss <= self.entry_price:
                raise ValueError("SHORT stop_loss must be above entry_price")
            if self.take_profit is not None and self.take_profit >= self.entry_price:
                raise ValueError("SHORT take_profit must be below entry_price")
        return self


class PaperPositionClose(BaseModel):
    exit_price: Decimal = Field(gt=0, max_digits=18, decimal_places=6)


class PaperMarkPrice(BaseModel):
    symbol: str = Field(min_length=1, max_length=40)
    price: Decimal = Field(gt=0, max_digits=18, decimal_places=6)

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return value.strip().upper()


class PaperPositionRead(BaseModel):
    id: UUID
    symbol: str
    side: str
    quantity: Decimal
    entry_price: Decimal
    last_price: Decimal
    stop_loss: Decimal | None
    take_profit: Decimal | None
    status: str
    exit_price: Decimal | None
    realized_pnl: Decimal | None
    unrealized_pnl: Decimal
    exit_reason: str | None
    notes: str | None
    opened_at: str
    closed_at: str | None

    @classmethod
    def from_position(cls, position):
        return cls(
            id=position.id, symbol=position.symbol, side=position.side,
            quantity=position.quantity, entry_price=position.entry_price,
            last_price=position.last_price, stop_loss=position.stop_loss,
            take_profit=position.take_profit, status=position.status,
            exit_price=position.exit_price, realized_pnl=position.realized_pnl,
            unrealized_pnl=position.unrealized_pnl, exit_reason=position.exit_reason,
            notes=position.notes, opened_at=position.opened_at.isoformat(),
            closed_at=position.closed_at.isoformat() if position.closed_at else None,
        )


class PaperSummary(BaseModel):
    total_positions: int
    open_positions: int
    closed_positions: int
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    net_pnl: Decimal
