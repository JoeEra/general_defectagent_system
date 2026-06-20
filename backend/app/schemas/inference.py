from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from .common import utc_now
from .enums import InferenceJobStatus, InspectionDecision, LatencyMode, RoutingDecision


class ThresholdProfileCreate(BaseModel):
    project_id: str
    name: str = "默认阈值"
    latency_mode: LatencyMode = LatencyMode.balanced
    ok_release_threshold: float = 0.9
    defect_alarm_threshold: float = 0.8
    big_model_escalation_threshold: float = 0.7
    human_review_threshold: float = 0.55
    max_false_pass_rate: float = 0.01
    per_class_thresholds: dict[str, float] = Field(default_factory=dict)
    settings: dict[str, Any] = Field(default_factory=dict)


class ThresholdProfile(ThresholdProfileCreate):
    threshold_profile_id: str
    created_at: datetime = Field(default_factory=utc_now)


class InferenceJobCreate(BaseModel):
    project_id: str
    model_version_id: str
    input_uri: str | None = None
    image_paths: list[str] = Field(default_factory=list)
    threshold_profile_id: str | None = None
    latency_mode: LatencyMode = LatencyMode.balanced


class InferenceUploadResponse(BaseModel):
    image_paths: list[str] = Field(default_factory=list)
    file_count: int = 0
    total_bytes: int = 0
    source_uri: str = ""


class InferenceResult(BaseModel):
    inference_result_id: str
    inference_job_id: str
    image_id: str
    image_uri: str
    decision: InspectionDecision
    defects: list[dict[str, Any]] = Field(default_factory=list)
    small_model_confidence: float
    big_model_confidence: float | None = None
    risk_score: float
    routing_decision: RoutingDecision
    model_version_id: str
    threshold_profile_id: str | None = None
    final_decision: InspectionDecision | None = None
    active_learning_candidate: bool = False
    error_message: str | None = None
    created_at: datetime = Field(default_factory=utc_now)


class InferenceJob(BaseModel):
    inference_job_id: str
    project_id: str
    model_version_id: str
    status: InferenceJobStatus = InferenceJobStatus.pending
    total: int = 0
    succeeded: int = 0
    failed: int = 0
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
