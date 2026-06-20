from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from .common import utc_now
from .enums import ReviewDecisionType, ReviewStatus


class ReviewTask(BaseModel):
    review_task_id: str
    project_id: str
    inference_result_id: str
    reason: str
    priority: int = 50
    status: ReviewStatus = ReviewStatus.pending
    assigned_to: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    resolved_at: datetime | None = None


class ReviewDecisionCreate(BaseModel):
    decision_type: ReviewDecisionType
    final_label: str | None = None
    final_decision: str | None = None
    comment: str = ""
    reviewer: str = "expert"


class ReviewDecision(BaseModel):
    review_decision_id: str
    review_task_id: str
    decision_type: ReviewDecisionType
    final_label: str | None = None
    final_decision: str | None = None
    comment: str = ""
    reviewer: str = "expert"
    created_at: datetime = Field(default_factory=utc_now)

