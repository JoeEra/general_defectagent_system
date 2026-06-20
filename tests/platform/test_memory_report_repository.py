from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.repositories import (
    InferenceRepository,
    MemoryRepository,
    ModelRegistryRepository,
    ProjectRepository,
    ReportRepository,
)
from app.schemas.enums import MemoryType, TaskType
from app.schemas.inference import InferenceJobCreate
from app.schemas.memory import MemoryCreate, MemorySearchRequest
from app.schemas.model_registry import ModelImportRequest
from app.schemas.project import ProjectCreate
from app.schemas.report import ReportCreate


def test_memory_search_and_report_generation_use_database(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'memory-report.db'}")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

    image_path = tmp_path / "scratch-sample.jpg"
    image_path.write_bytes(b"fake-image")

    with SessionLocal() as session:
        project = ProjectRepository(session).create(
            ProjectCreate(name="memory-report-demo", task_type=TaskType.detection, labels=["scratch", "OK"])
        )
        model = ModelRegistryRepository(session).import_model(
            ModelImportRequest(
                project_id=project.project_id,
                name="mock-detector",
                version="v1",
                task_type=TaskType.detection,
                artifact_uri="mock://detector.onnx",
                manifest={"model": {"name": "mock-detector", "version": "v1", "task_type": "detection"}},
            )
        )
        job = InferenceRepository(session).create_job(
            InferenceJobCreate(
                project_id=project.project_id,
                model_version_id=model.model_version_id,
                image_paths=[str(image_path)],
            )
        )

        memory_repo = MemoryRepository(session)
        memory = memory_repo.create(
            MemoryCreate(
                project_id=project.project_id,
                memory_type=MemoryType.case_memory,
                defect_type="scratch",
                content="scratch sample needs expert review when edge texture is ambiguous",
                expert_verified=True,
                tags=["scratch", "review"],
            )
        )
        hits = memory_repo.search(
            MemorySearchRequest(
                project_id=project.project_id,
                query_text="scratch expert review",
                defect_type="scratch",
                expert_verified_only=True,
            )
        )

        report = ReportRepository(session).create(
            ReportCreate(project_id=project.project_id, report_type="quality_daily", format="json")
        )

        assert job.succeeded == 1
        assert memory.memory_id
        assert hits[0].item.memory_id == memory.memory_id
        assert report.summary["inference_results"] == 1
        assert report.summary["memory_items"] == 1
        assert Path(report.artifact_uri or "").exists()
        assert ReportRepository(session).get(report.report_job_id).report_type == "quality_daily"
