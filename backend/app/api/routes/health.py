from datetime import UTC, datetime

from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "api",
        "timestamp": datetime.now(UTC).isoformat(),
        "trading_mode": "paper-only",
        "trading_engine": "not-started",
    }
