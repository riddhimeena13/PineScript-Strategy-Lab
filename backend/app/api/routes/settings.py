from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.zerodha_auth import require_dashboard_token
from app.db.session import get_db
from app.schemas.settings import GlobalSettings
from app.services.settings import get_global_settings, update_global_settings

router = APIRouter(
    prefix="/settings",
    tags=["global-settings"],
    dependencies=[Depends(require_dashboard_token)],
)


@router.get("", response_model=GlobalSettings)
async def read_settings(
    session: AsyncSession = Depends(get_db),  # noqa: B008
) -> GlobalSettings:
    return await get_global_settings(session)


@router.put("", response_model=GlobalSettings)
async def save_settings(
    payload: GlobalSettings,
    session: AsyncSession = Depends(get_db),  # noqa: B008
) -> GlobalSettings:
    return await update_global_settings(session, payload)
