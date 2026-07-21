from __future__ import annotations

from app.db.base import Base
from app.db import models  # noqa: F401


def test_db_metadata_contains_core_tables() -> None:
    expected = {
        "projects",
        "dataset_versions",
        "training_runs",
        "model_versions",
        "inference_jobs",
        "inference_results",
        "review_tasks",
        "memory_items",
        "report_jobs",
        "agent_runs",
        "tool_call_logs",
        "orchestration_runs",
        "orchestration_steps",
        "approval_requests",
        "audit_logs",
    }
    assert expected.issubset(set(Base.metadata.tables))
