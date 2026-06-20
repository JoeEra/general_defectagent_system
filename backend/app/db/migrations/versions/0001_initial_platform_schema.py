"""initial platform schema

Revision ID: 0001_initial_platform_schema
Revises:
Create Date: 2026-06-16
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0001_initial_platform_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "projects",
        sa.Column("project_id", sa.String(length=64), primary_key=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("task_type", sa.String(length=64), nullable=False),
        sa.Column("industry", sa.String(length=255), nullable=False),
        sa.Column("object_type", sa.String(length=255), nullable=False),
        sa.Column("labels", sa.JSON(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_projects_name", "projects", ["name"])

    op.create_table(
        "dataset_versions",
        sa.Column("dataset_version_id", sa.String(length=64), primary_key=True),
        sa.Column("project_id", sa.String(length=64), sa.ForeignKey("projects.project_id"), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("source_uri", sa.Text(), nullable=False),
        sa.Column("task_type", sa.String(length=64), nullable=False),
        sa.Column("labels", sa.JSON(), nullable=False),
        sa.Column("label_mode", sa.String(length=64), nullable=False, server_default="directory_name"),
        sa.Column("label_map", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("status", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_dataset_versions_project_id", "dataset_versions", ["project_id"])

    op.create_table(
        "dataset_validation_reports",
        sa.Column("dataset_version_id", sa.String(length=64), sa.ForeignKey("dataset_versions.dataset_version_id"), primary_key=True),
        sa.Column("detected_format", sa.String(length=128), nullable=False),
        sa.Column("total_images", sa.Integer(), nullable=False),
        sa.Column("class_distribution", sa.JSON(), nullable=False),
        sa.Column("image_size_distribution", sa.JSON(), nullable=False),
        sa.Column("duplicate_count", sa.Integer(), nullable=False),
        sa.Column("corrupt_count", sa.Integer(), nullable=False),
        sa.Column("empty_label_count", sa.Integer(), nullable=False),
        sa.Column("warnings", sa.JSON(), nullable=False),
        sa.Column("manifest_uri", sa.Text()),
    )

    op.create_table(
        "training_plans",
        sa.Column("training_plan_id", sa.String(length=64), primary_key=True),
        sa.Column("project_id", sa.String(length=64), sa.ForeignKey("projects.project_id"), nullable=False),
        sa.Column("dataset_version_id", sa.String(length=64), sa.ForeignKey("dataset_versions.dataset_version_id"), nullable=False),
        sa.Column("task_type", sa.String(length=64), nullable=False),
        sa.Column("recommended_models", sa.JSON(), nullable=False),
        sa.Column("fallback_models", sa.JSON(), nullable=False),
        sa.Column("preprocessing", sa.JSON(), nullable=False),
        sa.Column("augmentations", sa.JSON(), nullable=False),
        sa.Column("hyperparameters", sa.JSON(), nullable=False),
        sa.Column("evaluation_metrics", sa.JSON(), nullable=False),
        sa.Column("export_formats", sa.JSON(), nullable=False),
        sa.Column("threshold_recommendations", sa.JSON(), nullable=False),
        sa.Column("risk_notes", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_training_plans_project_id", "training_plans", ["project_id"])

    op.create_table(
        "model_versions",
        sa.Column("model_version_id", sa.String(length=64), primary_key=True),
        sa.Column("project_id", sa.String(length=64), sa.ForeignKey("projects.project_id"), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("version", sa.String(length=128), nullable=False),
        sa.Column("task_type", sa.String(length=64), nullable=False),
        sa.Column("framework", sa.String(length=64), nullable=False),
        sa.Column("stage", sa.String(length=64), nullable=False),
        sa.Column("artifact_uri", sa.Text(), nullable=False),
        sa.Column("manifest", sa.JSON(), nullable=False),
        sa.Column("metrics", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_model_versions_project_id", "model_versions", ["project_id"])
    op.create_index("ix_model_versions_stage", "model_versions", ["stage"])

    op.create_table(
        "training_runs",
        sa.Column("training_run_id", sa.String(length=64), primary_key=True),
        sa.Column("project_id", sa.String(length=64), sa.ForeignKey("projects.project_id"), nullable=False),
        sa.Column("dataset_version_id", sa.String(length=64), sa.ForeignKey("dataset_versions.dataset_version_id"), nullable=False),
        sa.Column("training_plan_id", sa.String(length=64), sa.ForeignKey("training_plans.training_plan_id"), nullable=False),
        sa.Column("status", sa.String(length=64), nullable=False),
        sa.Column("progress", sa.Float(), nullable=False),
        sa.Column("logs", sa.JSON(), nullable=False),
        sa.Column("metrics", sa.JSON(), nullable=False),
        sa.Column("artifact_uri", sa.Text()),
        sa.Column("model_version_id", sa.String(length=64)),
        sa.Column("error_message", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_training_runs_project_id", "training_runs", ["project_id"])
    op.create_index("ix_training_runs_status", "training_runs", ["status"])

    op.create_table(
        "threshold_profiles",
        sa.Column("threshold_profile_id", sa.String(length=64), primary_key=True),
        sa.Column("project_id", sa.String(length=64), sa.ForeignKey("projects.project_id"), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("latency_mode", sa.String(length=64), nullable=False),
        sa.Column("ok_release_threshold", sa.Float(), nullable=False),
        sa.Column("defect_alarm_threshold", sa.Float(), nullable=False),
        sa.Column("big_model_escalation_threshold", sa.Float(), nullable=False),
        sa.Column("human_review_threshold", sa.Float(), nullable=False),
        sa.Column("max_false_pass_rate", sa.Float(), nullable=False),
        sa.Column("per_class_thresholds", sa.JSON(), nullable=False),
        sa.Column("settings", sa.JSON(), nullable=False),
    )
    op.create_index("ix_threshold_profiles_project_id", "threshold_profiles", ["project_id"])

    op.create_table(
        "inference_jobs",
        sa.Column("inference_job_id", sa.String(length=64), primary_key=True),
        sa.Column("project_id", sa.String(length=64), sa.ForeignKey("projects.project_id"), nullable=False),
        sa.Column("model_version_id", sa.String(length=64), sa.ForeignKey("model_versions.model_version_id"), nullable=False),
        sa.Column("status", sa.String(length=64), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column("succeeded", sa.Integer(), nullable=False),
        sa.Column("failed", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_inference_jobs_project_id", "inference_jobs", ["project_id"])
    op.create_index("ix_inference_jobs_status", "inference_jobs", ["status"])

    op.create_table(
        "inference_results",
        sa.Column("inference_result_id", sa.String(length=64), primary_key=True),
        sa.Column("inference_job_id", sa.String(length=64), sa.ForeignKey("inference_jobs.inference_job_id"), nullable=False),
        sa.Column("image_id", sa.String(length=255), nullable=False),
        sa.Column("image_uri", sa.Text(), nullable=False),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("defects", sa.JSON(), nullable=False),
        sa.Column("small_model_confidence", sa.Float(), nullable=False),
        sa.Column("big_model_confidence", sa.Float()),
        sa.Column("risk_score", sa.Float(), nullable=False),
        sa.Column("routing_decision", sa.String(length=64), nullable=False),
        sa.Column("model_version_id", sa.String(length=64), nullable=False),
        sa.Column("threshold_profile_id", sa.String(length=64)),
        sa.Column("final_decision", sa.String(length=32)),
        sa.Column("active_learning_candidate", sa.Boolean(), nullable=False),
        sa.Column("error_message", sa.Text()),
    )
    op.create_index("ix_inference_results_inference_job_id", "inference_results", ["inference_job_id"])

    op.create_table(
        "review_tasks",
        sa.Column("review_task_id", sa.String(length=64), primary_key=True),
        sa.Column("project_id", sa.String(length=64), sa.ForeignKey("projects.project_id"), nullable=False),
        sa.Column("inference_result_id", sa.String(length=64), sa.ForeignKey("inference_results.inference_result_id"), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=64), nullable=False),
        sa.Column("assigned_to", sa.String(length=128)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_review_tasks_project_id", "review_tasks", ["project_id"])
    op.create_index("ix_review_tasks_status", "review_tasks", ["status"])

    op.create_table(
        "review_decisions",
        sa.Column("review_decision_id", sa.String(length=64), primary_key=True),
        sa.Column("review_task_id", sa.String(length=64), sa.ForeignKey("review_tasks.review_task_id"), nullable=False),
        sa.Column("decision_type", sa.String(length=64), nullable=False),
        sa.Column("final_label", sa.String(length=255)),
        sa.Column("final_decision", sa.String(length=32)),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("reviewer", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "memory_items",
        sa.Column("memory_id", sa.String(length=64), primary_key=True),
        sa.Column("project_id", sa.String(length=64), sa.ForeignKey("projects.project_id"), nullable=False),
        sa.Column("memory_type", sa.String(length=64), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("defect_type", sa.String(length=255)),
        sa.Column("source_ref", sa.String(length=255)),
        sa.Column("expert_verified", sa.Boolean(), nullable=False),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("embedding_ref", sa.String(length=255)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_memory_items_project_id", "memory_items", ["project_id"])

    op.create_table(
        "report_jobs",
        sa.Column("report_job_id", sa.String(length=64), primary_key=True),
        sa.Column("project_id", sa.String(length=64), sa.ForeignKey("projects.project_id"), nullable=False),
        sa.Column("status", sa.String(length=64), nullable=False),
        sa.Column("report_type", sa.String(length=128), nullable=False),
        sa.Column("summary", sa.JSON(), nullable=False),
        sa.Column("chart_data", sa.JSON(), nullable=False),
        sa.Column("narrative", sa.Text(), nullable=False),
        sa.Column("artifact_uri", sa.Text()),
        sa.Column("error_message", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_report_jobs_project_id", "report_jobs", ["project_id"])

    op.create_table(
        "agent_runs",
        sa.Column("agent_run_id", sa.String(length=64), primary_key=True),
        sa.Column("project_id", sa.String(length=64)),
        sa.Column("user_request", sa.Text(), nullable=False),
        sa.Column("parsed_intent", sa.String(length=128), nullable=False),
        sa.Column("plan", sa.JSON(), nullable=False),
        sa.Column("final_result", sa.JSON(), nullable=False),
        sa.Column("error", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_agent_runs_project_id", "agent_runs", ["project_id"])

    op.create_table(
        "tool_call_logs",
        sa.Column("tool_call_id", sa.String(length=64), primary_key=True),
        sa.Column("agent_run_id", sa.String(length=64), sa.ForeignKey("agent_runs.agent_run_id"), nullable=False),
        sa.Column("tool_name", sa.String(length=128), nullable=False),
        sa.Column("arguments", sa.JSON(), nullable=False),
        sa.Column("result", sa.JSON(), nullable=False),
        sa.Column("error", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_tool_call_logs_agent_run_id", "tool_call_logs", ["agent_run_id"])

    op.create_table(
        "audit_logs",
        sa.Column("audit_id", sa.String(length=64), primary_key=True),
        sa.Column("action", sa.String(length=128), nullable=False),
        sa.Column("resource_type", sa.String(length=128), nullable=False),
        sa.Column("resource_id", sa.String(length=128), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    op.create_index("ix_audit_logs_resource_type", "audit_logs", ["resource_type"])
    op.create_index("ix_audit_logs_resource_id", "audit_logs", ["resource_id"])


def downgrade() -> None:
    for table in [
        "audit_logs",
        "tool_call_logs",
        "agent_runs",
        "report_jobs",
        "memory_items",
        "review_decisions",
        "review_tasks",
        "inference_results",
        "inference_jobs",
        "threshold_profiles",
        "training_runs",
        "model_versions",
        "training_plans",
        "dataset_validation_reports",
        "dataset_versions",
        "projects",
    ]:
        op.drop_table(table)
