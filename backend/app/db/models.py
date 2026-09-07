from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JsonDict, TimestampMixin, utc_now


class ProjectModel(TimestampMixin, Base):
    __tablename__ = "projects"

    project_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    task_type: Mapped[str] = mapped_column(String(64), nullable=False)
    industry: Mapped[str] = mapped_column(String(255), nullable=False)
    object_type: Mapped[str] = mapped_column(String(255), nullable=False)
    labels: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)

    datasets: Mapped[list["DatasetVersionModel"]] = relationship(back_populates="project")
    models: Mapped[list["ModelVersionModel"]] = relationship(back_populates="project")


class DatasetVersionModel(TimestampMixin, Base):
    __tablename__ = "dataset_versions"

    dataset_version_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.project_id"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_uri: Mapped[str] = mapped_column(Text, nullable=False)
    task_type: Mapped[str] = mapped_column(String(64), nullable=False)
    labels: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    label_mode: Mapped[str] = mapped_column(String(64), default="directory_name", nullable=False)
    label_map: Mapped[list[JsonDict]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(64), default="created", nullable=False)

    project: Mapped[ProjectModel] = relationship(back_populates="datasets")


class DatasetValidationReportModel(Base):
    __tablename__ = "dataset_validation_reports"

    dataset_version_id: Mapped[str] = mapped_column(
        ForeignKey("dataset_versions.dataset_version_id"),
        primary_key=True,
    )
    detected_format: Mapped[str] = mapped_column(String(128), nullable=False)
    total_images: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    class_distribution: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)
    image_size_distribution: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    corrupt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    empty_label_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    warnings: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    manifest_uri: Mapped[str | None] = mapped_column(Text)


class TrainingPlanModel(TimestampMixin, Base):
    __tablename__ = "training_plans"

    training_plan_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.project_id"), index=True, nullable=False)
    dataset_version_id: Mapped[str] = mapped_column(ForeignKey("dataset_versions.dataset_version_id"), nullable=False)
    task_type: Mapped[str] = mapped_column(String(64), nullable=False)
    recommended_models: Mapped[list[JsonDict]] = mapped_column(JSON, default=list, nullable=False)
    fallback_models: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    preprocessing: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    augmentations: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    hyperparameters: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)
    environment_setup: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    training_commands: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    validation_commands: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    evaluation_metrics: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    export_formats: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    threshold_recommendations: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)
    risk_notes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)


class GeneratedPlanModel(TimestampMixin, Base):
    __tablename__ = "generated_plans"

    plan_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.project_id"), index=True, nullable=False)
    plan_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(64), default="generated", nullable=False, index=True)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source: Mapped[str] = mapped_column(String(128), default="system", nullable=False)
    payload: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)


class TrainingRunModel(TimestampMixin, Base):
    __tablename__ = "training_runs"

    training_run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.project_id"), index=True, nullable=False)
    dataset_version_id: Mapped[str] = mapped_column(ForeignKey("dataset_versions.dataset_version_id"), nullable=False)
    training_plan_id: Mapped[str] = mapped_column(ForeignKey("training_plans.training_plan_id"), nullable=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    progress: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    logs: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    metrics: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)
    artifact_uri: Mapped[str | None] = mapped_column(Text)
    model_version_id: Mapped[str | None] = mapped_column(String(64))
    error_message: Mapped[str | None] = mapped_column(Text)


class ModelVersionModel(TimestampMixin, Base):
    __tablename__ = "model_versions"

    model_version_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.project_id"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    version: Mapped[str] = mapped_column(String(128), nullable=False)
    task_type: Mapped[str] = mapped_column(String(64), nullable=False)
    framework: Mapped[str] = mapped_column(String(64), default="mock", nullable=False)
    stage: Mapped[str] = mapped_column(String(64), default="candidate", index=True, nullable=False)
    artifact_uri: Mapped[str] = mapped_column(Text, nullable=False)
    manifest: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)
    metrics: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)

    project: Mapped[ProjectModel] = relationship(back_populates="models")


class ModelAssetTaskModel(TimestampMixin, Base):
    __tablename__ = "model_asset_tasks"

    task_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.project_id"), index=True, nullable=False)
    task_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(64), default="queued", nullable=False, index=True)
    progress: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    command: Mapped[str] = mapped_column(Text, default="", nullable=False)
    target_dir: Mapped[str] = mapped_column(Text, default="", nullable=False)
    process_id: Mapped[int | None] = mapped_column(Integer)
    plan: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)
    logs: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text)


class ThresholdProfileModel(Base):
    __tablename__ = "threshold_profiles"

    threshold_profile_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.project_id"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    latency_mode: Mapped[str] = mapped_column(String(64), nullable=False)
    ok_release_threshold: Mapped[float] = mapped_column(Float, nullable=False)
    defect_alarm_threshold: Mapped[float] = mapped_column(Float, nullable=False)
    big_model_escalation_threshold: Mapped[float] = mapped_column(Float, nullable=False)
    human_review_threshold: Mapped[float] = mapped_column(Float, nullable=False)
    max_false_pass_rate: Mapped[float] = mapped_column(Float, nullable=False)
    per_class_thresholds: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)
    settings: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)


class InferenceJobModel(TimestampMixin, Base):
    __tablename__ = "inference_jobs"

    inference_job_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.project_id"), index=True, nullable=False)
    model_version_id: Mapped[str] = mapped_column(ForeignKey("model_versions.model_version_id"), nullable=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    succeeded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class InferenceResultModel(Base):
    __tablename__ = "inference_results"

    inference_result_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    inference_job_id: Mapped[str] = mapped_column(ForeignKey("inference_jobs.inference_job_id"), index=True, nullable=False)
    image_id: Mapped[str] = mapped_column(String(255), nullable=False)
    image_uri: Mapped[str] = mapped_column(Text, nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    defects: Mapped[list[JsonDict]] = mapped_column(JSON, default=list, nullable=False)
    small_model_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    big_model_confidence: Mapped[float | None] = mapped_column(Float)
    risk_score: Mapped[float] = mapped_column(Float, nullable=False)
    routing_decision: Mapped[str] = mapped_column(String(64), nullable=False)
    model_version_id: Mapped[str] = mapped_column(String(64), nullable=False)
    threshold_profile_id: Mapped[str | None] = mapped_column(String(64))
    final_decision: Mapped[str | None] = mapped_column(String(32))
    active_learning_candidate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text)


class ReviewTaskModel(Base):
    __tablename__ = "review_tasks"

    review_task_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.project_id"), index=True, nullable=False)
    inference_result_id: Mapped[str] = mapped_column(ForeignKey("inference_results.inference_result_id"), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    status: Mapped[str] = mapped_column(String(64), default="pending", index=True, nullable=False)
    assigned_to: Mapped[str | None] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ReviewDecisionModel(Base):
    __tablename__ = "review_decisions"

    review_decision_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    review_task_id: Mapped[str] = mapped_column(ForeignKey("review_tasks.review_task_id"), nullable=False)
    decision_type: Mapped[str] = mapped_column(String(64), nullable=False)
    final_label: Mapped[str | None] = mapped_column(String(255))
    final_decision: Mapped[str | None] = mapped_column(String(32))
    comment: Mapped[str] = mapped_column(Text, default="", nullable=False)
    reviewer: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class MemoryItemModel(Base):
    __tablename__ = "memory_items"

    memory_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.project_id"), index=True, nullable=False)
    memory_type: Mapped[str] = mapped_column(String(64), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    defect_type: Mapped[str | None] = mapped_column(String(255))
    source_ref: Mapped[str | None] = mapped_column(String(255))
    expert_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    embedding_ref: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ReportJobModel(TimestampMixin, Base):
    __tablename__ = "report_jobs"

    report_job_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.project_id"), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False)
    report_type: Mapped[str] = mapped_column(String(128), nullable=False)
    summary: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)
    chart_data: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)
    narrative: Mapped[str] = mapped_column(Text, default="", nullable=False)
    artifact_uri: Mapped[str | None] = mapped_column(Text)
    error_message: Mapped[str | None] = mapped_column(Text)


class AgentRunModel(Base):
    __tablename__ = "agent_runs"

    agent_run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str | None] = mapped_column(String(64), index=True)
    user_request: Mapped[str] = mapped_column(Text, nullable=False)
    parsed_intent: Mapped[str] = mapped_column(String(128), nullable=False)
    plan: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    final_result: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LLMProviderConfigModel(TimestampMixin, Base):
    __tablename__ = "llm_provider_configs"

    config_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    base_url: Mapped[str | None] = mapped_column(Text)
    api_key: Mapped[str] = mapped_column(Text, default="", nullable=False)
    api_key_encrypted: Mapped[str] = mapped_column(Text, default="", nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    monthly_budget_cny: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    used_budget_cny: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)


class LLMUsageEventModel(Base):
    __tablename__ = "llm_usage_events"

    usage_event_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    config_id: Mapped[str] = mapped_column(ForeignKey("llm_provider_configs.config_id"), index=True, nullable=False)
    project_id: Mapped[str | None] = mapped_column(String(64), index=True)
    task_type: Mapped[str] = mapped_column(String(128), nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_cny: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AgentSettingModel(TimestampMixin, Base):
    __tablename__ = "agent_settings"

    agent_key: Mapped[str] = mapped_column(String(128), primary_key=True)
    provider_config_id: Mapped[str | None] = mapped_column(String(64), index=True)
    runtime_type: Mapped[str] = mapped_column(String(64), default="api", nullable=False)
    local_service_type: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    local_base_url: Mapped[str] = mapped_column(Text, default="", nullable=False)
    local_model_name: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    local_model_path: Mapped[str] = mapped_column(Text, default="", nullable=False)
    system_prompt: Mapped[str] = mapped_column(Text, default="", nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)


class AgentTaskModel(TimestampMixin, Base):
    __tablename__ = "agent_tasks"

    task_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str | None] = mapped_column(String(64), index=True)
    task_type: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(64), default="pending", nullable=False, index=True)
    steps: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    result: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)
    provider_config_id: Mapped[str | None] = mapped_column(String(64), index=True)
    error: Mapped[str | None] = mapped_column(Text)


class OrchestrationRunModel(Base):
    __tablename__ = "orchestration_runs"

    orchestration_run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str | None] = mapped_column(String(64), index=True)
    orchestrator_key: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    user_requirement: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(64), default="pending", nullable=False, index=True)
    context: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)
    final_result: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class OrchestrationStepModel(Base):
    __tablename__ = "orchestration_steps"

    step_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    orchestration_run_id: Mapped[str] = mapped_column(
        ForeignKey("orchestration_runs.orchestration_run_id"), index=True, nullable=False
    )
    agent_key: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(64), default="pending", nullable=False, index=True)
    tool_names: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    result: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ApprovalRequestModel(Base):
    __tablename__ = "approval_requests"

    approval_request_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    orchestration_run_id: Mapped[str] = mapped_column(
        ForeignKey("orchestration_runs.orchestration_run_id"), index=True, nullable=False
    )
    step_id: Mapped[str] = mapped_column(ForeignKey("orchestration_steps.step_id"), index=True, nullable=False)
    tool_name: Mapped[str] = mapped_column(String(128), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), default="high", nullable=False)
    status: Mapped[str] = mapped_column(String(64), default="pending", nullable=False, index=True)
    payload: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)
    decision_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ToolCallLogModel(Base):
    __tablename__ = "tool_call_logs"

    tool_call_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    agent_run_id: Mapped[str] = mapped_column(ForeignKey("agent_runs.agent_run_id"), index=True, nullable=False)
    tool_name: Mapped[str] = mapped_column(String(128), nullable=False)
    arguments: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)
    result: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AuditLogModel(Base):
    __tablename__ = "audit_logs"

    audit_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    action: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    resource_type: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    resource_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    payload: Mapped[JsonDict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
