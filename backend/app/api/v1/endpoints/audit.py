from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.repositories import AuditRepository
from app.db.session import get_db
from app.schemas.common import AuditLog

router = APIRouter()


@router.get("/logs", response_model=list[AuditLog])
def list_audit_logs(db: Session = Depends(get_db)) -> list[AuditLog]:
    return AuditRepository(db).list()
