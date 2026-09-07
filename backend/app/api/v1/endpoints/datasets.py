from __future__ import annotations

import shutil
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.repositories import DatasetRepository
from app.db.session import get_db
from app.schemas.dataset import (
    DatasetAugmentRequest,
    DatasetAugmentResult,
    DatasetConfigPlan,
    DatasetConfigPlanRequest,
    DatasetGenerationPlaceholder,
    DatasetIntakeAnalysis,
    DatasetIntakeAnalyzeRequest,
    DatasetLabelMapUpdate,
    DatasetProcessRequest,
    DatasetProcessResult,
    DatasetProfile,
    DatasetUploadFinalizeRequest,
    DatasetUploadResponse,
    DatasetValidationReport,
    DatasetVersion,
    DatasetVersionCreate,
)
from app.services.dataset_intake import DatasetIntakeAgent

router = APIRouter()


def _safe_relative_path(filename: str) -> Path:
    clean_parts = [
        part
        for part in Path(filename.replace("\\", "/")).parts
        if part not in {"", ".", ".."} and not Path(part).is_absolute()
    ]
    if not clean_parts:
        clean_parts = [f"file-{uuid4().hex}"]
    return Path(*clean_parts)


def _safe_upload_id(upload_id: str) -> str:
    if not upload_id or any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for char in upload_id):
        raise HTTPException(status_code=400, detail="upload_id 不合法。")
    return upload_id


def _upload_dir(project_id: str, upload_id: str) -> Path:
    return settings.data_dir / "uploaded_datasets" / project_id / _safe_upload_id(upload_id)


def _dataset_root(upload_dir: Path, saved_paths: list[Path]) -> Path:
    relative_paths = [path.relative_to(upload_dir) for path in saved_paths if path.is_file()]
    first_parts = {path.parts[0] for path in relative_paths if len(path.parts) > 1}
    if len(first_parts) == 1:
        candidate = upload_dir / next(iter(first_parts))
        if (candidate / "images").exists() or (candidate / "labels").exists() or (candidate / "masks").exists():
            return candidate
        if any(child.is_dir() for child in candidate.iterdir()):
            return candidate
    return upload_dir


def _finalize_uploaded_dataset(upload_dir: Path) -> DatasetUploadResponse:
    saved_paths = [path for path in upload_dir.rglob("*") if path.is_file()]
    total_bytes = sum(path.stat().st_size for path in saved_paths)
    if len(saved_paths) == 1 and saved_paths[0].suffix.lower() == ".zip":
        source_uri = str(saved_paths[0])
    else:
        source_uri = str(_dataset_root(upload_dir, saved_paths))
    return DatasetUploadResponse(source_uri=source_uri, file_count=len(saved_paths), total_bytes=total_bytes)


@router.post("", response_model=DatasetVersion)
def create_dataset_version(request: DatasetVersionCreate, db: Session = Depends(get_db)) -> DatasetVersion:
    return DatasetRepository(db).create(request)


@router.post("/upload", response_model=DatasetUploadResponse)
async def upload_dataset(
    project_id: str = Form(...),
    files: list[UploadFile] = File(...),
) -> DatasetUploadResponse:
    upload_dir = settings.data_dir / "uploaded_datasets" / project_id / uuid4().hex
    upload_dir.mkdir(parents=True, exist_ok=True)
    saved_paths: list[Path] = []
    total_bytes = 0
    for file in files:
        relative_path = _safe_relative_path(file.filename or f"file-{uuid4().hex}")
        destination = upload_dir / relative_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        content = await file.read()
        destination.write_bytes(content)
        saved_paths.append(destination)
        total_bytes += len(content)
    return _finalize_uploaded_dataset(upload_dir)


@router.post("/upload-file")
async def upload_dataset_file(
    project_id: str = Form(...),
    upload_id: str = Form(...),
    relative_path: str = Form(...),
    file: UploadFile = File(...),
) -> dict[str, str]:
    upload_dir = _upload_dir(project_id, upload_id)
    relative = _safe_relative_path(relative_path or file.filename or f"file-{uuid4().hex}")
    destination = upload_dir / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as output:
        while chunk := await file.read(1024 * 1024):
            output.write(chunk)
    return {"status": "saved", "path": str(relative)}


@router.post("/upload-finalize", response_model=DatasetUploadResponse)
def finalize_dataset_upload(request: DatasetUploadFinalizeRequest) -> DatasetUploadResponse:
    upload_dir = _upload_dir(request.project_id, request.upload_id)
    if not upload_dir.exists():
        raise HTTPException(status_code=404, detail="上传会话不存在。")
    return _finalize_uploaded_dataset(upload_dir)


@router.delete("/upload/{project_id}/{upload_id}")
def abort_dataset_upload(project_id: str, upload_id: str) -> dict[str, str]:
    upload_dir = _upload_dir(project_id, upload_id)
    if upload_dir.exists():
        shutil.rmtree(upload_dir)
    return {"status": "removed"}


@router.post("/analyze-upload", response_model=DatasetIntakeAnalysis)
def analyze_dataset_upload(request: DatasetIntakeAnalyzeRequest) -> DatasetIntakeAnalysis:
    upload_dir = _upload_dir(request.project_id, request.upload_id)
    if not upload_dir.exists():
        raise HTTPException(status_code=404, detail="上传会话不存在，请重新选择数据集。")
    upload = _finalize_uploaded_dataset(upload_dir)
    return DatasetIntakeAgent().analyze(upload, upload_dir)


@router.get("", response_model=list[DatasetVersion])
def list_dataset_versions(
    project_id: str | None = None,
    db: Session = Depends(get_db),
) -> list[DatasetVersion]:
    return DatasetRepository(db).list(project_id)


@router.get("/{dataset_version_id}", response_model=DatasetVersion)
def get_dataset_version(dataset_version_id: str, db: Session = Depends(get_db)) -> DatasetVersion:
    return DatasetRepository(db).get(dataset_version_id)


@router.delete("/{dataset_version_id}")
def delete_dataset_version(dataset_version_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    return DatasetRepository(db).delete(dataset_version_id)


@router.put("/{dataset_version_id}/label-map", response_model=DatasetVersion)
def update_dataset_label_map(
    dataset_version_id: str,
    request: DatasetLabelMapUpdate,
    db: Session = Depends(get_db),
) -> DatasetVersion:
    rows = [item.model_dump(mode="json") for item in request.label_map]
    return DatasetRepository(db).update_label_map(dataset_version_id, rows)


@router.post("/{dataset_version_id}/config-plan", response_model=DatasetConfigPlan)
def recommend_dataset_config_plan(
    dataset_version_id: str,
    request: DatasetConfigPlanRequest,
    db: Session = Depends(get_db),
) -> DatasetConfigPlan:
    if request.dataset_version_id != dataset_version_id:
        raise HTTPException(status_code=400, detail="请求中的 dataset_version_id 与路径不一致。")
    return DatasetRepository(db).recommend_config_plan(request)


@router.post("/{dataset_version_id}/process", response_model=DatasetProcessResult)
def process_dataset(
    dataset_version_id: str,
    request: DatasetProcessRequest,
    db: Session = Depends(get_db),
) -> DatasetProcessResult:
    return DatasetRepository(db).process_dataset(dataset_version_id, request)


@router.post("/{dataset_version_id}/augment", response_model=DatasetAugmentResult)
def augment_dataset(
    dataset_version_id: str,
    request: DatasetAugmentRequest,
    db: Session = Depends(get_db),
) -> DatasetAugmentResult:
    return DatasetRepository(db).augment_dataset(dataset_version_id, request)


@router.get("/{dataset_version_id}/generation-placeholder", response_model=DatasetGenerationPlaceholder)
def generation_placeholder(dataset_version_id: str, db: Session = Depends(get_db)) -> DatasetGenerationPlaceholder:
    return DatasetRepository(db).generation_placeholder(dataset_version_id)


@router.post("/{dataset_version_id}/validate", response_model=DatasetValidationReport)
def validate_dataset(dataset_version_id: str, db: Session = Depends(get_db)) -> DatasetValidationReport:
    return DatasetRepository(db).validate(dataset_version_id)


@router.get("/{dataset_version_id}/profile", response_model=DatasetProfile)
def profile_dataset(dataset_version_id: str, db: Session = Depends(get_db)) -> DatasetProfile:
    return DatasetRepository(db).profile(dataset_version_id)
