from fastapi import APIRouter

from app.schemas.compiler import CompileRequest, CompileResponse
from app.services.pine_validator import validate_pine_source

router = APIRouter(prefix="/compiler", tags=["compiler"])


@router.post("/validate", response_model=CompileResponse)
async def validate_source(payload: CompileRequest) -> CompileResponse:
    """Run static source checks; this endpoint does not execute Pine code."""
    return validate_pine_source(payload.pine_source)
