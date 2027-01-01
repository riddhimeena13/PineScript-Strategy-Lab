from fastapi import APIRouter

from app.schemas.backtest import BacktestRequest, BacktestResponse
from app.services.backtest_engine import run_backtest

router = APIRouter(prefix="/backtest", tags=["backtesting"])


@router.post("/run", response_model=BacktestResponse)
async def run_candle_backtest(payload: BacktestRequest) -> BacktestResponse:
    """Run a deterministic EMA crossover simulation; no broker or order APIs are called."""
    return run_backtest(payload)
