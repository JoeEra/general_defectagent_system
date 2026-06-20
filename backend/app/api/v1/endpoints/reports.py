from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.repositories import ReportRepository
from app.db.session import get_db
from app.schemas.report import ReportCreate, ReportJob

router = APIRouter()


@router.post("", response_model=ReportJob)
def create_report(request: ReportCreate, db: Session = Depends(get_db)) -> ReportJob:
    return ReportRepository(db).create(request)


@router.get("", response_model=list[ReportJob])
def list_reports(project_id: str | None = None, db: Session = Depends(get_db)) -> list[ReportJob]:
    return ReportRepository(db).list(project_id)


@router.get("/{report_job_id}", response_model=ReportJob)
def get_report(report_job_id: str, db: Session = Depends(get_db)) -> ReportJob:
    return ReportRepository(db).get(report_job_id)


@router.delete("/{report_job_id}")
def delete_report(report_job_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    return ReportRepository(db).delete(report_job_id)


@router.get("/{report_job_id}/download")
def download_report(report_job_id: str, db: Session = Depends(get_db)) -> dict[str, str | None]:
    report = ReportRepository(db).get(report_job_id)
    return {"artifact_uri": report.artifact_uri}
