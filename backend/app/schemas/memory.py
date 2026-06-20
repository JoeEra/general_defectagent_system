from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from .common import utc_now
from .enums import MemoryType


class MemoryCreate(BaseModel):
    project_id: str
    memory_type: MemoryType = MemoryType.case_memory
    content: str
    defect_type: str | None = None
    source_ref: str | None = None
    expert_verified: bool = False
    tags: list[str] = Field(default_factory=list)


class MemoryItem(MemoryCreate):
    memory_id: str
    embedding_ref: str | None = None
    created_at: datetime = Field(default_factory=utc_now)


class MemorySearchRequest(BaseModel):
    project_id: str
    query_text: str
    defect_type: str | None = None
    top_k: int = 5
    expert_verified_only: bool = False


class MemorySearchHit(BaseModel):
    item: MemoryItem
    relevance_score: float

