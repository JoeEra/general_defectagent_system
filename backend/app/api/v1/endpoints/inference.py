from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.repositories import InferenceRepository
from app.db.session import get_db
from app.schemas.inference import (
    InferenceJob,
    InferenceJobCreate,
    InferenceResult,
    InferenceUploadResponse,
    ThresholdProfile,
    ThresholdProfileCreate,
)

router = APIRouter()

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def _safe_relative_path(filename: str) -> Path:
    clean_parts = [
        part
        for part in Path(filename.replace("\\", "/")).parts
        if part not in {"", ".", ".."} and not Path(part).is_absolute()
    ]
    if not clean_parts:
        clean_parts = [f"image-{uuid4().hex}.jpg"]
    return Path(*clean_parts)


@router.post("/thresholds", response_model=ThresholdProfile)
def create_threshold_profile(request: ThresholdProfileCreate, db: Session = Depends(get_db)) -> ThresholdProfile:
    return InferenceRepository(db).create_threshold(request)


@router.get("/thresholds", response_model=list[ThresholdProfile])
def list_threshold_profiles(
    project_id: str | None = None,
    db: Session = Depends(get_db),
) -> list[ThresholdProfile]:
    return InferenceRepository(db).list_thresholds(project_id)


@router.post("/jobs", response_model=InferenceJob)
def create_inference_job(request: InferenceJobCreate, db: Session = Depends(get_db)) -> InferenceJob:
    return InferenceRepository(db).create_job(request)


@router.post("/upload", response_model=InferenceUploadResponse)
async def upload_inference_images(
    project_id: str = Form(...),
    files: list[UploadFile] = File(...),
) -> InferenceUploadResponse:
    upload_dir = settings.data_dir / "inference_uploads" / project_id / uuid4().hex
    upload_dir.mkdir(parents=True, exist_ok=True)
    image_paths: list[str] = []
    total_bytes = 0
    for file in files:
        relative = _safe_relative_path(file.filename or f"image-{uuid4().hex}.jpg")
        if relative.suffix.lower() not in IMAGE_SUFFIXES:
            continue
        destination = upload_dir / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("wb") as output:
            while chunk := await file.read(1024 * 1024):
                output.write(chunk)
                total_bytes += len(chunk)
        image_paths.append(str(destination))
    return InferenceUploadResponse(
        image_paths=image_paths,
        file_count=len(image_paths),
        total_bytes=total_bytes,
        source_uri=str(upload_dir),
    )


@router.get("/jobs", response_model=list[InferenceJob])
def list_inference_jobs(project_id: str | None = None, db: Session = Depends(get_db)) -> list[InferenceJob]:
    return InferenceRepository(db).list_jobs(project_id)


@router.get("/jobs/{inference_job_id}", response_model=InferenceJob)
def get_inference_job(inference_job_id: str, db: Session = Depends(get_db)) -> InferenceJob:
    return InferenceRepository(db).get_job(inference_job_id)


@router.get("/jobs/{inference_job_id}/results", response_model=list[InferenceResult])
def get_inference_results(inference_job_id: str, db: Session = Depends(get_db)) -> list[InferenceResult]:
    return InferenceRepository(db).results(inference_job_id)


@router.delete("/jobs/{inference_job_id}")
def delete_inference_job(inference_job_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    return InferenceRepository(db).delete_job(inference_job_id)


@router.delete("/results/{inference_result_id}")
def delete_inference_result(inference_result_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    return InferenceRepository(db).delete_result(inference_result_id)


@router.get("/jobs/{inference_job_id}/export")
def export_inference_results(
    inference_job_id: str,
    format: str = "json",
    db: Session = Depends(get_db),
) -> dict[str, str]:
    return InferenceRepository(db).export(inference_job_id, format)
