from fastapi import APIRouter, HTTPException

from app.schemas.backtest import BacktestRequest, BacktestResponse
from app.schemas.pine_runtime import PineBacktestRequest, PineBacktestResponse
from app.services.backtest_engine import run_backtest
from app.services.pine_runtime import PineSubsetError, execute_pine_subset

router = APIRouter(prefix="/backtest", tags=["backtesting"])


@router.post("/run", response_model=BacktestResponse)
async def run_candle_backtest(payload: BacktestRequest) -> BacktestResponse:
    """Run a deterministic EMA crossover simulation; no broker or order APIs are called."""
    return run_backtest(payload)


@router.post("/run-pine", response_model=PineBacktestResponse)
async def run_pine_subset_backtest(payload: PineBacktestRequest) -> PineBacktestResponse:
    """Run the explicitly supported Pine v6 subset; this never contacts a broker."""
    try:
        return execute_pine_subset(payload)
    except PineSubsetError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
