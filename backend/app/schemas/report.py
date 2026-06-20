from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from .common import utc_now
from .enums import ReportJobStatus


class ReportCreate(BaseModel):
    project_id: str
    report_type: str = "batch_defect_report"
    time_range: str = "last_7_days"
    defect_types: list[str] = Field(default_factory=list)
    group_by: str = "defect_type"
    charts: list[str] = Field(default_factory=lambda: ["defect_count"])
    format: str = "html"
    include_samples: bool = True
    language: str = "zh-CN"
    allow_rule_fallback: bool = False


class ReportJob(BaseModel):
    report_job_id: str
    project_id: str
    status: ReportJobStatus = ReportJobStatus.pending
    report_type: str
    summary: dict[str, Any] = Field(default_factory=dict)
    chart_data: dict[str, Any] = Field(default_factory=dict)
    narrative: str = ""
    artifact_uri: str | None = None
    error_message: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
