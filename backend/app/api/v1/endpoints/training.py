from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.repositories import (
    BigModelFineTunePlanner,
    EnvironmentCheckRepository,
    GeneratedPlanRepository,
    ModelAssetTaskRepository,
    TrainingPlanRepository,
    TrainingRunRepository,
)
from app.db.session import get_db
from app.schemas.training import (
    BigModelFineTunePlan,
    BigModelFineTunePackage,
    BigModelFineTunePackageRequest,
    BigModelFineTuneRequest,
    EnvironmentCheckRequest,
    EnvironmentCheckResult,
    GeneratedPlan,
    ModelAssetTask,
    ModelAssetTaskCreate,
    TrainingPlan,
    TrainingPlanRequest,
    TrainingRun,
    TrainingRunCreate,
)

router = APIRouter()


@router.post("/plans", response_model=TrainingPlan)
def create_training_plan(request: TrainingPlanRequest, db: Session = Depends(get_db)) -> TrainingPlan:
    return TrainingPlanRepository(db).recommend(request)


@router.post("/big-model-plan", response_model=BigModelFineTunePlan)
def create_big_model_plan(request: BigModelFineTuneRequest, db: Session = Depends(get_db)) -> BigModelFineTunePlan:
    return BigModelFineTunePlanner(db).recommend(request)


@router.get("/plan-records", response_model=list[GeneratedPlan])
def list_plan_records(project_id: str | None = None, db: Session = Depends(get_db)) -> list[GeneratedPlan]:
    return GeneratedPlanRepository(db).list(project_id)


@router.delete("/plan-records/{plan_id}")
def delete_plan_record(plan_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    return GeneratedPlanRepository(db).delete(plan_id)


@router.post("/environment-check", response_model=EnvironmentCheckResult)
def check_environment(request: EnvironmentCheckRequest) -> EnvironmentCheckResult:
    return EnvironmentCheckRepository().check(request)


@router.post("/model-tasks", response_model=ModelAssetTask)
def create_model_task(request: ModelAssetTaskCreate, db: Session = Depends(get_db)) -> ModelAssetTask:
    return ModelAssetTaskRepository(db).create(request)


@router.post("/prepare-finetune-package", response_model=BigModelFineTunePackage)
def prepare_finetune_package(
    request: BigModelFineTunePackageRequest,
    db: Session = Depends(get_db),
) -> BigModelFineTunePackage:
    return ModelAssetTaskRepository(db).prepare_finetune_package(request.project_id, request.plan)


@router.get("/model-tasks", response_model=list[ModelAssetTask])
def list_model_tasks(project_id: str | None = None, db: Session = Depends(get_db)) -> list[ModelAssetTask]:
    return ModelAssetTaskRepository(db).list(project_id)


@router.post("/model-tasks/{task_id}/pause", response_model=ModelAssetTask)
def pause_model_task(task_id: str, db: Session = Depends(get_db)) -> ModelAssetTask:
    return ModelAssetTaskRepository(db).pause(task_id)


@router.post("/model-tasks/{task_id}/resume", response_model=ModelAssetTask)
def resume_model_task(task_id: str, db: Session = Depends(get_db)) -> ModelAssetTask:
    return ModelAssetTaskRepository(db).resume(task_id)


@router.delete("/model-tasks/{task_id}")
def delete_model_task(task_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    return ModelAssetTaskRepository(db).delete(task_id)


@router.post("/runs", response_model=TrainingRun)
def create_training_run(request: TrainingRunCreate, db: Session = Depends(get_db)) -> TrainingRun:
    return TrainingRunRepository(db).create_run(request)


@router.get("/runs", response_model=list[TrainingRun])
def list_training_runs(project_id: str | None = None, db: Session = Depends(get_db)) -> list[TrainingRun]:
    return TrainingRunRepository(db).list(project_id)


@router.get("/runs/{training_run_id}", response_model=TrainingRun)
def get_training_run(training_run_id: str, db: Session = Depends(get_db)) -> TrainingRun:
    return TrainingRunRepository(db).get(training_run_id)


@router.post("/runs/{training_run_id}/cancel", response_model=TrainingRun)
def cancel_training_run(training_run_id: str, db: Session = Depends(get_db)) -> TrainingRun:
    return TrainingRunRepository(db).cancel(training_run_id)


@router.delete("/runs/{training_run_id}")
def delete_training_run(training_run_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    return TrainingRunRepository(db).delete(training_run_id)
