from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.repositories import ProjectRepository
from app.db.session import get_db
from app.schemas.project import Project, ProjectCreate

router = APIRouter()


@router.post("", response_model=Project)
def create_project(request: ProjectCreate, db: Session = Depends(get_db)) -> Project:
    return ProjectRepository(db).create(request)


@router.get("", response_model=list[Project])
def list_projects(db: Session = Depends(get_db)) -> list[Project]:
    return ProjectRepository(db).list()


@router.get("/{project_id}", response_model=Project)
def get_project(project_id: str, db: Session = Depends(get_db)) -> Project:
    return ProjectRepository(db).get(project_id)


@router.delete("/{project_id}")
def delete_project(project_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    return ProjectRepository(db).delete(project_id)
