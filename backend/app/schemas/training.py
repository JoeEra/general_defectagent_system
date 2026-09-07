from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from .common import utc_now
from .dataset import DatasetProfile
from .enums import BusinessPriority, LatencyMode, TaskType, TrainingRunStatus


class ResourceProfile(BaseModel):
    cpu_cores: int = 8
    memory_gb: int = 16
    gpu_count: int = 0
    gpu_memory_gb: int = 0


class TrainingPlanRequest(BaseModel):
    project_id: str
    dataset_version_id: str
    task_type: TaskType
    dataset_profile: DatasetProfile
    resource_profile: ResourceProfile = Field(default_factory=ResourceProfile)
    latency_mode: LatencyMode = LatencyMode.balanced
    business_priority: BusinessPriority = BusinessPriority.quality
    allow_rule_fallback: bool = False


class RecommendedModel(BaseModel):
    name: str
    reason: str


class TrainingPlan(BaseModel):
    training_plan_id: str
    project_id: str
    dataset_version_id: str
    task_type: TaskType
    recommended_models: list[RecommendedModel]
    fallback_models: list[str] = Field(default_factory=list)
    preprocessing: list[str] = Field(default_factory=list)
    augmentations: list[str] = Field(default_factory=list)
    hyperparameters: dict[str, Any] = Field(default_factory=dict)
    environment_setup: list[str] = Field(default_factory=list)
    training_commands: list[str] = Field(default_factory=list)
    validation_commands: list[str] = Field(default_factory=list)
    evaluation_metrics: list[str] = Field(default_factory=list)
    export_formats: list[str] = Field(default_factory=lambda: ["onnx"])
    threshold_recommendations: dict[str, float] = Field(default_factory=dict)
    risk_notes: list[str] = Field(default_factory=list)
    # Preserve the actual generation path so a rule fallback cannot be
    # mistaken for a model-generated plan.
    source: str = "unknown"
    created_at: datetime = Field(default_factory=utc_now)


class TrainingRunCreate(BaseModel):
    project_id: str
    dataset_version_id: str
    training_plan: TrainingPlan
    dry_run: bool = True


class TrainingRun(BaseModel):
    training_run_id: str
    project_id: str
    dataset_version_id: str
    training_plan_id: str
    status: TrainingRunStatus = TrainingRunStatus.pending
    progress: float = 0.0
    logs: list[str] = Field(default_factory=list)
    metrics: dict[str, float] = Field(default_factory=dict)
    artifact_uri: str | None = None
    model_version_id: str | None = None
    error_message: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class BigModelFineTuneRequest(BaseModel):
    project_id: str
    gpu_count: int = 1
    gpu_memory_gb: int = 24
    goal: str = "视觉质检问答与复审解释"
    local_only: bool = True
    quality_priority: str = "balanced"
    allow_rule_fallback: bool = False


class BigModelFineTunePlan(BaseModel):
    recommended_model: str
    backup_models: list[str] = Field(default_factory=list)
    method: str
    quantization: str
    estimated_vram_gb: int
    download_commands: list[str] = Field(default_factory=list)
    fine_tune_commands: list[str] = Field(default_factory=list)
    evaluation_metrics: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    source: str = "unknown"


class GeneratedPlan(BaseModel):
    plan_id: str
    project_id: str
    plan_type: str
    title: str
    status: str = "generated"
    summary: str = ""
    source: str = "system"
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class EnvironmentCheckRequest(BaseModel):
    project_id: str | None = None
    task_type: str = "small_model_training"
    required_disk_gb: int = 20
    required_gpu_memory_gb: int = 0
    command: str | None = None


class EnvironmentCheckResult(BaseModel):
    ok: bool
    status: str
    checks: list[dict[str, Any]] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)


class ModelAssetTaskCreate(BaseModel):
    project_id: str
    task_type: str
    plan: dict[str, Any] = Field(default_factory=dict)
    command: str | None = None
    target_dir: str | None = None
    allow_rule_fallback: bool = False


class BigModelFineTunePackageRequest(BaseModel):
    project_id: str
    plan: dict[str, Any] = Field(default_factory=dict)


class BigModelFineTunePackage(BaseModel):
    project_id: str
    package_dir: str
    dataset_path: str
    readme_path: str
    command_path: str | None = None
    sample_count: int = 0
    local_model_dir: str | None = None
    notes: list[str] = Field(default_factory=list)


class ModelAssetTask(BaseModel):
    task_id: str
    project_id: str
    task_type: str
    status: str
    progress: float = 0.0
    command: str = ""
    target_dir: str = ""
    process_id: int | None = None
    logs: list[str] = Field(default_factory=list)
    error_message: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
