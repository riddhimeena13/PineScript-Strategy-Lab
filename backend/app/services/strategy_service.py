import hashlib
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.strategy import Strategy, StrategyVersion
from app.schemas.strategy import StrategyCreate, StrategyMetadataUpdate, StrategyVersionCreate


def source_digest(source: str) -> str:
    return hashlib.sha256(source.encode("utf-8")).hexdigest()


async def list_strategies(session: AsyncSession) -> list[Strategy]:
    result = await session.scalars(
        select(Strategy).where(Strategy.deleted_at.is_(None)).order_by(Strategy.updated_at.desc())
    )
    return list(result.all())


async def get_strategy(session: AsyncSession, strategy_id: UUID) -> Strategy | None:
    result = await session.scalar(
        select(Strategy).where(Strategy.id == strategy_id, Strategy.deleted_at.is_(None))
    )
    return result


async def create_strategy(session: AsyncSession, payload: StrategyCreate) -> Strategy:
    strategy = Strategy(name=payload.name.strip(), description=payload.description, status="draft")
    session.add(strategy)
    await session.flush()

    version = StrategyVersion(
        strategy_id=strategy.id,
        version_number=1,
        pine_source=payload.pine_source,
        source_hash=source_digest(payload.pine_source),
    )
    session.add(version)
    await session.flush()
    strategy.current_version_id = version.id
    await session.commit()
    await session.refresh(strategy)
    return strategy


async def add_strategy_version(
    session: AsyncSession, strategy: Strategy, payload: StrategyVersionCreate
) -> StrategyVersion:
    latest_number = await session.scalar(
        select(func.max(StrategyVersion.version_number)).where(
            StrategyVersion.strategy_id == strategy.id
        )
    )
    version = StrategyVersion(
        strategy_id=strategy.id,
        version_number=(latest_number or 0) + 1,
        pine_source=payload.pine_source,
        source_hash=source_digest(payload.pine_source),
    )
    session.add(version)
    await session.flush()
    strategy.current_version_id = version.id
    strategy.updated_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(version)
    return version


async def update_strategy_metadata(
    session: AsyncSession, strategy: Strategy, payload: StrategyMetadataUpdate
) -> Strategy:
    strategy.name = payload.name.strip()
    strategy.description = payload.description
    await session.commit()
    await session.refresh(strategy)
    return strategy


async def archive_strategy(session: AsyncSession, strategy: Strategy) -> None:
    strategy.deleted_at = datetime.now(UTC)
    strategy.status = "archived"
    await session.commit()
