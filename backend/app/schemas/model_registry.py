from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from .common import utc_now
from .enums import ModelStage, TaskType


class ModelImportRequest(BaseModel):
    project_id: str
    name: str
    version: str
    task_type: TaskType
    framework: str = "mock"
    artifact_uri: str
    manifest: dict[str, Any] = Field(default_factory=dict)
    metrics: dict[str, float] = Field(default_factory=dict)


class ModelVersion(BaseModel):
    model_version_id: str
    project_id: str
    name: str
    version: str
    task_type: TaskType
    framework: str = "mock"
    stage: ModelStage = ModelStage.candidate
    artifact_uri: str
    manifest: dict[str, Any] = Field(default_factory=dict)
    metrics: dict[str, float] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

