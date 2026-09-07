from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from .common import utc_now
from .enums import TaskType


class LabelMapping(BaseModel):
    code: str
    name: str


class DatasetVersionCreate(BaseModel):
    project_id: str
    name: str = "dataset-v1"
    source_uri: str
    task_type: TaskType = TaskType.detection
    labels: list[str] = Field(default_factory=list)
    label_mode: str = "directory_name"
    label_map: list[LabelMapping] = Field(default_factory=list)


class DatasetLabelMapUpdate(BaseModel):
    label_map: list[LabelMapping] = Field(default_factory=list)


class DatasetUploadResponse(BaseModel):
    source_uri: str
    file_count: int
    total_bytes: int


class DatasetUploadFinalizeRequest(BaseModel):
    project_id: str
    upload_id: str


class DatasetIntakeAnalyzeRequest(BaseModel):
    project_id: str
    upload_id: str


class DatasetIntakeOption(BaseModel):
    option_id: str
    title: str
    summary: str
    task_type: TaskType
    label_mode: str
    confidence: float = Field(ge=0, le=1)
    recommended: bool = False
    labels: list[str] = Field(default_factory=list)
    label_map: list[LabelMapping] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)


class DatasetIntakeAnalysis(BaseModel):
    source_uri: str
    file_count: int
    total_bytes: int
    status: str = "ready"
    source: str = "local-rule"
    detected_structure: str
    evidence: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    options: list[DatasetIntakeOption] = Field(default_factory=list)


class DatasetVersion(BaseModel):
    dataset_version_id: str
    project_id: str
    name: str
    source_uri: str
    task_type: TaskType
    labels: list[str] = Field(default_factory=list)
    label_mode: str = "directory_name"
    label_map: list[LabelMapping] = Field(default_factory=list)
    status: str = "created"
    created_at: datetime = Field(default_factory=utc_now)


class DatasetValidationReport(BaseModel):
    dataset_version_id: str
    detected_format: str
    total_images: int
    class_distribution: dict[str, int] = Field(default_factory=dict)
    image_size_distribution: dict[str, int] = Field(default_factory=dict)
    duplicate_count: int = 0
    corrupt_count: int = 0
    empty_label_count: int = 0
    warnings: list[str] = Field(default_factory=list)
    manifest_uri: str | None = None


class DatasetProfile(BaseModel):
    dataset_version_id: str
    task_type: TaskType
    dataset_size: int
    num_classes: int
    class_distribution: dict[str, int] = Field(default_factory=dict)
    defect_size_distribution: dict[str, int] = Field(default_factory=dict)
    has_masks: bool = False
    has_only_good_samples: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class DatasetConfigPlanRequest(BaseModel):
    project_id: str
    dataset_version_id: str
    target_train_ratio: float = 0.7
    target_val_ratio: float = 0.2
    target_head_ratio: float = 0.7
    target_middle_ratio: float = 0.2
    augmentation_level: str = "balanced"
    allow_rule_fallback: bool = False


class DatasetReasoningStep(BaseModel):
    stage: str
    title: str
    status: str = "completed"
    observation: str
    conclusion: str


class DatasetConfigPlan(BaseModel):
    dataset_version_id: str
    project_id: str
    status: str = "ready"
    confidence: float = Field(default=0.0, ge=0, le=1)
    decision_summary: str = ""
    evidence: list[str] = Field(default_factory=list)
    analysis_steps: list[DatasetReasoningStep] = Field(default_factory=list)
    split_strategy: dict[str, Any] = Field(default_factory=dict)
    tier_strategy: dict[str, Any] = Field(default_factory=dict)
    augmentation_strategy: dict[str, Any] = Field(default_factory=dict)
    generation_model_placeholder: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    source: str = "system"


class DatasetProcessRequest(BaseModel):
    project_id: str
    train_ratio: float = 0.7
    val_ratio: float = 0.2
    head_ratio: float = 0.7
    middle_ratio: float = 0.2
    seed: int = 42


class DatasetProcessResult(BaseModel):
    dataset_version_id: str
    output_dir: str
    train_count: int
    val_count: int
    holdout_count: int
    head_count: int
    middle_count: int
    tail_count: int
    manifest_uri: str
    logs: list[str] = Field(default_factory=list)


class DatasetAugmentRequest(BaseModel):
    project_id: str
    mode: str = "balanced"
    max_per_class: int = 20
    seed: int = 42


class DatasetAugmentResult(BaseModel):
    dataset_version_id: str
    output_dir: str
    generated_count: int
    manifest_uri: str
    logs: list[str] = Field(default_factory=list)


class DatasetGenerationPlaceholder(BaseModel):
    dataset_version_id: str
    status: str = "reserved"
    message: str
    suggested_inputs: list[str] = Field(default_factory=list)
