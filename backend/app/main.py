from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.backtest import router as backtest_router
from app.api.routes.compiler import router as compiler_router
from app.api.routes.health import router as health_router
from app.api.routes.market_data import router as market_data_router
from app.api.routes.paper_trading import router as paper_trading_router
from app.api.routes.settings import router as settings_router
from app.api.routes.strategies import router as strategies_router
from app.api.routes.zerodha_auth import router as zerodha_auth_router
from app.core.config import get_settings
from app.services.zerodha_paper_monitor import zerodha_paper_monitor

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await zerodha_paper_monitor.start()
    try:
        yield
    finally:
        await zerodha_paper_monitor.stop()


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Pine Script strategy research, backtesting and paper-only market data.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(health_router, prefix="/api")
app.include_router(compiler_router, prefix="/api")
app.include_router(backtest_router, prefix="/api")
app.include_router(market_data_router, prefix="/api")
app.include_router(paper_trading_router, prefix="/api")
app.include_router(settings_router, prefix="/api")
app.include_router(strategies_router, prefix="/api")
app.include_router(zerodha_auth_router, prefix="/api")


@app.get("/", tags=["system"])
async def root() -> dict[str, str]:
    return {"name": settings.app_name, "status": "foundation", "mode": "paper-only"}
