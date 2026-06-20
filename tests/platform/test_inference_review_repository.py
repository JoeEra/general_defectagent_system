from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.models import InferenceResultModel, MemoryItemModel
from app.db.repositories import (
    DatasetRepository,
    InferenceRepository,
    ProjectRepository,
    ReviewRepository,
    TrainingPlanRepository,
    TrainingRunRepository,
)
from app.schemas.dataset import DatasetProfile, DatasetVersionCreate
from app.schemas.enums import BusinessPriority, LatencyMode, ReviewDecisionType, TaskType
from app.schemas.inference import InferenceJobCreate, ThresholdProfileCreate
from app.schemas.project import ProjectCreate
from app.schemas.review import ReviewDecisionCreate
from app.schemas.training import ResourceProfile, TrainingPlanRequest, TrainingRunCreate


def test_inference_routing_creates_review_and_review_writes_memory(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'inference.db'}")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

    dataset_root = tmp_path / "dataset"
    (dataset_root / "scratch").mkdir(parents=True)
    image_path = dataset_root / "scratch" / "a.jpg"
    image_path.write_bytes(b"fake-a")

    with SessionLocal() as session:
        project = ProjectRepository(session).create(
            ProjectCreate(name="严格复审", task_type=TaskType.detection, labels=["scratch"])
        )
        dataset = DatasetRepository(session).create(
            DatasetVersionCreate(
                project_id=project.project_id,
                name="严格复审",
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
        assert run.model_version_id

        inference_repo = InferenceRepository(session)
        threshold = inference_repo.create_threshold(
            ThresholdProfileCreate(
                project_id=project.project_id,
                name="严格复审",
                latency_mode=LatencyMode.quality_first,
                ok_release_threshold=0.99,
                big_model_escalation_threshold=0.99,
                human_review_threshold=0.95,
            )
        )
        job = inference_repo.create_job(
            InferenceJobCreate(
                project_id=project.project_id,
                model_version_id=run.model_version_id,
                image_paths=[str(image_path)],
                threshold_profile_id=threshold.threshold_profile_id,
                latency_mode=LatencyMode.quality_first,
            )
        )

        results = inference_repo.results(job.inference_job_id)
        assert len(results) == 1
        review_tasks = ReviewRepository(session).list(project.project_id)
        assert len(review_tasks) == 1

        decision = ReviewRepository(session).decide(
            review_tasks[0].review_task_id,
            ReviewDecisionCreate(
                decision_type=ReviewDecisionType.modify_label,
                final_label="scratch",
                final_decision="NG",
                comment="专家确认划痕，进入主动学习。",
                reviewer="qa-lead",
            ),
        )
        assert decision.review_decision_id

        result_row = session.scalar(
            select(InferenceResultModel).where(
                InferenceResultModel.inference_result_id == results[0].inference_result_id
            )
        )
        assert result_row is not None
        assert result_row.active_learning_candidate is True
        assert result_row.final_decision == "NG"

        memories = session.scalars(
            select(MemoryItemModel).where(MemoryItemModel.project_id == project.project_id)
        ).all()
        assert len(memories) == 1
        assert memories[0].expert_verified is True

        export = inference_repo.export(job.inference_job_id)
        assert Path(export["path"]).exists()
