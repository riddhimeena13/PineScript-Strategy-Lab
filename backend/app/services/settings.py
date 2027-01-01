from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.settings import SystemSetting
from app.schemas.settings import GlobalSettings

SETTING_KEY = "global_trading_settings"
SETTING_DESCRIPTION = "Global trading and risk management settings"


async def get_global_settings(session: AsyncSession) -> GlobalSettings:
    defaults = GlobalSettings()

    statement = (
        pg_insert(SystemSetting)
        .values(
            key=SETTING_KEY,
            value=defaults.model_dump(mode="json"),
            description=SETTING_DESCRIPTION,
        )
        .on_conflict_do_nothing(index_elements=[SystemSetting.key])
    )
    await session.execute(statement)

    row = await session.scalar(
        select(SystemSetting).where(SystemSetting.key == SETTING_KEY)
    )
    if row is None:
        await session.rollback()
        raise RuntimeError("Unable to initialize global trading settings.")

    settings = GlobalSettings.model_validate(row.value)
    await session.commit()
    return settings


async def update_global_settings(
    session: AsyncSession,
    settings: GlobalSettings,
) -> GlobalSettings:
    statement = pg_insert(SystemSetting).values(
        key=SETTING_KEY,
        value=settings.model_dump(mode="json"),
        description=SETTING_DESCRIPTION,
    )
    statement = statement.on_conflict_do_update(
        index_elements=[SystemSetting.key],
        set_={
            "value": statement.excluded.value,
            "description": statement.excluded.description,
            "updated_at": func.now(),
        },
    )
    await session.execute(statement)
    await session.commit()
    return settings
