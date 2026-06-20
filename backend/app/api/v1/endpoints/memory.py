from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.repositories import MemoryRepository
from app.db.session import get_db
from app.schemas.memory import MemoryCreate, MemoryItem, MemorySearchHit, MemorySearchRequest

router = APIRouter()


@router.get("", response_model=list[MemoryItem])
def list_memory(project_id: str | None = None, db: Session = Depends(get_db)) -> list[MemoryItem]:
    return MemoryRepository(db).list(project_id)


@router.post("", response_model=MemoryItem)
def create_memory(request: MemoryCreate, db: Session = Depends(get_db)) -> MemoryItem:
    return MemoryRepository(db).create(request)


@router.post("/search", response_model=list[MemorySearchHit])
def search_memory(request: MemorySearchRequest, db: Session = Depends(get_db)) -> list[MemorySearchHit]:
    return MemoryRepository(db).search(request)


@router.delete("/{memory_id}")
def delete_memory(memory_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    return MemoryRepository(db).delete(memory_id)
