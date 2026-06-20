from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.repositories import (
    DatasetRepository,
    ModelRegistryRepository,
    ProjectRepository,
    TrainingPlanRepository,
    TrainingRunRepository,
)
from app.schemas.dataset import DatasetProfile, DatasetVersionCreate
from app.schemas.enums import BusinessPriority, LatencyMode, ModelStage, TaskType
from app.schemas.model_registry import ModelImportRequest
from app.schemas.project import ProjectCreate
from app.schemas.training import ResourceProfile, TrainingPlanRequest, TrainingRunCreate


def test_training_run_registers_model_and_promotes_champion(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'training.db'}")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

    dataset_root = tmp_path / "dataset"
    (dataset_root / "scratch").mkdir(parents=True)
    (dataset_root / "scratch" / "a.jpg").write_bytes(b"fake-a")

    with SessionLocal() as session:
        project = ProjectRepository(session).create(
            ProjectCreate(name="training-demo", task_type=TaskType.detection, labels=["scratch"])
        )
        dataset = DatasetRepository(session).create(
            DatasetVersionCreate(
                project_id=project.project_id,
                name="v1",
                source_uri=str(dataset_root),
                task_type=TaskType.detection,
                labels=project.labels,
            )
        )
        profile = DatasetProfile(
            dataset_version_id=dataset.dataset_version_id,
            task_type=TaskType.detection,
            dataset_size=1,
            num_classes=1,
            class_distribution={"scratch": 1},
        )
        plan = TrainingPlanRepository(session).recommend(
            TrainingPlanRequest(
                project_id=project.project_id,
                dataset_version_id=dataset.dataset_version_id,
                task_type=TaskType.detection,
                dataset_profile=profile,
                resource_profile=ResourceProfile(gpu_count=1, gpu_memory_gb=8),
                latency_mode=LatencyMode.quality_first,
                business_priority=BusinessPriority.quality,
            )
        )

        run = TrainingRunRepository(session).create_run(
            TrainingRunCreate(
                project_id=project.project_id,
                dataset_version_id=dataset.dataset_version_id,
                training_plan=plan,
                dry_run=True,
            )
        )

        assert run.status == "succeeded"
        assert run.model_version_id
        models_repo = ModelRegistryRepository(session)
        model = models_repo.get(run.model_version_id)
        assert model.stage == "candidate"
        assert model.metrics["map50"] > 0

        promoted = models_repo.promote(model.model_version_id, ModelStage.champion)
        assert promoted.stage == "champion"

        imported = models_repo.import_model(
            ModelImportRequest(
                project_id=project.project_id,
                name="second-model",
                version="v2",
                task_type=TaskType.detection,
                artifact_uri="mock://second.onnx",
                manifest={"model": {"name": "second-model", "version": "v2", "task_type": "detection"}},
            )
        )
        promoted_second = models_repo.promote(imported.model_version_id, ModelStage.champion)
        archived_first = models_repo.get(model.model_version_id)

        assert promoted_second.stage == "champion"
        assert archived_first.stage == "archived"
