from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.paper_trading import (
    PaperMarkPrice,
    PaperPositionClose,
    PaperPositionCreate,
    PaperPositionRead,
    PaperSummary,
)
from app.services.paper_trading import (
    close_position,
    create_position,
    get_summary,
    list_positions,
    mark_symbol,
)
from app.services.zerodha_paper_monitor import zerodha_paper_monitor

router = APIRouter(prefix="/paper-trading", tags=["paper-trading"])


@router.get("/summary", response_model=PaperSummary)
async def summary(session: AsyncSession = Depends(get_db)) -> dict:  # noqa: B008
    return await get_summary(session)


@router.get("/stream/status")
async def stream_status() -> dict:
    return zerodha_paper_monitor.status()


@router.get("/positions", response_model=list[PaperPositionRead])
async def positions(
    status_filter: str | None = Query(default=None, alias="status", pattern="^(open|closed)$"),
    session: AsyncSession = Depends(get_db),  # noqa: B008
) -> list[PaperPositionRead]:
    rows = await list_positions(session, status_filter)
    return [PaperPositionRead.from_position(row) for row in rows]


@router.post("/positions", response_model=PaperPositionRead, status_code=status.HTTP_201_CREATED)
async def open_position(
    payload: PaperPositionCreate, session: AsyncSession = Depends(get_db)  # noqa: B008
) -> PaperPositionRead:
    row = await create_position(session, payload)
    return PaperPositionRead.from_position(row)


@router.post("/mark", response_model=list[PaperPositionRead])
async def mark_price(
    payload: PaperMarkPrice, session: AsyncSession = Depends(get_db)  # noqa: B008
) -> list[PaperPositionRead]:
    rows = await mark_symbol(session, payload.symbol, payload.price)
    return [PaperPositionRead.from_position(row) for row in rows]


@router.post("/positions/{position_id}/close", response_model=PaperPositionRead)
async def close(
    position_id: UUID, payload: PaperPositionClose,
    session: AsyncSession = Depends(get_db),  # noqa: B008
) -> PaperPositionRead:
    try:
        row = await close_position(session, position_id, payload.exit_price)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if row is None:
        raise HTTPException(status_code=404, detail="Paper position not found")
    return PaperPositionRead.from_position(row)
