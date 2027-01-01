from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.paper_trading import PaperPositionCreate
from app.services.paper_trading import calculate_pnl


def test_long_and_short_pnl_are_calculated_correctly():
    assert calculate_pnl("LONG", Decimal("2"), Decimal("100"), Decimal("110")) == Decimal("20")
    assert calculate_pnl("SHORT", Decimal("2"), Decimal("100"), Decimal("90")) == Decimal("20")
    assert calculate_pnl("LONG", Decimal("1"), Decimal("100"), Decimal("95")) == Decimal("-5")


def test_long_position_requires_protective_levels_on_correct_sides():
    position = PaperPositionCreate(
        symbol="reliance", side="LONG", quantity=1, entry_price=100,
        stop_loss=95, take_profit=110,
    )
    assert position.symbol == "RELIANCE"
    with pytest.raises(ValidationError, match="stop_loss"):
        PaperPositionCreate(symbol="RELIANCE", side="LONG", quantity=1, entry_price=100, stop_loss=101)


def test_short_position_requires_protective_levels_on_correct_sides():
    position = PaperPositionCreate(
        symbol="NIFTY", side="SHORT", quantity=1, entry_price=100,
        stop_loss=105, take_profit=90,
    )
    assert position.side == "SHORT"
    with pytest.raises(ValidationError, match="take_profit"):
        PaperPositionCreate(symbol="NIFTY", side="SHORT", quantity=1, entry_price=100, take_profit=101)
