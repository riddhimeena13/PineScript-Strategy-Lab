import hmac

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.db.session import get_db
from app.services.zerodha_auth import (
    clear_session,
    create_login_url,
    get_active_access_token,
    load_session,
    save_session,
    verify_oauth_state,
)

router = APIRouter(prefix="/zerodha", tags=["zerodha-auth"])


async def require_dashboard_token(
    authorization: str | None = Header(default=None),
) -> None:
    expected = get_settings().zerodha_dashboard_token
    if not expected:
        raise HTTPException(
            status_code=503,
            detail="ZERODHA_DASHBOARD_TOKEN is not configured.",
        )
    if not authorization or not hmac.compare_digest(authorization, f"Bearer {expected}"):
        raise HTTPException(status_code=401, detail="Dashboard access token is missing or invalid.")


@router.post("/login", dependencies=[Depends(require_dashboard_token)])
async def login():
    return {"login_url": create_login_url()}


@router.get("/callback")
async def callback(
    request_token: str = Query(min_length=1),
    state: str = Query(min_length=1),
    status: str = Query(default="success"),
    session: AsyncSession = Depends(get_db),  # noqa: B008
):
    verify_oauth_state(state)
    if status.lower() != "success":
        raise HTTPException(status_code=400, detail="Zerodha login was not completed.")
    settings = get_settings()
    if not settings.zerodha_api_key or not settings.zerodha_api_secret:
        raise HTTPException(status_code=503, detail="Zerodha API credentials are not configured.")
    from kiteconnect import KiteConnect

    def exchange_token():
        kite = KiteConnect(api_key=settings.zerodha_api_key)
        return kite.generate_session(request_token, api_secret=settings.zerodha_api_secret)

    token_data = await run_in_threadpool(exchange_token)
    await save_session(session, token_data)
    frontend = settings.frontend_url.rstrip("/")
    return RedirectResponse(f"{frontend}/settings/zerodha?connected=1", status_code=303)


@router.get("/status")
async def connection_status(
    session: AsyncSession = Depends(get_db),  # noqa: B008
    _: None = Depends(require_dashboard_token),
):
    settings = get_settings()
    configured = bool(
        settings.zerodha_api_key
        and settings.zerodha_api_secret
        and settings.zerodha_redirect_url
        and settings.zerodha_token_encryption_key
        and settings.zerodha_oauth_state_secret
        and settings.zerodha_dashboard_token
    )
    if not configured:
        return {
            "configured": False,
            "connected": False,
            "refresh_supported": False,
            "message": "Complete backend Zerodha configuration first.",
        }
    token_data = await load_session(session)
    if not token_data:
        return {
            "configured": True,
            "connected": False,
            "refresh_supported": False,
            "message": "Connect your Zerodha account to continue.",
        }
    from kiteconnect import KiteConnect
    from kiteconnect.exceptions import KiteException

    try:
        access_token = await get_active_access_token(session)

        def check_profile():
            kite = KiteConnect(api_key=settings.zerodha_api_key)
            kite.set_access_token(access_token)
            return kite.profile()

        profile = await run_in_threadpool(check_profile)
        current_session = await load_session(session) or token_data
        return {
            "configured": True,
            "connected": True,
            "refresh_supported": bool(current_session.get("refresh_token")),
            "user_id": profile.get("user_id"),
            "login_time": current_session.get("login_time"),
            "message": "Zerodha session is active.",
        }
    except KiteException:
        return {
            "configured": True,
            "connected": False,
            "refresh_supported": bool(token_data.get("refresh_token")),
            "message": "Zerodha session expired or unavailable. Login again.",
        }


@router.post("/refresh")
async def refresh_session(
    session: AsyncSession = Depends(get_db),  # noqa: B008
    _: None = Depends(require_dashboard_token),
):
    settings = get_settings()
    token_data = await load_session(session)
    if not token_data:
        raise HTTPException(status_code=409, detail="No saved Zerodha session. Login first.")
    refresh_token = token_data.get("refresh_token")
    if not refresh_token:
        raise HTTPException(
            status_code=409,
            detail="This Zerodha app did not receive a refresh token. Daily Kite login is required.",
        )
    from kiteconnect import KiteConnect

    def renew():
        kite = KiteConnect(api_key=settings.zerodha_api_key)
        return kite.renew_access_token(refresh_token, settings.zerodha_api_secret)

    renewed = await run_in_threadpool(renew)
    renewed.setdefault("refresh_token", refresh_token)
    await save_session(session, renewed)
    return {"connected": True, "message": "Zerodha session refreshed."}


@router.delete("/session")
async def disconnect(
    session: AsyncSession = Depends(get_db),  # noqa: B008
    _: None = Depends(require_dashboard_token),
):
    await clear_session(session)
    return {"connected": False, "message": "Saved Zerodha session removed."}
