from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.db.session import get_db
from app.services.zerodha_auth import get_active_access_token
from app.services.zerodha_market_data import (
    ZerodhaNotConfiguredError,
    zerodha_market_data,
)

router = APIRouter(prefix="/market-data", tags=["market-data"])


@router.get("/instruments")
async def search_instruments(
    q: str = Query(min_length=2, max_length=40),
    exchange: str = Query(default="ALL"),
    session: AsyncSession = Depends(get_db),  # noqa: B008
):
    try:
        token = await get_active_access_token(session)
        return await run_in_threadpool(
            zerodha_market_data.search_instruments, q, exchange, token
        )
    except ZerodhaNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Zerodha instrument lookup failed. Check API access and session.",
        ) from exc


@router.get("/quote")
async def get_quote(
    tradingsymbol: str = Query(min_length=1, max_length=30),
    exchange: str = Query(default="NSE"),
    session: AsyncSession = Depends(get_db),  # noqa: B008
):
    try:
        token = await get_active_access_token(session)
        return await run_in_threadpool(
            zerodha_market_data.quote, tradingsymbol, exchange, token
        )
    except ZerodhaNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Zerodha quote request failed. Verify session and market-data entitlement.",
        ) from exc


@router.get("/historical")
async def get_historical_candles(
    instrument_token: int = Query(gt=0),
    from_date: datetime = Query(),  # noqa: B008
    to_date: datetime = Query(),  # noqa: B008
    interval: str = Query(default="5minute"),
    session: AsyncSession = Depends(get_db),  # noqa: B008
):
    if from_date >= to_date:
        raise HTTPException(status_code=422, detail="from_date must be earlier than to_date.")
    if (to_date - from_date).days > 365:
        raise HTTPException(
            status_code=422,
            detail="Request at most 365 days per historical-data query.",
        )
    try:
        token = await get_active_access_token(session)
        candles = await run_in_threadpool(
            zerodha_market_data.historical_candles,
            instrument_token,
            from_date.strftime("%Y-%m-%d %H:%M:%S"),
            to_date.strftime("%Y-%m-%d %H:%M:%S"),
            interval,
            token,
        )
        return {"instrument_token": instrument_token, "interval": interval, "candles": candles}
    except ZerodhaNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Zerodha historical data request failed. Verify session and market-data entitlement.",
        ) from exc
