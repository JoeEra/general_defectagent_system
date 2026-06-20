from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.repositories import ModelRegistryRepository
from app.db.session import get_db
from app.schemas.enums import ModelStage
from app.schemas.model_registry import ModelImportRequest, ModelVersion

router = APIRouter()


@router.post("/import", response_model=ModelVersion)
def import_model(request: ModelImportRequest, db: Session = Depends(get_db)) -> ModelVersion:
    return ModelRegistryRepository(db).import_model(request)


@router.get("", response_model=list[ModelVersion])
def list_models(project_id: str | None = None, db: Session = Depends(get_db)) -> list[ModelVersion]:
    return ModelRegistryRepository(db).list(project_id)


@router.get("/{model_version_id}", response_model=ModelVersion)
def get_model(model_version_id: str, db: Session = Depends(get_db)) -> ModelVersion:
    return ModelRegistryRepository(db).get(model_version_id)


@router.post("/{model_version_id}/promote", response_model=ModelVersion)
def promote_model(
    model_version_id: str,
    target_stage: ModelStage = ModelStage.champion,
    db: Session = Depends(get_db),
) -> ModelVersion:
    return ModelRegistryRepository(db).promote(model_version_id, target_stage)


@router.post("/{model_version_id}/archive", response_model=ModelVersion)
def archive_model(model_version_id: str, db: Session = Depends(get_db)) -> ModelVersion:
    return ModelRegistryRepository(db).archive(model_version_id)


@router.delete("/{model_version_id}")
def delete_model(model_version_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    return ModelRegistryRepository(db).delete(model_version_id)
