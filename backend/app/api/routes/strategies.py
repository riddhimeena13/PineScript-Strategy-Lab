from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.strategy import StrategyVersion
from app.schemas.strategy import (
    StrategyCreate,
    StrategyDetail,
    StrategyMetadataUpdate,
    StrategyRead,
    StrategyVersionCreate,
    StrategyVersionRead,
)
from app.services.strategy_service import (
    add_strategy_version,
    archive_strategy,
    create_strategy,
    get_strategy,
    list_strategies,
    update_strategy_metadata,
)

router = APIRouter(prefix="/strategies", tags=["strategies"])


@router.get("", response_model=list[StrategyRead])
async def get_strategies(session: AsyncSession = Depends(get_db)) -> list[StrategyRead]:  # noqa: B008
    return await list_strategies(session)


@router.post("", response_model=StrategyDetail, status_code=status.HTTP_201_CREATED)
async def post_strategy(
    payload: StrategyCreate, session: AsyncSession = Depends(get_db)  # noqa: B008
) -> dict:
    strategy = await create_strategy(session, payload)
    latest = await session.scalar(
        select(StrategyVersion).where(StrategyVersion.id == strategy.current_version_id)
    )
    return {**strategy.__dict__, "latest_version": latest}


@router.get("/{strategy_id}", response_model=StrategyDetail)
async def get_strategy_detail(
    strategy_id: UUID, session: AsyncSession = Depends(get_db)  # noqa: B008
) -> dict:
    strategy = await get_strategy(session, strategy_id)
    if strategy is None:
        raise HTTPException(status_code=404, detail="Strategy not found")
    latest = await session.scalar(
        select(StrategyVersion).where(StrategyVersion.id == strategy.current_version_id)
    )
    return {**strategy.__dict__, "latest_version": latest}


@router.get("/{strategy_id}/versions", response_model=list[StrategyVersionRead])
async def get_strategy_versions(
    strategy_id: UUID, session: AsyncSession = Depends(get_db)  # noqa: B008
) -> list[StrategyVersion]:
    strategy = await get_strategy(session, strategy_id)
    if strategy is None:
        raise HTTPException(status_code=404, detail="Strategy not found")
    result = await session.scalars(
        select(StrategyVersion)
        .where(StrategyVersion.strategy_id == strategy_id)
        .order_by(StrategyVersion.version_number.desc())
    )
    return list(result.all())


@router.post("/{strategy_id}/versions", response_model=StrategyVersionRead, status_code=201)
async def post_strategy_version(
    strategy_id: UUID,
    payload: StrategyVersionCreate,
    session: AsyncSession = Depends(get_db)  # noqa: B008,
) -> StrategyVersion:
    strategy = await get_strategy(session, strategy_id)
    if strategy is None:
        raise HTTPException(status_code=404, detail="Strategy not found")
    return await add_strategy_version(session, strategy, payload)


@router.put("/{strategy_id}", response_model=StrategyRead)
async def put_strategy_metadata(
    strategy_id: UUID,
    payload: StrategyMetadataUpdate,
    session: AsyncSession = Depends(get_db)  # noqa: B008,
) -> StrategyRead:
    strategy = await get_strategy(session, strategy_id)
    if strategy is None:
        raise HTTPException(status_code=404, detail="Strategy not found")
    return await update_strategy_metadata(session, strategy, payload)


@router.delete("/{strategy_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_strategy(
    strategy_id: UUID, session: AsyncSession = Depends(get_db)  # noqa: B008
) -> None:
    strategy = await get_strategy(session, strategy_id)
    if strategy is None:
        raise HTTPException(status_code=404, detail="Strategy not found")
    await archive_strategy(session, strategy)
