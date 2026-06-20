from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from .common import utc_now
from .enums import TaskType


class ProjectCreate(BaseModel):
    name: str
    task_type: TaskType = TaskType.detection
    industry: str = "工业视觉质检"
    object_type: str = "待检产品"
    labels: list[str] = Field(default_factory=list)
    description: str = ""


class Project(BaseModel):
    project_id: str
    name: str
    task_type: TaskType
    industry: str
    object_type: str
    labels: list[str] = Field(default_factory=list)
    description: str = ""
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
