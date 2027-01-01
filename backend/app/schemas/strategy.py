from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class StrategyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)
    pine_source: str = Field(min_length=1, max_length=200_000)


class StrategyMetadataUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)


class StrategyVersionCreate(BaseModel):
    pine_source: str = Field(min_length=1, max_length=200_000)


class StrategyVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    version_number: int
    pine_source: str
    source_hash: str
    compiler_version: str
    compile_status: str
    created_at: datetime


class StrategyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    status: str
    current_version_id: UUID | None
    created_at: datetime
    updated_at: datetime


class StrategyDetail(StrategyRead):
    latest_version: StrategyVersionRead | None = None
