from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.paper_trading import PaperPosition
from app.schemas.paper_trading import PaperPositionCreate


def calculate_pnl(side: str, quantity: Decimal, entry: Decimal, exit_price: Decimal) -> Decimal:
    difference = exit_price - entry if side == "LONG" else entry - exit_price
    return difference * quantity


async def create_position(session: AsyncSession, payload: PaperPositionCreate) -> PaperPosition:
    position = PaperPosition(
        symbol=payload.symbol, side=payload.side, quantity=payload.quantity,
        entry_price=payload.entry_price, last_price=payload.entry_price,
        stop_loss=payload.stop_loss, take_profit=payload.take_profit,
        notes=payload.notes, status="open", unrealized_pnl=Decimal("0"),
    )
    session.add(position)
    await session.commit()
    await session.refresh(position)
    return position


async def list_positions(session: AsyncSession, status: str | None = None) -> list[PaperPosition]:
    query = select(PaperPosition).order_by(PaperPosition.opened_at.desc())
    if status:
        query = query.where(PaperPosition.status == status)
    result = await session.scalars(query)
    return list(result.all())


async def close_position(
    session: AsyncSession, position_id: UUID, exit_price: Decimal, reason: str = "manual"
) -> PaperPosition | None:
    position = await session.scalar(
        select(PaperPosition).where(PaperPosition.id == position_id).with_for_update()
    )
    if position is None:
        return None
    if position.status != "open":
        raise ValueError("Paper position is already closed")
    position.last_price = exit_price
    position.exit_price = exit_price
    position.realized_pnl = calculate_pnl(position.side, position.quantity, position.entry_price, exit_price)
    position.unrealized_pnl = Decimal("0")
    position.status = "closed"
    position.exit_reason = reason
    position.closed_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(position)
    return position


async def mark_symbol(session: AsyncSession, symbol: str, price: Decimal) -> list[PaperPosition]:
    result = await session.scalars(
        select(PaperPosition).where(
            PaperPosition.symbol == symbol, PaperPosition.status == "open"
        ).with_for_update()
    )
    changed = list(result.all())
    for position in changed:
        position.last_price = price
        if position.side == "LONG":
            stop_hit = position.stop_loss is not None and price <= position.stop_loss
            target_hit = position.take_profit is not None and price >= position.take_profit
        else:
            stop_hit = position.stop_loss is not None and price >= position.stop_loss
            target_hit = position.take_profit is not None and price <= position.take_profit
        if stop_hit or target_hit:
            exit_price = position.stop_loss if stop_hit else position.take_profit
            assert exit_price is not None
            position.exit_price = exit_price
            position.realized_pnl = calculate_pnl(position.side, position.quantity, position.entry_price, exit_price)
            position.unrealized_pnl = Decimal("0")
            position.status = "closed"
            position.exit_reason = "stop_loss" if stop_hit else "take_profit"
            position.closed_at = datetime.now(UTC)
        else:
            position.unrealized_pnl = calculate_pnl(position.side, position.quantity, position.entry_price, price)
    await session.commit()
    for position in changed:
        await session.refresh(position)
    return changed


async def get_summary(session: AsyncSession) -> dict:
    positions = await list_positions(session)
    realized = sum((p.realized_pnl or Decimal("0") for p in positions), Decimal("0"))
    unrealized = sum((p.unrealized_pnl for p in positions if p.status == "open"), Decimal("0"))
    return {
        "total_positions": len(positions),
        "open_positions": sum(p.status == "open" for p in positions),
        "closed_positions": sum(p.status == "closed" for p in positions),
        "realized_pnl": realized,
        "unrealized_pnl": unrealized,
        "net_pnl": realized + unrealized,
    }
