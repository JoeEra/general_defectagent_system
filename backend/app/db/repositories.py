from __future__ import annotations

import csv
import hashlib
import json
import os
import random
import re
import shlex
import signal
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import NotFoundError, ValidationError
from app.core.secrets import llm_secret_cipher
from app.db.models import (
    AgentRunModel,
    AgentSettingModel,
    AgentTaskModel,
    ApprovalRequestModel,
    AuditLogModel,
    DatasetValidationReportModel,
    DatasetVersionModel,
    GeneratedPlanModel,
    InferenceJobModel,
    InferenceResultModel,
    LLMProviderConfigModel,
    LLMUsageEventModel,
    MemoryItemModel,
    ModelAssetTaskModel,
    ModelVersionModel,
    OrchestrationRunModel,
    OrchestrationStepModel,
    ProjectModel,
    ReportJobModel,
    ReviewDecisionModel,
    ReviewTaskModel,
    ThresholdProfileModel,
    ToolCallLogModel,
    TrainingPlanModel,
    TrainingRunModel,
)
from app.db.base import utc_now
from app.ml.training_runtime import TrainingRuntime
from app.schemas.enums import (
    BusinessPriority,
    InferenceJobStatus,
    InspectionDecision,
    LatencyMode,
    MemoryType,
    ModelStage,
    ReviewStatus,
    RoutingDecision,
    TaskType,
    TrainingRunStatus,
    ReportJobStatus,
)
from app.schemas.agent import (
    AgentChatRequest,
    AgentManagementExportItem,
    AgentRun,
    AgentSetting,
    AgentRuntimeStatus,
    AgentSettingUpdate,
    AgentTask,
    AgentTaskRequest,
    AgentToolSpec,
    AgentToolBinding,
    ApprovalDecisionRequest,
    ApprovalRequest,
    OrchestrationRun,
    OrchestrationRunRequest,
    OrchestrationStep,
    OrchestratorDefinition,
    OrchestratorMember,
    AgentTraceSummary,
    LLMProviderConfig,
    LLMProviderConfigCreate,
    LLMProviderConfigUpdate,
    LLMProviderTestResult,
    ToolCallLog,
)
from app.schemas.common import AuditLog
from app.schemas.inference import (
    InferenceJob,
    InferenceJobCreate,
    InferenceResult,
    ThresholdProfile,
    ThresholdProfileCreate,
)
from app.schemas.model_registry import ModelImportRequest, ModelVersion
from app.schemas.memory import MemoryCreate, MemoryItem, MemorySearchHit, MemorySearchRequest
from app.schemas.dataset import (
    DatasetAugmentRequest,
    DatasetAugmentResult,
    DatasetConfigPlan,
    DatasetConfigPlanRequest,
    DatasetGenerationPlaceholder,
    DatasetProcessRequest,
    DatasetProcessResult,
    DatasetProfile,
    DatasetValidationReport,
    DatasetVersion,
    DatasetVersionCreate,
)
from app.schemas.project import Project, ProjectCreate
from app.schemas.report import ReportCreate, ReportJob
from app.schemas.review import ReviewDecision, ReviewDecisionCreate, ReviewTask
from app.schemas.training import (
    BigModelFineTunePlan,
    BigModelFineTuneRequest,
    EnvironmentCheckRequest,
    EnvironmentCheckResult,
    GeneratedPlan,
    ModelAssetTask,
    ModelAssetTaskCreate,
    RecommendedModel,
    TrainingPlan,
    TrainingPlanRequest,
    TrainingRun,
    TrainingRunCreate,
)
from app.services.llm_gateway import LLMCallConfig, llm_gateway
from app.services.routing_service import routing_service

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

AGENT_SETTING_DEFAULTS: dict[str, dict[str, str]] = {
    "training_intake_agent": {
        "display_name": "训练任务受理智能体",
        "description": "澄清训练目标、补齐项目上下文，并把任务交给训练编排链路。",
        "system_prompt": "你是训练任务受理智能体。请澄清工业质检训练目标、数据范围、资源约束和验收指标。",
    },
    "training_plan_agent": {
        "display_name": "训练方案生成智能体",
        "description": "根据数据集体检、任务类型和资源条件生成小模型训练方案。",
        "system_prompt": "你是训练方案生成智能体。请根据工业视觉质检数据、任务类型、显卡资源和验收指标，生成可执行的小模型训练方案。",
    },
    "small_model_training_agent": {
        "display_name": "模型训练智能体（小模型）",
        "description": "评估小模型训练环境、启动训练、解释训练失败原因和评估结果。",
        "system_prompt": "你是小模型训练智能体。请围绕训练环境、显存占用、训练参数、进度、准确率、召回率和失败恢复给出工程化建议。",
    },
    "model_evaluation_registry_agent": {
        "display_name": "评估与模型注册智能体",
        "description": "汇总训练指标，生成候选模型注册和阶段晋级建议。",
        "system_prompt": "你是模型评估与注册智能体。请基于评估指标、风险和验收标准给出模型注册与晋级建议。",
    },
    "inference_router_agent": {
        "display_name": "推理路由智能体",
        "description": "选择可用模型和阈值策略，创建批量推理和复审候选。",
        "system_prompt": "你是推理路由智能体。请根据模型阶段、阈值策略和风险选择可追溯的推理路径。",
    },
    "review_agent": {
        "display_name": "复审智能体",
        "description": "组织人工复审、处理复审结论，并保持审计可追溯。",
        "system_prompt": "你是复审智能体。请只依据证据提出复审建议，并将最终高风险决定交由人工确认。",
    },
    "dataset_config_agent": {
        "display_name": "数据集配置方案智能体",
        "description": "根据数据体检结果生成划分、分层、增强和生成模型接入方案。",
        "system_prompt": "你是数据集配置方案智能体。请根据任务类型、类别分布、样本规模和质量风险，生成可执行的数据划分、头中尾分层、数据增强和生成模型预留方案。",
    },
    "big_model_plan_agent": {
        "display_name": "大模型方案生成智能体",
        "description": "根据 GPU 资源和业务目标生成大模型下载、量化和微调方案。",
        "system_prompt": "你是大模型方案生成智能体。请根据显卡资源、目标任务和工业视觉质检场景，生成模型选择、下载、微调和评估方案。",
    },
    "model_pull_agent": {
        "display_name": "模型下载智能体",
        "description": "为大模型权重下载、镜像源、断点续传和目标路径生成命令。",
        "system_prompt": "你是模型下载智能体。根据方案生成可执行命令，只返回命令，不解释。必须使用正确的模型仓库命名空间和目标路径。",
    },
    "model_finetune_agent": {
        "display_name": "模型微调智能体",
        "description": "生成大模型微调命令、训练环境评估建议和恢复策略。",
        "system_prompt": "你是模型微调智能体。请根据模型、数据、显存和目标任务生成可执行微调命令、风险提示和评估指标。",
    },
    "vision_expert_agent": {
        "display_name": "视觉专家智能体",
        "description": "生成视觉专家复审意见、缺陷依据、混淆类别和判定准则。",
        "system_prompt": "你是工业视觉质检专家。请从视觉特征、工艺风险、混淆类别和复审证据角度给出评审结论。",
    },
    "report_agent": {
        "display_name": "报告智能体",
        "description": "根据项目事实、训练、推理、复审和记忆数据生成质量报告。",
        "system_prompt": "你是质量报告智能体。请基于事实数据生成结构清晰、结论先行、可追溯的质检报告。",
    },
    "review_reflection_agent": {
        "display_name": "复审反思智能体",
        "description": "根据人工复审纠错提炼错误原因、改进规则和经验记忆。",
        "system_prompt": "你是复审反思智能体。请根据原始预测、人工结论、图像证据和工艺上下文，提炼可复用的纠错经验。",
    },
    "experience_management_agent": {
        "display_name": "经验管理智能体",
        "description": "管理长期经验、检索规则、沉淀阈值和知识库内容。",
        "system_prompt": "你是经验管理智能体。请维护工业视觉质检长期记忆，输出可检索、可复用、可审计的经验规则。",
    },
}

AGENT_TOOL_REGISTRY: list[dict[str, Any]] = [
    {
        "name": "project.create",
        "display_name": "创建质检项目",
        "description": "创建工业视觉质检项目，作为数据集、训练、模型、推理和复审的上层业务容器。",
        "category": "project",
        "endpoint": "POST /api/v1/projects",
        "input_schema": {"name": "str", "task_type": "classification|detection|segmentation|anomaly_detection"},
        "output_schema": {"project_id": "str", "status": "created"},
        "risk_level": "low",
    },
    {
        "name": "dataset.validate",
        "display_name": "数据集体检",
        "description": "检查图片数量、类别分布、损坏文件、重复样本和 manifest，用于训练准入。",
        "category": "dataset",
        "endpoint": "POST /api/v1/datasets/{dataset_version_id}/validate",
        "input_schema": {"dataset_version_id": "str", "project_id": "str"},
        "output_schema": {"total_images": "int", "class_distribution": "object", "warnings": "list[str]"},
        "risk_level": "low",
        "mcp_ready": True,
    },
    {
        "name": "dataset.generate_config_plan",
        "display_name": "生成数据配置方案",
        "description": "调用数据集配置智能体生成划分、头中尾分层、增强和生成模型预留方案。",
        "category": "dataset",
        "endpoint": "POST /api/v1/datasets/{dataset_version_id}/config-plan",
        "input_schema": {"dataset_version_id": "str", "allow_rule_fallback": "bool"},
        "output_schema": {"split_strategy": "object", "augmentation_strategy": "object", "source": "str"},
        "risk_level": "medium",
        "mcp_ready": True,
    },
    {
        "name": "training.generate_small_model_plan",
        "display_name": "生成小模型训练方案",
        "description": "调用训练方案生成智能体，根据数据体检和资源条件输出小模型训练计划。",
        "category": "training",
        "endpoint": "POST /api/v1/training/plans",
        "input_schema": {"project_id": "str", "dataset_version_id": "str", "resource_profile": "object"},
        "output_schema": {"recommended_models": "list", "hyperparameters": "object", "source": "str"},
        "risk_level": "medium",
        "mcp_ready": True,
    },
    {
        "name": "training.start_small_model_run",
        "display_name": "启动小模型训练",
        "description": "启动小模型训练任务，可能占用 GPU/CPU 资源，支持取消和删除。",
        "category": "training",
        "endpoint": "POST /api/v1/training/runs",
        "input_schema": {"training_plan": "object", "dry_run": "bool"},
        "output_schema": {"training_run_id": "str", "status": "str", "progress": "float"},
        "requires_human_confirmation": True,
        "starts_long_running_task": True,
        "risk_level": "high",
    },
    {
        "name": "model.download_foundation_model",
        "display_name": "下载基础大模型",
        "description": "创建大模型下载任务，支持本地模型库检测、镜像探测、断点续传和目标目录校验。",
        "category": "model_asset",
        "endpoint": "POST /api/v1/training/model-tasks",
        "input_schema": {"task_type": "download", "plan": "object"},
        "output_schema": {"task_id": "str", "status": "str", "target_dir": "str"},
        "requires_human_confirmation": True,
        "starts_long_running_task": True,
        "risk_level": "high",
    },
    {
        "name": "model.prepare_finetune_package",
        "display_name": "生成大模型微调实验包",
        "description": "导出 VLM SFT 数据、README 和可审阅脚本；真实微调作为高级实验入口保留。",
        "category": "model_asset",
        "endpoint": "POST /api/v1/training/prepare-finetune-package",
        "input_schema": {"project_id": "str", "plan": "object"},
        "output_schema": {"package_dir": "str", "dataset_path": "str", "sample_count": "int"},
        "risk_level": "medium",
    },
    {
        "name": "inference.create_job",
        "display_name": "创建批量推理任务",
        "description": "使用已注册模型对上传图片进行批量推理，并按阈值策略生成结果和复审候选。",
        "category": "inference",
        "endpoint": "POST /api/v1/inference/jobs",
        "input_schema": {"project_id": "str", "model_version_id": "str", "images": "list"},
        "output_schema": {"inference_job_id": "str", "status": "str", "total": "int"},
        "starts_long_running_task": True,
        "risk_level": "medium",
        "mcp_ready": True,
    },
    {
        "name": "review.decide_task",
        "display_name": "提交复审结论",
        "description": "人工复审推理结果，修正最终标签和决策，并触发经验沉淀。",
        "category": "review",
        "endpoint": "POST /api/v1/review/tasks/{review_task_id}/decision",
        "input_schema": {"review_task_id": "str", "final_label": "str", "comment": "str"},
        "output_schema": {"review_decision_id": "str", "status": "resolved"},
        "requires_human_confirmation": True,
        "risk_level": "high",
    },
    {
        "name": "memory.search",
        "display_name": "检索经验记忆",
        "description": "检索项目长期经验、规则、失败案例和阈值记忆，用于复审解释与报告。",
        "category": "memory",
        "endpoint": "POST /api/v1/memory/search",
        "input_schema": {"project_id": "str", "query_text": "str"},
        "output_schema": {"hits": "list"},
        "risk_level": "low",
        "mcp_ready": True,
    },
    {
        "name": "report.generate",
        "display_name": "生成事实报告",
        "description": "调用报告智能体基于推理、复审、模型和记忆事实生成可追溯报告。",
        "category": "report",
        "endpoint": "POST /api/v1/reports",
        "input_schema": {"project_id": "str", "report_type": "str", "allow_rule_fallback": "bool"},
        "output_schema": {"report_job_id": "str", "artifact_uri": "str"},
        "risk_level": "medium",
        "mcp_ready": True,
    },
    {
        "name": "model.evaluate_and_register",
        "display_name": "评估并注册候选模型",
        "description": "汇总训练指标并将符合条件的模型注册为候选版本；模型阶段变更须审批。",
        "category": "model_registry",
        "endpoint": "POST /api/v1/models/import",
        "input_schema": {"project_id": "str", "training_run_id": "str"},
        "output_schema": {"model_version_id": "str", "stage": "candidate"},
        "requires_human_confirmation": True,
        "risk_level": "high",
    },
    {
        "name": "inference.inspect_results",
        "display_name": "读取识别结果与风险队列",
        "description": "读取批量推理结果、风险分数和待复审队列，用于视觉专家分析和报告。",
        "category": "inference",
        "endpoint": "GET /api/v1/inference/jobs/{inference_job_id}/results",
        "input_schema": {"inference_job_id": "str"},
        "output_schema": {"results": "list", "review_candidates": "int"},
        "risk_level": "low",
        "mcp_ready": True,
    },
]


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


def _enum_value(value: Any) -> Any:
    return getattr(value, "value", value)


class AuditRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def record(
        self,
        *,
        action: str,
        resource_type: str,
        resource_id: str,
        payload: dict[str, Any] | None = None,
    ) -> AuditLogModel:
        event = AuditLogModel(
            audit_id=new_id("audit"),
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            payload=payload or {},
        )
        self.session.add(event)
        return event

    def list(self) -> list[AuditLog]:
        stmt = select(AuditLogModel).order_by(AuditLogModel.created_at.desc())
        return [
            AuditLog(
                audit_id=row.audit_id,
                action=row.action,
                resource_type=row.resource_type,
                resource_id=row.resource_id,
                payload=row.payload,
                created_at=row.created_at,
            )
            for row in self.session.scalars(stmt).all()
        ]


class ProjectRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditRepository(session)

    def create(self, request: ProjectCreate) -> Project:
        name = request.name.strip()
        if not name:
            raise ValidationError("项目名称不能为空。")
        existing = self.session.scalar(
            select(ProjectModel).where(func.lower(ProjectModel.name) == name.lower())
        )
        if existing:
            raise ValidationError(f"项目名称已存在: {name}")
        model = ProjectModel(
            project_id=new_id("proj"),
            name=name,
            task_type=request.task_type.value,
            industry=request.industry,
            object_type=request.object_type,
            labels=request.labels,
            description=request.description,
        )
        self.session.add(model)
        self.audit.record(
            action="create_project",
            resource_type="project",
            resource_id=model.project_id,
            payload=request.model_dump(mode="json"),
        )
        self.session.commit()
        self.session.refresh(model)
        return self._to_schema(model)

    def delete(self, project_id: str) -> dict[str, Any]:
        model = self.session.get(ProjectModel, project_id)
        if not model:
            raise NotFoundError("Project", project_id)

        datasets = self.session.scalars(
            select(DatasetVersionModel).where(DatasetVersionModel.project_id == project_id)
        ).all()
        dataset_paths: list[Path] = []
        dataset_ids = [dataset.dataset_version_id for dataset in datasets]
        for dataset in datasets:
            dataset_paths.extend(DatasetRepository(self.session)._dataset_cache_paths(dataset.dataset_version_id, Path(dataset.source_uri)))
        asset_paths = [
            Path(row[0])
            for row in self.session.execute(
                select(ModelAssetTaskModel.target_dir).where(ModelAssetTaskModel.project_id == project_id)
            ).all()
            if row[0]
        ]
        asset_process_ids = [
            row[0]
            for row in self.session.execute(
                select(ModelAssetTaskModel.process_id).where(ModelAssetTaskModel.project_id == project_id)
            ).all()
            if row[0]
        ]

        job_ids = [
            row[0]
            for row in self.session.execute(
                select(InferenceJobModel.inference_job_id).where(InferenceJobModel.project_id == project_id)
            ).all()
        ]
        result_ids = [
            row[0]
            for row in self.session.execute(
                select(InferenceResultModel.inference_result_id).where(InferenceResultModel.inference_job_id.in_(job_ids))
            ).all()
        ] if job_ids else []
        task_ids = [
            row[0]
            for row in self.session.execute(
                select(ReviewTaskModel.review_task_id).where(ReviewTaskModel.project_id == project_id)
            ).all()
        ]
        run_ids = [
            row[0]
            for row in self.session.execute(
                select(AgentRunModel.agent_run_id).where(AgentRunModel.project_id == project_id)
            ).all()
        ]

        if task_ids:
            self.session.query(ReviewDecisionModel).filter(ReviewDecisionModel.review_task_id.in_(task_ids)).delete(synchronize_session=False)
        for process_id in asset_process_ids:
            ModelAssetTaskRepository(self.session)._terminate_process(process_id)
        self.session.query(ReviewTaskModel).filter(ReviewTaskModel.project_id == project_id).delete(synchronize_session=False)
        if result_ids:
            self.session.query(InferenceResultModel).filter(InferenceResultModel.inference_result_id.in_(result_ids)).delete(synchronize_session=False)
        self.session.query(InferenceJobModel).filter(InferenceJobModel.project_id == project_id).delete(synchronize_session=False)
        self.session.query(ModelAssetTaskModel).filter(ModelAssetTaskModel.project_id == project_id).delete(synchronize_session=False)
        self.session.query(GeneratedPlanModel).filter(GeneratedPlanModel.project_id == project_id).delete(synchronize_session=False)
        self.session.query(TrainingRunModel).filter(TrainingRunModel.project_id == project_id).delete(synchronize_session=False)
        self.session.query(TrainingPlanModel).filter(TrainingPlanModel.project_id == project_id).delete(synchronize_session=False)
        self.session.query(ModelVersionModel).filter(ModelVersionModel.project_id == project_id).delete(synchronize_session=False)
        self.session.query(ThresholdProfileModel).filter(ThresholdProfileModel.project_id == project_id).delete(synchronize_session=False)
        self.session.query(MemoryItemModel).filter(MemoryItemModel.project_id == project_id).delete(synchronize_session=False)
        self.session.query(ReportJobModel).filter(ReportJobModel.project_id == project_id).delete(synchronize_session=False)
        if run_ids:
            self.session.query(ToolCallLogModel).filter(ToolCallLogModel.agent_run_id.in_(run_ids)).delete(synchronize_session=False)
        self.session.query(AgentTaskModel).filter(AgentTaskModel.project_id == project_id).delete(synchronize_session=False)
        self.session.query(AgentRunModel).filter(AgentRunModel.project_id == project_id).delete(synchronize_session=False)
        if dataset_ids:
            self.session.query(DatasetValidationReportModel).filter(
                DatasetValidationReportModel.dataset_version_id.in_(dataset_ids)
            ).delete(synchronize_session=False)
        self.session.query(DatasetVersionModel).filter(DatasetVersionModel.project_id == project_id).delete(synchronize_session=False)
        self.session.delete(model)
        self.audit.record(
            action="delete_project",
            resource_type="project",
            resource_id=project_id,
            payload={"dataset_ids": dataset_ids},
        )
        self.session.commit()

        upload_root = settings.data_dir / "uploaded_datasets" / project_id
        inference_upload_root = settings.data_dir / "inference_uploads" / project_id
        paths_to_remove = [upload_root, inference_upload_root, *dataset_paths, *asset_paths]
        removed_paths: list[str] = []
        for path in paths_to_remove:
            resolved = path.resolve()
            if not resolved.is_relative_to(settings.data_dir.resolve()):
                continue
            if DatasetRepository(self.session)._remove_path(resolved):
                removed_paths.append(str(path))
        return {"project_id": project_id, "dataset_count": len(dataset_ids), "removed_paths": removed_paths}

    def list(self) -> list[Project]:
        rows = self.session.scalars(select(ProjectModel).order_by(ProjectModel.created_at.desc())).all()
        return [self._to_schema(row) for row in rows]

    def get(self, project_id: str) -> Project:
        model = self.session.get(ProjectModel, project_id)
        if not model:
            raise NotFoundError("Project", project_id)
        return self._to_schema(model)

    def _to_schema(self, model: ProjectModel) -> Project:
        return Project(
            project_id=model.project_id,
            name=model.name,
            task_type=model.task_type,
            industry=model.industry,
            object_type=model.object_type,
            labels=model.labels,
            description=model.description,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )


class DatasetRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditRepository(session)

    def create(self, request: DatasetVersionCreate) -> DatasetVersion:
        if not self.session.get(ProjectModel, request.project_id):
            raise NotFoundError("Project", request.project_id)
        if request.label_mode not in {"directory_name", "label_code"}:
            raise ValidationError("标签目录命名方式只能是 directory_name 或 label_code。")
        model = DatasetVersionModel(
            dataset_version_id=new_id("ds"),
            project_id=request.project_id,
            name=request.name,
            source_uri=request.source_uri,
            task_type=request.task_type.value,
            labels=request.labels,
            label_mode=request.label_mode,
            label_map=[item.model_dump(mode="json") for item in request.label_map],
            status="validating_dataset",
        )
        self.session.add(model)
        self.session.flush()
        report, blocking_errors = self._build_validation_report(model)
        if blocking_errors:
            self.session.rollback()
            raise ValidationError("数据集未通过准入检查：" + "；".join(blocking_errors))
        if model.label_mode == "directory_name":
            label_map = self._auto_label_map(report.class_distribution)
        else:
            label_map = self._normalize_label_map(model.labels, model.label_map)
            if not label_map:
                label_map = self._direct_label_map(report.class_distribution)
        model.label_map = label_map
        model.labels = [item["code"] for item in label_map]
        model.status = "validated"
        self._save_validation_report(report)
        self.audit.record(
            action="create_dataset_version",
            resource_type="dataset_version",
            resource_id=model.dataset_version_id,
            payload={**request.model_dump(mode="json"), "validation_report": report.model_dump(mode="json")},
        )
        self.session.commit()
        self.session.refresh(model)
        return self._to_schema(model)

    def list(self, project_id: str | None = None) -> list[DatasetVersion]:
        stmt = select(DatasetVersionModel).order_by(DatasetVersionModel.created_at.desc())
        if project_id:
            stmt = stmt.where(DatasetVersionModel.project_id == project_id)
        return [self._to_schema(row) for row in self.session.scalars(stmt).all()]

    def get(self, dataset_version_id: str) -> DatasetVersion:
        model = self.session.get(DatasetVersionModel, dataset_version_id)
        if not model:
            raise NotFoundError("DatasetVersion", dataset_version_id)
        return self._to_schema(model)

    def delete(self, dataset_version_id: str) -> dict[str, Any]:
        model = self.session.get(DatasetVersionModel, dataset_version_id)
        if not model:
            raise NotFoundError("DatasetVersion", dataset_version_id)
        dependent_plans = self.session.scalar(
            select(func.count()).select_from(TrainingPlanModel).where(TrainingPlanModel.dataset_version_id == dataset_version_id)
        )
        dependent_runs = self.session.scalar(
            select(func.count()).select_from(TrainingRunModel).where(TrainingRunModel.dataset_version_id == dataset_version_id)
        )
        if dependent_plans or dependent_runs:
            raise ValidationError("该数据集已关联训练方案或训练任务，不能直接删除。")

        source_path = Path(model.source_uri)
        paths_to_remove = self._dataset_cache_paths(dataset_version_id, source_path)
        self.session.query(DatasetValidationReportModel).filter(
            DatasetValidationReportModel.dataset_version_id == dataset_version_id
        ).delete(synchronize_session=False)
        self.session.delete(model)
        self.audit.record(
            action="delete_dataset_version",
            resource_type="dataset_version",
            resource_id=dataset_version_id,
            payload={"removed_paths": [str(path) for path in paths_to_remove]},
        )
        self.session.commit()
        removed_paths: list[str] = []
        for path in paths_to_remove:
            if self._remove_path(path):
                removed_paths.append(str(path))
        return {"dataset_version_id": dataset_version_id, "removed_paths": removed_paths}

    def update_label_map(self, dataset_version_id: str, label_map: list[dict[str, str]]) -> DatasetVersion:
        model = self.session.get(DatasetVersionModel, dataset_version_id)
        if not model:
            raise NotFoundError("DatasetVersion", dataset_version_id)
        normalized = self._normalize_label_map([], label_map)
        if not normalized:
            report, _ = self._build_validation_report(model)
            normalized = self._direct_label_map(report.class_distribution)
        model.label_map = normalized
        model.labels = [item["code"] for item in normalized]
        self.audit.record(
            action="update_dataset_label_map",
            resource_type="dataset_version",
            resource_id=dataset_version_id,
            payload={"label_map": normalized},
        )
        self.session.commit()
        self.session.refresh(model)
        return self._to_schema(model)

    def validate(self, dataset_version_id: str) -> DatasetValidationReport:
        model = self.session.get(DatasetVersionModel, dataset_version_id)
        if not model:
            raise NotFoundError("DatasetVersion", dataset_version_id)
        report, blocking_errors = self._build_validation_report(model)
        model.status = "validated" if not blocking_errors else "invalid"
        self._save_validation_report(report)
        self.audit.record(
            action="validate_dataset",
            resource_type="dataset_version",
            resource_id=dataset_version_id,
            payload={**report.model_dump(mode="json"), "blocking_errors": blocking_errors},
        )
        self.session.commit()
        return report

    def profile(self, dataset_version_id: str) -> DatasetProfile:
        report = self.validate(dataset_version_id)
        dataset = self.get(dataset_version_id)
        return DatasetProfile(
            dataset_version_id=dataset_version_id,
            task_type=dataset.task_type,
            dataset_size=report.total_images,
            num_classes=len(report.class_distribution),
            class_distribution=report.class_distribution,
            defect_size_distribution={"unknown": report.total_images},
            has_masks=bool(report.image_size_distribution.get("has_masks")),
            has_only_good_samples=set(report.class_distribution) <= {"good", "OK", "ok", "normal", "正常"},
            metadata={
                "label_mode": dataset.label_mode,
                "label_map": [item.model_dump(mode="json") for item in dataset.label_map],
            },
        )

    def recommend_config_plan(self, request: DatasetConfigPlanRequest) -> DatasetConfigPlan:
        model = self.session.get(DatasetVersionModel, request.dataset_version_id)
        if not model:
            raise NotFoundError("DatasetVersion", request.dataset_version_id)
        if model.project_id != request.project_id:
            raise ValidationError("数据集不属于当前项目。")
        profile = self.profile(request.dataset_version_id)
        fallback = self._rule_dataset_config_plan(request, profile)
        prompt = json.dumps(
            {
                "task": (
                    "请根据数据集画像生成可执行、可解释的数据集配置方案。"
                    "只返回 JSON，不要 Markdown。不要输出私有或冗长的内部思维链；"
                    "请用 analysis_steps 输出可供用户审计的观察、判断和结论摘要。"
                ),
                "schema": {
                    "status": "ready",
                    "confidence": 0.0,
                    "decision_summary": "一句话说明推荐方案和最主要原因",
                    "evidence": ["直接来自数据集画像的客观依据"],
                    "analysis_steps": [
                        {
                            "stage": "structure|quality|distribution|split|augmentation|decision",
                            "title": "阶段名称",
                            "status": "completed|warning",
                            "observation": "观察到的客观事实",
                            "conclusion": "基于事实得到的配置结论",
                        }
                    ],
                    "split_strategy": {"train_ratio": 0.7, "val_ratio": 0.2, "holdout_ratio": 0.1, "notes": []},
                    "tier_strategy": {"head_ratio": 0.7, "middle_ratio": 0.2, "tail_ratio": 0.1, "usage": {}},
                    "augmentation_strategy": {"enabled": True, "methods": [], "limits": {}, "risks": []},
                    "generation_model_placeholder": {"enabled": False, "stage": "reserved", "requirements": []},
                    "warnings": [],
                },
                "constraints": [
                    "必须依次检查数据结构、完整性、类别分布、数据划分、增强风险并形成最终决策。",
                    "analysis_steps 必须包含 4 至 6 项，每项只记录可验证的观察和简洁结论，不得编造输入中不存在的信息。",
                    "evidence 必须来自 dataset_profile 或 request；confidence 必须为 0 到 1。",
                    "如果证据不足，降低 confidence，并在 warnings 中指出需要用户确认的问题。",
                    "禁止同源图片、重复图片、连续帧或增强版本跨训练集、验证集和保留集泄漏。",
                    "必须根据类别分布、样本数量和任务类型决定 train/val/holdout 划分。",
                    "必须说明头部、中部、尾部类别如何使用，尾部类别是否暂缓进入主训练。",
                    "augmentation_strategy 必须说明增强方式、数量限制和风险。",
                    "generation_model_placeholder 只做预留方案，不启动真实生成。",
                ],
                "request": request.model_dump(mode="json"),
                "dataset_profile": profile.model_dump(mode="json"),
            },
            ensure_ascii=False,
            indent=2,
        )
        try:
            text, provider, _ = LLMProviderConfigRepository(self.session).call(
                prompt=prompt,
                system_prompt=AgentSettingRepository(self.session).prompt(
                    "dataset_config_agent",
                    (
                        "你是工业视觉数据集配置智能体。你的职责是根据目录结构、标注统计、类别分布和项目目标，"
                        "生成安全、可执行、可解释的配置方案。不得假设不存在的数据；重要结论必须关联输入证据；"
                        "优先防止训练/验证数据泄漏；数据不足、类别失衡、标注缺失或重复风险必须明确提示。"
                        "固定规则只能在用户确认后使用，且来源必须标记为 local-rule。"
                        "必须输出严格 JSON。不要输出私有完整思维链，只输出供审计的阶段、观察和结论摘要。"
                    ),
                ),
                task_type="dataset_config_agent:structured",
                project_id=request.project_id,
                preferred_provider="deepseek",
                agent_key="dataset_config_agent",
                allow_fallback=False,
            )
            payload = self._extract_json_payload(text)
            if not payload:
                if not request.allow_rule_fallback:
                    raise ValidationError("数据集配置方案智能体未返回可解析 JSON，请检查智能体 API 或提示词配置。")
                plan = fallback
            else:
                required_fields = [
                    "decision_summary",
                    "evidence",
                    "analysis_steps",
                    "split_strategy",
                    "tier_strategy",
                    "augmentation_strategy",
                    "generation_model_placeholder",
                    "warnings",
                ]
                missing = [field for field in required_fields if payload.get(field) in (None, "", [], {})]
                if missing:
                    if not request.allow_rule_fallback:
                        raise ValidationError(f"数据集配置方案智能体返回字段不完整：{', '.join(missing)}")
                    plan = fallback
                else:
                    plan = DatasetConfigPlan(
                        dataset_version_id=request.dataset_version_id,
                        project_id=request.project_id,
                        status=str(payload.get("status") or "ready"),
                        confidence=max(0.0, min(1.0, float(payload.get("confidence") or 0.0))),
                        decision_summary=str(payload["decision_summary"]),
                        evidence=[str(item) for item in payload["evidence"]],
                        analysis_steps=payload["analysis_steps"],
                        split_strategy=payload["split_strategy"],
                        tier_strategy=payload["tier_strategy"],
                        augmentation_strategy=payload["augmentation_strategy"],
                        generation_model_placeholder=payload["generation_model_placeholder"],
                        warnings=[str(item) for item in payload["warnings"]],
                        source=f"{provider.provider}/{provider.model_name}" if provider else "local-rule",
                    )
        except Exception as exc:
            if not request.allow_rule_fallback:
                raise ValidationError(f"数据集配置方案智能体未响应：{exc}") from exc
            plan = fallback
        GeneratedPlanRepository(self.session).record(
            project_id=request.project_id,
            plan_type="dataset_config",
            title="数据集配置方案",
            summary=f"数据集 {model.name} 的划分、分层、增强和生成模型预留方案。",
            payload=plan.model_dump(mode="json"),
            source=plan.source,
        )
        self.session.commit()
        return plan

    def process_dataset(self, dataset_version_id: str, request: DatasetProcessRequest) -> DatasetProcessResult:
        model = self.session.get(DatasetVersionModel, dataset_version_id)
        if not model:
            raise NotFoundError("DatasetVersion", dataset_version_id)
        if model.project_id != request.project_id:
            raise ValidationError("数据集不属于当前项目。")
        root = self._resolve_dataset_root(dataset_version_id, Path(model.source_uri))
        if model.task_type != TaskType.classification.value:
            return self._process_generic_vision_dataset(dataset_version_id, root, request, model.task_type)
        output_root = settings.data_dir / "processed_datasets" / dataset_version_id / f"split_{int(time.time())}"
        if output_root.exists():
            shutil.rmtree(output_root)
        output_root.mkdir(parents=True, exist_ok=True)
        rng = random.Random(request.seed)
        train_ratio = max(0.05, min(0.9, request.train_ratio))
        val_ratio = max(0.05, min(0.8, request.val_ratio))
        if train_ratio + val_ratio >= 0.98:
            val_ratio = max(0.05, 0.98 - train_ratio)
        head_ratio = max(0.05, min(0.9, request.head_ratio))
        middle_ratio = max(0.05, min(0.9, request.middle_ratio))
        if head_ratio + middle_ratio >= 0.98:
            middle_ratio = max(0.05, 0.98 - head_ratio)

        rows: list[dict[str, str]] = []
        counts = {"train": 0, "val": 0, "holdout": 0, "head": 0, "middle": 0, "tail": 0}
        logs = [
            f"开始处理数据集：train={train_ratio:.0%}, val={val_ratio:.0%}, holdout={1 - train_ratio - val_ratio:.0%}。",
            f"头/中/尾数据比例：head={head_ratio:.0%}, middle={middle_ratio:.0%}, tail={1 - head_ratio - middle_ratio:.0%}。",
        ]
        for class_dir in sorted([path for path in root.iterdir() if path.is_dir()]):
            images = sorted([path for path in class_dir.rglob("*") if path.suffix.lower() in IMAGE_SUFFIXES])
            if not images:
                continue
            rng.shuffle(images)
            total = len(images)
            train_end = min(total, max(1, int(round(total * train_ratio))))
            val_end = min(total, train_end + max(1 if total >= 3 else 0, int(round(total * val_ratio))))
            head_end = min(total, max(1, int(round(total * head_ratio))))
            middle_end = min(total, head_end + max(1 if total >= 3 else 0, int(round(total * middle_ratio))))
            for index, image in enumerate(images):
                split = "train" if index < train_end else ("val" if index < val_end else "holdout")
                tier = "head" if index < head_end else ("middle" if index < middle_end else "tail")
                target = output_root / split / tier / class_dir.name / image.name
                self._copy_or_link(image, target)
                counts[split] += 1
                counts[tier] += 1
                rows.append(
                    {
                        "source_path": str(image),
                        "target_path": str(target),
                        "label": class_dir.name,
                        "split": split,
                        "tier": tier,
                    }
                )
        if not rows:
            raise ValidationError("未找到可处理的分类图片。")
        manifest_path = output_root / "dataset_process_manifest.csv"
        with manifest_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["source_path", "target_path", "label", "split", "tier"])
            writer.writeheader()
            writer.writerows(rows)
        logs.append(f"数据处理完成：train={counts['train']}, val={counts['val']}, holdout={counts['holdout']}，manifest={manifest_path}。")
        return DatasetProcessResult(
            dataset_version_id=dataset_version_id,
            output_dir=str(output_root),
            train_count=counts["train"],
            val_count=counts["val"],
            holdout_count=counts["holdout"],
            head_count=counts["head"],
            middle_count=counts["middle"],
            tail_count=counts["tail"],
            manifest_uri=str(manifest_path),
            logs=logs,
        )

    def _process_generic_vision_dataset(
        self,
        dataset_version_id: str,
        root: Path,
        request: DatasetProcessRequest,
        task_type: str,
    ) -> DatasetProcessResult:
        output_root = settings.data_dir / "processed_datasets" / dataset_version_id / f"split_{int(time.time())}"
        if output_root.exists():
            shutil.rmtree(output_root)
        output_root.mkdir(parents=True, exist_ok=True)
        rng = random.Random(request.seed)
        images_root = root / "images" if (root / "images").exists() else root
        labels_root = root / "labels"
        masks_root = root / "masks"
        images = sorted([path for path in images_root.rglob("*") if path.suffix.lower() in IMAGE_SUFFIXES])
        if not images:
            raise ValidationError("未找到可划分的图片。")
        rng.shuffle(images)
        train_ratio = max(0.05, min(0.9, request.train_ratio))
        val_ratio = max(0.05, min(0.8, request.val_ratio))
        if train_ratio + val_ratio >= 0.98:
            val_ratio = max(0.05, 0.98 - train_ratio)
        head_ratio = max(0.05, min(0.9, request.head_ratio))
        middle_ratio = max(0.05, min(0.9, request.middle_ratio))
        if head_ratio + middle_ratio >= 0.98:
            middle_ratio = max(0.05, 0.98 - head_ratio)
        total = len(images)
        train_end = min(total, max(1, int(round(total * train_ratio))))
        val_end = min(total, train_end + max(1 if total >= 3 else 0, int(round(total * val_ratio))))
        head_end = min(total, max(1, int(round(total * head_ratio))))
        middle_end = min(total, head_end + max(1 if total >= 3 else 0, int(round(total * middle_ratio))))
        counts = {"train": 0, "val": 0, "holdout": 0, "head": 0, "middle": 0, "tail": 0}
        rows: list[dict[str, str]] = []
        copied_annotations = 0
        for index, image in enumerate(images):
            split = "train" if index < train_end else ("val" if index < val_end else "holdout")
            tier = "head" if index < head_end else ("middle" if index < middle_end else "tail")
            try:
                relative_image = image.relative_to(images_root)
            except ValueError:
                relative_image = Path(image.name)
            image_target = output_root / split / tier / "images" / relative_image
            self._copy_or_link(image, image_target)
            annotation_targets = []
            for annotation_root, folder in [(labels_root, "labels"), (masks_root, "masks")]:
                if not annotation_root.exists():
                    continue
                for annotation in annotation_root.rglob(f"{image.stem}.*"):
                    try:
                        relative_annotation = annotation.relative_to(annotation_root)
                    except ValueError:
                        relative_annotation = Path(annotation.name)
                    target = output_root / split / tier / folder / relative_annotation
                    self._copy_or_link(annotation, target)
                    annotation_targets.append(str(target))
                    copied_annotations += 1
            counts[split] += 1
            counts[tier] += 1
            rows.append(
                {
                    "source_path": str(image),
                    "target_path": str(image_target),
                    "label": "",
                    "split": split,
                    "tier": tier,
                    "annotations": "|".join(annotation_targets),
                }
            )
        manifest_path = output_root / "dataset_process_manifest.csv"
        with manifest_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["source_path", "target_path", "label", "split", "tier", "annotations"])
            writer.writeheader()
            writer.writerows(rows)
        return DatasetProcessResult(
            dataset_version_id=dataset_version_id,
            output_dir=str(output_root),
            train_count=counts["train"],
            val_count=counts["val"],
            holdout_count=counts["holdout"],
            head_count=counts["head"],
            middle_count=counts["middle"],
            tail_count=counts["tail"],
            manifest_uri=str(manifest_path),
            logs=[
                f"{task_type} 数据划分完成：train={counts['train']}, val={counts['val']}, holdout={counts['holdout']}。",
                f"已尽量同步复制同名 labels/masks 标注文件 {copied_annotations} 个。增强未执行几何变换，避免标注错位。",
            ],
        )

    def augment_dataset(self, dataset_version_id: str, request: DatasetAugmentRequest) -> DatasetAugmentResult:
        model = self.session.get(DatasetVersionModel, dataset_version_id)
        if not model:
            raise NotFoundError("DatasetVersion", dataset_version_id)
        if model.project_id != request.project_id:
            raise ValidationError("数据集不属于当前项目。")
        if model.task_type != TaskType.classification.value:
            raise ValidationError("当前可执行增强先支持缺陷分类图片；检测/分割增强需要同步变换 bbox/mask，后续单独接入。")
        try:
            from PIL import Image, ImageEnhance, ImageOps
        except ImportError as exc:
            raise ValidationError("数据增强需要安装 Pillow：python -m pip install pillow") from exc

        root = self._resolve_dataset_root(dataset_version_id, Path(model.source_uri))
        output_root = settings.data_dir / "augmented_datasets" / dataset_version_id / f"aug_{int(time.time())}"
        output_root.mkdir(parents=True, exist_ok=True)
        rng = random.Random(request.seed)
        rows: list[dict[str, str]] = []
        generated = 0
        methods = ["flip", "brightness"] if request.mode != "light" else ["brightness"]
        for class_dir in sorted([path for path in root.iterdir() if path.is_dir()]):
            images = sorted([path for path in class_dir.rglob("*") if path.suffix.lower() in IMAGE_SUFFIXES])
            rng.shuffle(images)
            for image in images[: max(0, request.max_per_class)]:
                try:
                    with Image.open(image) as src:
                        base = src.convert("RGB")
                        variants = []
                        if "flip" in methods:
                            variants.append(("flip", ImageOps.mirror(base)))
                        if "brightness" in methods:
                            variants.append(("brightness", ImageEnhance.Brightness(base).enhance(0.8 + rng.random() * 0.5)))
                        for method, augmented in variants:
                            target = output_root / class_dir.name / f"{image.stem}_{method}{image.suffix or '.jpg'}"
                            target.parent.mkdir(parents=True, exist_ok=True)
                            augmented.save(target)
                            generated += 1
                            rows.append({"source_path": str(image), "target_path": str(target), "label": class_dir.name, "method": method})
                except Exception:
                    continue
        manifest_path = output_root / "augmentation_manifest.csv"
        with manifest_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["source_path", "target_path", "label", "method"])
            writer.writeheader()
            writer.writerows(rows)
        return DatasetAugmentResult(
            dataset_version_id=dataset_version_id,
            output_dir=str(output_root),
            generated_count=generated,
            manifest_uri=str(manifest_path),
            logs=[
                f"增强完成：mode={request.mode}, max_per_class={request.max_per_class}, generated={generated}。",
                "增强数据不会自动并入训练集，请确认质量后再作为新数据集上传或后续接入合并流程。",
            ],
        )

    def generation_placeholder(self, dataset_version_id: str) -> DatasetGenerationPlaceholder:
        if not self.session.get(DatasetVersionModel, dataset_version_id):
            raise NotFoundError("DatasetVersion", dataset_version_id)
        return DatasetGenerationPlaceholder(
            dataset_version_id=dataset_version_id,
            message="生成模型扩增入口已预留：后续可接入扩散模型、缺陷纹理生成或少样本类别补全，目前仅展示方案和所需输入。",
            suggested_inputs=["目标缺陷类别", "合格底图或背景图", "缺陷纹理参考", "人工复审规则", "生成样本验收阈值"],
        )

    def _rule_dataset_config_plan(self, request: DatasetConfigPlanRequest, profile: DatasetProfile) -> DatasetConfigPlan:
        counts = list(profile.class_distribution.values())
        imbalance = bool(counts and min(counts) > 0 and max(counts) / min(counts) >= 5)
        warnings = []
        if profile.dataset_size < 100:
            warnings.append("样本量偏少，建议先补充数据或使用轻量增强。")
        if imbalance:
            warnings.append("类别分布不均衡，尾部类别建议暂不直接投入主训练，可先增强或复审补样。")
        return DatasetConfigPlan(
            dataset_version_id=request.dataset_version_id,
            project_id=request.project_id,
            status="ready",
            confidence=0.72 if profile.dataset_size >= 100 else 0.58,
            decision_summary=(
                "数据集存在明显类别失衡，建议分层划分并优先补充尾部类别。"
                if imbalance
                else "数据结构可用于常规分层划分，建议保留独立验证集和保留集。"
            ),
            evidence=[
                f"任务类型为 {profile.task_type.value}。",
                f"共识别 {profile.dataset_size} 个样本、{profile.num_classes} 个类别。",
                *(
                    [f"类别最大/最小样本比达到 {max(counts) / min(counts):.1f}。"]
                    if imbalance and counts and min(counts) > 0
                    else ["类别分布未达到 5 倍严重失衡阈值。"]
                ),
            ],
            analysis_steps=[
                {
                    "stage": "structure",
                    "title": "识别数据结构",
                    "status": "completed",
                    "observation": f"数据集登记为 {profile.task_type.value}，包含 {profile.dataset_size} 个样本。",
                    "conclusion": "按当前任务类型生成对应的数据划分与增强约束。",
                },
                {
                    "stage": "quality",
                    "title": "检查数据规模",
                    "status": "warning" if profile.dataset_size < 100 else "completed",
                    "observation": f"当前样本量为 {profile.dataset_size}。",
                    "conclusion": "样本偏少，需补样或谨慎增强。" if profile.dataset_size < 100 else "样本量可进入常规划分流程。",
                },
                {
                    "stage": "distribution",
                    "title": "分析类别分布",
                    "status": "warning" if imbalance else "completed",
                    "observation": "类别最大/最小样本比超过 5。" if imbalance else "未检测到严重类别失衡。",
                    "conclusion": "尾部类别优先复核、补样或受控增强。" if imbalance else "可按类别执行分层随机划分。",
                },
                {
                    "stage": "split",
                    "title": "制定划分策略",
                    "status": "completed",
                    "observation": "训练、验证和保留集需要相互隔离。",
                    "conclusion": "采用分层划分并固定随机种子，避免类别只落入单一集合。",
                },
                {
                    "stage": "augmentation",
                    "title": "评估增强风险",
                    "status": "warning",
                    "observation": "增强可能改变工业缺陷的真实形态。",
                    "conclusion": "限制每类增强数量，并要求人工抽检后再并入训练。",
                },
            ],
            split_strategy={
                "train_ratio": request.target_train_ratio,
                "val_ratio": request.target_val_ratio,
                "holdout_ratio": round(max(0.0, 1 - request.target_train_ratio - request.target_val_ratio), 4),
                "seed": 42,
                "notes": ["按类别内部分层随机划分，避免某个类别只落入训练集或验证集。"],
            },
            tier_strategy={
                "head_ratio": request.target_head_ratio,
                "middle_ratio": request.target_middle_ratio,
                "tail_ratio": round(max(0.0, 1 - request.target_head_ratio - request.target_middle_ratio), 4),
                "usage": {
                    "head": "直接进入主训练集",
                    "middle": "进入验证/校准和补充训练池",
                    "tail": "暂不投入主训练，优先人工复核、增强或生成补样",
                },
            },
            augmentation_strategy={
                "enabled": True,
                "level": request.augmentation_level,
                "methods": ["水平翻转", "亮度扰动", "轻微旋转", "随机裁剪"],
                "limits": {"max_per_class": 20, "keep_original": True},
                "risks": ["增强样本必须人工抽检，避免生成不符合工艺的伪缺陷。"],
            },
            generation_model_placeholder={
                "enabled": False,
                "stage": "reserved",
                "description": "预留生成模型扩增入口，先不执行真实生成。",
            },
            warnings=warnings,
            source="local-rule",
        )

    def _extract_json_payload(self, text: str) -> dict[str, Any] | None:
        cleaned = text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:].strip()
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start < 0 or end <= start:
            return None
        try:
            payload = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError:
            return None
        return payload if isinstance(payload, dict) else None

    def prepare_for_training(
        self,
        dataset_version_id: str,
        run_id: str,
        task_type: TaskType,
        *,
        val_ratio: float = 0.2,
        seed: int = 42,
    ) -> tuple[Path, list[str]]:
        model = self.session.get(DatasetVersionModel, dataset_version_id)
        if not model:
            raise NotFoundError("DatasetVersion", dataset_version_id)
        source = Path(model.source_uri)
        root = self._resolve_dataset_root(dataset_version_id, source)
        if task_type == TaskType.classification:
            return self._prepare_classification_split(root, dataset_version_id, run_id, val_ratio, seed)
        return root, ["当前任务类型暂未生成独立训练划分目录，训练器将使用已通过体检的数据集结构。"]

    def _prepare_classification_split(
        self,
        root: Path,
        dataset_version_id: str,
        run_id: str,
        val_ratio: float,
        seed: int,
    ) -> tuple[Path, list[str]]:
        if not root.exists():
            raise ValidationError("数据集路径不存在，无法准备训练数据。")
        prepared_root = settings.data_dir / "prepared_datasets" / run_id
        if prepared_root.exists():
            shutil.rmtree(prepared_root)
        train_root = prepared_root / "train"
        val_root = prepared_root / "val"
        train_root.mkdir(parents=True, exist_ok=True)
        val_root.mkdir(parents=True, exist_ok=True)

        rows: list[dict[str, str]] = []
        logs = [f"开始准备训练数据：dataset={dataset_version_id}, split=train/val, val_ratio={val_ratio:.0%}, seed={seed}。"]
        rng = random.Random(seed)
        class_dirs = sorted([path for path in root.iterdir() if path.is_dir()])
        if not class_dirs:
            raise ValidationError("分类训练要求数据集根目录下存在类别子目录。")

        train_count = 0
        val_count = 0
        for class_dir in class_dirs:
            images = sorted([path for path in class_dir.rglob("*") if path.suffix.lower() in IMAGE_SUFFIXES])
            if not images:
                continue
            rng.shuffle(images)
            if len(images) >= 5:
                val_size = max(1, int(round(len(images) * val_ratio)))
            elif len(images) >= 2:
                val_size = 1
            else:
                val_size = 0
                logs.append(f"类别 {class_dir.name} 只有 1 张样本，已全部放入训练集，验证指标会不稳定。")
            val_items = set(images[:val_size])
            for image in images:
                split = "val" if image in val_items else "train"
                target_root = val_root if split == "val" else train_root
                target = target_root / class_dir.name / image.name
                self._copy_or_link(image, target)
                if split == "val":
                    val_count += 1
                else:
                    train_count += 1
                rows.append(
                    {
                        "source_path": str(image),
                        "split": split,
                        "label": class_dir.name,
                        "target_path": str(target),
                    }
                )
        if train_count <= 0:
            raise ValidationError("训练集为空，无法启动训练。")
        if val_count <= 0:
            logs.append("验证集为空，将使用训练集做兜底评估；建议补充每类至少 2 张以上样本。")

        manifest_path = prepared_root / "split_manifest.csv"
        with manifest_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["source_path", "split", "label", "target_path"])
            writer.writeheader()
            writer.writerows(rows)
        logs.append(f"训练数据准备完成：train={train_count}, val={val_count}, manifest={manifest_path}。")
        return prepared_root, logs

    def _copy_or_link(self, source: Path, target: Path) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(source, target)
        except OSError:
            shutil.copy2(source, target)

    def _auto_label_map(self, class_distribution: dict[str, int]) -> list[dict[str, str]]:
        return [
            {"code": f"D{index:02d}", "name": name}
            for index, name in enumerate(sorted(class_distribution), start=1)
        ]

    def _direct_label_map(self, class_distribution: dict[str, int]) -> list[dict[str, str]]:
        return [{"code": label, "name": label} for label in sorted(class_distribution)]

    def _dataset_cache_paths(self, dataset_version_id: str, source_path: Path) -> list[Path]:
        candidates = [
            settings.data_dir / "manifests" / f"{dataset_version_id}.csv",
            settings.data_dir / "datasets" / dataset_version_id,
        ]
        uploaded_root = settings.data_dir / "uploaded_datasets"
        resolved_source = source_path.resolve() if source_path.exists() else source_path
        try:
            resolved_source.relative_to(uploaded_root.resolve())
            candidates.append(resolved_source if resolved_source.is_dir() else resolved_source.parent)
        except ValueError:
            pass
        unique: list[Path] = []
        for path in candidates:
            if path not in unique:
                unique.append(path)
        return unique

    def _remove_path(self, path: Path) -> bool:
        if not path.exists():
            return False
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
        return True

    def _normalize_label_map(self, labels: list[str], label_map: list[dict[str, str]]) -> list[dict[str, str]]:
        rows = [
            {"code": str(item.get("code", "")).strip(), "name": str(item.get("name", "")).strip()}
            for item in label_map
            if str(item.get("code", "")).strip()
        ]
        if not rows:
            rows = [{"code": label.strip(), "name": label.strip()} for label in labels if label.strip()]
        seen: set[str] = set()
        unique_rows: list[dict[str, str]] = []
        for row in rows:
            if row["code"] in seen:
                raise ValidationError(f"标签代号不能重复: {row['code']}")
            seen.add(row["code"])
            unique_rows.append(row)
        return unique_rows

    def _build_validation_report(self, model: DatasetVersionModel) -> tuple[DatasetValidationReport, list[str]]:
        source = Path(model.source_uri)
        root = self._resolve_dataset_root(model.dataset_version_id, source)
        task_type = TaskType(model.task_type)
        blocking_errors: list[str] = []
        warnings: list[str] = []
        if source.suffix.lower() == ".zip" and not source.exists():
            blocking_errors.append("数据集压缩包不存在。")
        if not root.exists():
            blocking_errors.append("数据集路径不存在。")

        images: list[Path] = []
        class_distribution: Counter[str] = Counter()
        detected_format = "unknown"
        empty_label_count = 0
        has_masks = False
        validation_labels = model.labels if model.label_mode == "label_code" else []

        if root.exists():
            if task_type == TaskType.classification:
                images, class_distribution, detected_format, errors = self._scan_classification(root, validation_labels)
                blocking_errors.extend(errors)
            elif task_type == TaskType.detection:
                images, class_distribution, empty_label_count, detected_format, errors = self._scan_detection(root, validation_labels)
                blocking_errors.extend(errors)
            elif task_type == TaskType.segmentation:
                images, class_distribution, has_masks, detected_format, errors = self._scan_segmentation(root, validation_labels)
                blocking_errors.extend(errors)
            elif task_type == TaskType.anomaly_detection:
                images, class_distribution, detected_format, errors, task_warnings = self._scan_anomaly(root)
                blocking_errors.extend(errors)
                warnings.extend(task_warnings)

        if not images:
            blocking_errors.append("未发现图片文件。")
        hashes = Counter(self._hash(path) for path in images if path.exists())
        duplicate_count = sum(count - 1 for count in hashes.values() if count > 1)
        if duplicate_count:
            warnings.append(f"发现 {duplicate_count} 张重复图片，建议清理后再训练。")
        if images and len(images) < 20:
            warnings.append("样本量较少，训练结果可能不稳定。")

        manifest_uri = self._write_manifest(model.dataset_version_id, images, root)
        return (
            DatasetValidationReport(
                dataset_version_id=model.dataset_version_id,
                detected_format=detected_format,
                total_images=len(images),
                class_distribution=dict(class_distribution),
                duplicate_count=duplicate_count,
                empty_label_count=empty_label_count,
                warnings=warnings,
                manifest_uri=manifest_uri,
                image_size_distribution={"has_masks": int(has_masks)} if has_masks else {},
            ),
            blocking_errors,
        )

    def _scan_classification(self, root: Path, labels: list[str]) -> tuple[list[Path], Counter[str], str, list[str]]:
        images = [path for path in root.rglob("*") if path.suffix.lower() in IMAGE_SUFFIXES]
        class_distribution = Counter(path.parent.name for path in images if path.parent != root)
        errors: list[str] = []
        if any(path.parent == root for path in images):
            errors.append("分类任务要求图片放在类别子目录下，例如 root/D01/*.jpg，不能直接放在根目录。")
        if not class_distribution:
            errors.append("分类任务未发现类别子目录。")
        if labels:
            unknown = [label for label in class_distribution if label not in labels]
            missing = [label for label in labels if label not in class_distribution]
            if unknown:
                errors.append(f"发现未在标签体系中的类别目录: {', '.join(sorted(unknown))}")
            if missing:
                errors.append(f"标签体系中这些类别没有样本目录: {', '.join(sorted(missing))}")
        return images, class_distribution, "folder_classification", errors

    def _scan_detection(self, root: Path, labels: list[str]) -> tuple[list[Path], Counter[str], int, str, list[str]]:
        image_root = root / "images"
        label_root = root / "labels"
        images = [path for path in image_root.rglob("*") if path.suffix.lower() in IMAGE_SUFFIXES] if image_root.exists() else []
        label_files = list(label_root.rglob("*.txt")) if label_root.exists() else []
        errors: list[str] = []
        if not image_root.exists():
            errors.append("检测任务要求存在 images 目录。")
        if not label_root.exists():
            errors.append("检测任务要求存在 labels 目录，标注文件与图片同名。")
        label_stems = {path.stem for path in label_files}
        missing_label_images = [path.name for path in images if path.stem not in label_stems]
        if missing_label_images:
            errors.append(f"检测任务有 {len(missing_label_images)} 张图片缺少同名标注文件。")
        class_distribution: Counter[str] = Counter()
        empty_label_count = 0
        for label_file in label_files:
            lines = [line.strip() for line in label_file.read_text(encoding="utf-8", errors="ignore").splitlines() if line.strip()]
            if not lines:
                empty_label_count += 1
            for line in lines:
                token = line.split()[0]
                class_distribution[token] += 1
        if labels:
            unknown = [label for label in class_distribution if not label.isdigit() and label not in labels]
            if unknown:
                errors.append(f"检测标注中发现未在标签体系中的类别: {', '.join(sorted(unknown))}")
        return images, class_distribution, empty_label_count, "yolo_detection", errors

    def _scan_segmentation(self, root: Path, labels: list[str]) -> tuple[list[Path], Counter[str], bool, str, list[str]]:
        image_root = root / "images"
        mask_root = root / "masks"
        images = [path for path in image_root.rglob("*") if path.suffix.lower() in IMAGE_SUFFIXES] if image_root.exists() else []
        masks = [path for path in mask_root.rglob("*") if path.suffix.lower() in IMAGE_SUFFIXES] if mask_root.exists() else []
        errors: list[str] = []
        if not image_root.exists():
            errors.append("分割任务要求存在 images 目录。")
        if not mask_root.exists():
            errors.append("分割任务要求存在 masks 目录，掩膜文件与图片同名。")
        mask_stems = {path.stem for path in masks}
        missing_masks = [path.name for path in images if path.stem not in mask_stems]
        if missing_masks:
            errors.append(f"分割任务有 {len(missing_masks)} 张图片缺少同名 mask。")
        class_distribution = Counter(path.parent.name for path in masks if path.parent != mask_root)
        if labels and class_distribution:
            unknown = [label for label in class_distribution if label not in labels]
            if unknown:
                errors.append(f"分割 mask 目录中发现未在标签体系中的类别: {', '.join(sorted(unknown))}")
        return images, class_distribution or Counter({"mask": len(masks)}), bool(masks), "image_mask_segmentation", errors

    def _scan_anomaly(self, root: Path) -> tuple[list[Path], Counter[str], str, list[str], list[str]]:
        train_good = root / "train" / "good"
        fallback_good = root / "good"
        images = [path for path in root.rglob("*") if path.suffix.lower() in IMAGE_SUFFIXES]
        errors: list[str] = []
        warnings: list[str] = []
        if not train_good.exists() and not fallback_good.exists():
            errors.append("异常检测任务要求存在 train/good 或 good 正常样本目录。")
        class_distribution = Counter("good" if "good" in {part.lower() for part in path.parts} else "anomaly" for path in images)
        if class_distribution.get("anomaly", 0) == 0:
            warnings.append("当前异常检测数据只发现正常样本，可先训练一类异常检测模型，后续建议补充异常验证集。")
        return images, class_distribution, "anomaly_folder", errors, warnings

    def _save_validation_report(self, report: DatasetValidationReport) -> None:
        model = DatasetValidationReportModel(
            dataset_version_id=report.dataset_version_id,
            detected_format=report.detected_format,
            total_images=report.total_images,
            class_distribution=report.class_distribution,
            image_size_distribution=report.image_size_distribution,
            duplicate_count=report.duplicate_count,
            corrupt_count=report.corrupt_count,
            empty_label_count=report.empty_label_count,
            warnings=report.warnings,
            manifest_uri=report.manifest_uri,
        )
        self.session.merge(model)

    def _to_schema(self, model: DatasetVersionModel) -> DatasetVersion:
        return DatasetVersion(
            dataset_version_id=model.dataset_version_id,
            project_id=model.project_id,
            name=model.name,
            source_uri=model.source_uri,
            task_type=model.task_type,
            labels=model.labels,
            label_mode=model.label_mode,
            label_map=model.label_map,
            status=model.status,
            created_at=model.created_at,
        )

    def _write_manifest(self, dataset_version_id: str, images: list[Path], root: Path) -> str:
        output_dir = settings.data_dir / "manifests"
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / f"{dataset_version_id}.csv"
        with path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=["image_uri", "label"])
            writer.writeheader()
            for image in images:
                writer.writerow({"image_uri": str(image), "label": image.parent.name if root.exists() else ""})
        return str(path)

    def _hash(self, path: Path) -> str:
        return hashlib.sha1(path.read_bytes()).hexdigest()

    def _resolve_dataset_root(self, dataset_version_id: str, source: Path) -> Path:
        if source.suffix.lower() != ".zip":
            return source
        output_dir = settings.data_dir / "datasets" / dataset_version_id
        output_dir.mkdir(parents=True, exist_ok=True)
        if source.exists():
            with zipfile.ZipFile(source) as archive:
                archive.extractall(output_dir)
        return output_dir

    def _detect_format(self, source: Path, images: list[Path]) -> str:
        if source.suffix.lower() == ".zip" and images:
            return "zip_folder_classification"
        if images:
            return "folder_classification"
        return "unknown"


class TrainingParameterAgent:
    """Generate training parameters with a dedicated LLM agent, preferring DeepSeek."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def small_model_plan(self, request: TrainingPlanRequest, fallback_plan: TrainingPlan) -> tuple[TrainingPlan, str]:
        model_candidates = {
            "classification": [
                "MobileNetV3",
                "ResNet18",
                "ResNet50",
                "EfficientNet-B2",
                "EfficientNet-B3",
                "EfficientNet-B4",
                "ConvNeXt-Tiny",
                "ConvNeXt-Small",
            ],
            "detection": ["YOLO11n", "YOLO11s", "YOLO11m", "YOLO11l"],
            "segmentation": ["YOLO11-seg", "SegFormer-B0", "U-Net"],
            "anomaly_detection": ["PatchCore", "PaDiM"],
        }
        prompt = json.dumps(
            {
                "task": "请独立生成小模型训练方案，并只返回 JSON，不要 Markdown，不要解释。不要照抄固定模板。",
                "schema": {
                    "recommended_models": [{"name": "模型名", "reason": "推荐原因"}],
                    "fallback_models": ["备选模型"],
                    "preprocessing": ["预处理步骤"],
                    "augmentations": ["增强策略"],
                    "hyperparameters": {"epochs": 50, "batch_size": 8, "image_size": 640, "learning_rate": 0.001},
                    "environment_setup": ["训练环境配置命令，例如 pip/conda 安装依赖和 CUDA 检查"],
                    "training_commands": ["启动训练命令，必须可交给小模型训练智能体执行或改写执行"],
                    "validation_commands": ["环境验证、数据验证和训练结果评估命令"],
                    "evaluation_metrics": ["accuracy", "recall"],
                    "export_formats": ["onnx"],
                    "threshold_recommendations": {"ok_release_threshold": 0.9, "human_review_threshold": 0.55},
                    "risk_notes": ["风险提示"],
                },
                "constraints": [
                    "必须根据任务类型、数据集规模、类别数、类别分布、GPU 数量和显存推荐模型。",
                    "24GB 分类任务不要机械推荐 tiny 模型，除非明确说明速度或风险原因。",
                    "training_commands 必须包含可执行训练命令或平台训练入口说明。",
                    "environment_setup 必须包含依赖安装和 CUDA/torch 检查建议。",
                    "evaluation_metrics 至少包含 accuracy 和 recall 或当前任务对应的等价指标。",
                ],
                "request": request.model_dump(mode="json"),
                "available_model_candidates": model_candidates,
            },
            ensure_ascii=False,
            indent=2,
        )
        try:
            text, model, _ = LLMProviderConfigRepository(self.session).call(
                prompt=prompt,
                system_prompt=AgentSettingRepository(self.session).prompt(
                    "training_plan_agent",
                    "你是训练方案生成智能体。必须输出严格 JSON，字段必须符合用户给出的 schema，用于机器解析。",
                ),
                task_type="training_plan_agent:structured",
                project_id=request.project_id,
                preferred_provider="deepseek",
                agent_key="training_plan_agent",
                allow_fallback=False,
            )
            payload = self._extract_json(text)
            if not payload:
                if not request.allow_rule_fallback:
                    raise ValidationError("训练方案生成智能体未返回可解析 JSON，请检查智能体提示词或模型 API 配置。")
                return fallback_plan, "local-rule"
            required_fields = [
                "recommended_models",
                "fallback_models",
                "preprocessing",
                "augmentations",
                "hyperparameters",
                "environment_setup",
                "training_commands",
                "validation_commands",
                "evaluation_metrics",
                "export_formats",
                "threshold_recommendations",
                "risk_notes",
            ]
            missing = [field for field in required_fields if payload.get(field) in (None, "", [], {})]
            if missing:
                if not request.allow_rule_fallback:
                    raise ValidationError(f"训练方案生成智能体返回字段不完整：{', '.join(missing)}")
                return fallback_plan, "local-rule"
            plan = TrainingPlan(
                training_plan_id=fallback_plan.training_plan_id,
                project_id=fallback_plan.project_id,
                dataset_version_id=fallback_plan.dataset_version_id,
                task_type=fallback_plan.task_type,
                recommended_models=payload["recommended_models"],
                fallback_models=[str(item) for item in payload["fallback_models"]],
                preprocessing=[str(item) for item in payload["preprocessing"]],
                augmentations=[str(item) for item in payload["augmentations"]],
                hyperparameters=payload["hyperparameters"],
                environment_setup=[str(item) for item in payload["environment_setup"]],
                training_commands=[str(item) for item in payload["training_commands"]],
                validation_commands=[str(item) for item in payload["validation_commands"]],
                evaluation_metrics=[str(item) for item in payload["evaluation_metrics"]],
                export_formats=[str(item) for item in payload["export_formats"]],
                threshold_recommendations=payload["threshold_recommendations"],
                risk_notes=[
                    *[str(item) for item in payload["risk_notes"]],
                    f"方案来源：{model.provider}/{model.model_name}" if model else "方案来源：本地回退",
                ],
            )
            return plan, f"{model.provider}/{model.model_name}" if model else "local-rule"
        except Exception as exc:
            if not request.allow_rule_fallback:
                raise ValidationError(f"训练方案生成智能体未响应：{exc}") from exc
            return fallback_plan, "local-rule"

    def big_model_plan(self, request: BigModelFineTuneRequest, fallback_plan: BigModelFineTunePlan) -> tuple[BigModelFineTunePlan, str]:
        model_candidates = [
            {
                "name": "Qwen2.5-VL-3B-Instruct",
                "repo_id": "Qwen/Qwen2.5-VL-3B-Instruct",
                "fit": "16GB-24GB 单卡可优先考虑 4bit QLoRA 或仅下载推理。",
            },
            {
                "name": "Qwen2.5-VL-7B-Instruct",
                "repo_id": "Qwen/Qwen2.5-VL-7B-Instruct",
                "fit": "48GB 或多卡更合适；24GB 单卡通常需要更激进量化与很小 batch。",
            },
            {
                "name": "InternVL2_5-4B",
                "repo_id": "OpenGVLab/InternVL2_5-4B",
                "fit": "24GB 单卡可作为 Qwen2.5-VL-3B 的备选。",
            },
            {
                "name": "InternVL2_5-2B",
                "repo_id": "OpenGVLab/InternVL2_5-2B",
                "fit": "低显存备选。",
            },
            {
                "name": "MiniCPM-V-2.6",
                "repo_id": "openbmb/MiniCPM-V-2_6",
                "fit": "轻量视觉语言模型备选。",
            },
        ]
        prompt = json.dumps(
            {
                "task": "请独立生成大模型下载与微调方案，并只返回 JSON，不要 Markdown，不要解释。不要照抄任何固定模板。",
                "schema": {
                    "recommended_model": "模型名",
                    "backup_models": ["备选模型"],
                    "method": "微调方式",
                    "quantization": "量化方式",
                    "estimated_vram_gb": 24,
                    "download_commands": ["命令"],
                    "fine_tune_commands": ["命令"],
                    "evaluation_metrics": ["accuracy", "recall"],
                    "notes": ["说明"],
                },
                "constraints": [
                    "必须根据 request 中 GPU 数量、单卡显存、质量偏好和目标任务选择模型。",
                    "Qwen2.5-VL 官方开源尺寸不包含 1.5B，不要推荐 Qwen2.5-VL-1.5B-Instruct。",
                    "download_commands 必须使用 hf download 或 modelscope 可执行命令，并给出正确 repo id。",
                    "fine_tune_commands 必须包含数据路径占位、训练方式、epoch、batch、学习率和输出目录。",
                    "如果 24GB 单卡，请明确是否建议 3B/4B 级模型和 4bit QLoRA。",
                ],
                "request": request.model_dump(mode="json"),
                "available_model_candidates": model_candidates,
            },
            ensure_ascii=False,
            indent=2,
        )
        try:
            text, model, _ = LLMProviderConfigRepository(self.session).call(
                prompt=prompt,
                system_prompt=AgentSettingRepository(self.session).prompt(
                    "big_model_plan_agent",
                    "你是大模型方案生成智能体。必须输出严格 JSON，字段必须符合用户给出的 schema，用于机器解析。",
                ),
                task_type="big_model_plan_agent:structured",
                project_id=request.project_id,
                preferred_provider="deepseek",
                agent_key="big_model_plan_agent",
                allow_fallback=False,
            )
            payload = self._extract_json(text)
            if not payload:
                if not request.allow_rule_fallback:
                    raise ValidationError("大模型方案生成智能体未返回可解析 JSON，请检查智能体提示词或模型 API 配置。")
                return fallback_plan, "local-rule"
            required_fields = [
                "recommended_model",
                "backup_models",
                "method",
                "quantization",
                "estimated_vram_gb",
                "download_commands",
                "fine_tune_commands",
                "evaluation_metrics",
                "notes",
            ]
            missing = [field for field in required_fields if payload.get(field) in (None, "", [])]
            if missing:
                if not request.allow_rule_fallback:
                    raise ValidationError(f"大模型方案生成智能体返回字段不完整：{', '.join(missing)}")
                return fallback_plan, "local-rule"
            plan = BigModelFineTunePlan(
                recommended_model=str(payload["recommended_model"]),
                backup_models=[str(item) for item in payload["backup_models"]],
                method=str(payload["method"]),
                quantization=str(payload["quantization"]),
                estimated_vram_gb=int(payload["estimated_vram_gb"]),
                download_commands=[str(item) for item in payload["download_commands"]],
                fine_tune_commands=[str(item) for item in payload["fine_tune_commands"]],
                evaluation_metrics=[str(item) for item in payload["evaluation_metrics"]],
                notes=[
                    *[str(item) for item in payload["notes"]],
                    f"方案来源：{model.provider}/{model.model_name}" if model else "方案来源：本地回退",
                ],
                source=f"{model.provider}/{model.model_name}" if model else "local-rule",
            )
            return plan, f"{model.provider}/{model.model_name}" if model else "local-rule"
        except Exception as exc:
            if not request.allow_rule_fallback:
                raise ValidationError(f"大模型方案生成智能体未响应：{exc}") from exc
            return fallback_plan, "local-rule"

    def _extract_json(self, text: str) -> dict[str, Any] | None:
        cleaned = text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:].strip()
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start < 0 or end <= start:
            return None
        try:
            payload = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError:
            return None
        return payload if isinstance(payload, dict) else None

    def small_model_advice(self, request: TrainingPlanRequest, plan: TrainingPlan) -> str | None:
        prompt = json.dumps(
            {
                "agent": "训练参数智能体",
                "task": "请基于数据集、资源和候选训练方案，生成小模型训练参数复核建议。",
                "requirements": [
                    "优先给出可直接落地的 epochs、batch_size、image_size、learning_rate 建议。",
                    "解释显存不足时的降级策略。",
                    "明确验收指标：准确率、召回率、漏检率或误放率。",
                ],
                "request": request.model_dump(mode="json"),
                "candidate_plan": plan.model_dump(mode="json"),
            },
            ensure_ascii=False,
            indent=2,
        )
        try:
            text, model, _ = LLMProviderConfigRepository(self.session).call(
                prompt=prompt,
                system_prompt=AgentSettingRepository(self.session).prompt(
                    "training_plan_agent",
                    "你是训练参数智能体，专门为工业视觉质检小模型生成训练参数。优先给短、可执行、可验证的方案。",
                ),
                task_type="training_parameter_agent:small_model",
                project_id=request.project_id,
                preferred_provider="deepseek",
                agent_key="training_plan_agent",
                allow_fallback=False,
            )
            source = f"{model.provider}/{model.model_name}" if model else "local-rule"
            return f"训练参数智能体（优先 DeepSeek，当前 {source}）：{text}"
        except Exception:
            return None

    def big_model_advice(self, request: BigModelFineTuneRequest, plan: BigModelFineTunePlan) -> str | None:
        prompt = json.dumps(
            {
                "agent": "训练参数智能体",
                "task": "请基于服务器资源和候选方案，生成视觉语言大模型微调参数复核建议。",
                "requirements": [
                    "优先给出模型选择、量化方式、batch、梯度累积、epoch、学习率建议。",
                    "解释显存不足或已有训练占用时的处理方案。",
                    "明确验收指标：准确率、召回率、复审一致性、漏检率。",
                ],
                "request": request.model_dump(mode="json"),
                "candidate_plan": plan.model_dump(mode="json"),
            },
            ensure_ascii=False,
            indent=2,
        )
        try:
            text, model, _ = LLMProviderConfigRepository(self.session).call(
                prompt=prompt,
                system_prompt=AgentSettingRepository(self.session).prompt(
                    "big_model_plan_agent",
                    "你是训练参数智能体，专门为工业视觉质检大模型微调生成参数和资源方案。优先 DeepSeek。",
                ),
                task_type="training_parameter_agent:big_model",
                project_id=request.project_id,
                preferred_provider="deepseek",
                agent_key="big_model_plan_agent",
                allow_fallback=False,
            )
            source = f"{model.provider}/{model.model_name}" if model else "local-rule"
            return f"训练参数智能体（优先 DeepSeek，当前 {source}）：{text}"
        except Exception:
            return None


class GeneratedPlanRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def record(
        self,
        *,
        project_id: str,
        plan_type: str,
        title: str,
        summary: str,
        payload: dict[str, Any],
        source: str = "system",
        status: str = "generated",
        commit: bool = False,
    ) -> GeneratedPlanModel:
        model = GeneratedPlanModel(
            plan_id=new_id("genplan"),
            project_id=project_id,
            plan_type=plan_type,
            title=title,
            status=status,
            summary=summary,
            source=source,
            payload=payload,
        )
        self.session.add(model)
        if commit:
            self.session.commit()
            self.session.refresh(model)
        return model

    def list(self, project_id: str | None = None) -> list[GeneratedPlan]:
        query = select(GeneratedPlanModel).order_by(GeneratedPlanModel.created_at.desc())
        if project_id:
            query = query.where(GeneratedPlanModel.project_id == project_id)
        return [self._to_schema(model) for model in self.session.scalars(query).all()]

    def delete(self, plan_id: str) -> dict[str, str]:
        model = self.session.get(GeneratedPlanModel, plan_id)
        if not model:
            raise NotFoundError("GeneratedPlan", plan_id)
        self.session.delete(model)
        self.session.commit()
        return {"plan_id": plan_id}

    def _to_schema(self, model: GeneratedPlanModel) -> GeneratedPlan:
        return GeneratedPlan(
            plan_id=model.plan_id,
            project_id=model.project_id,
            plan_type=model.plan_type,
            title=model.title,
            status=model.status,
            summary=model.summary,
            source=model.source,
            payload=model.payload,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )


class TrainingPlanRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditRepository(session)

    def recommend(self, request: TrainingPlanRequest) -> TrainingPlan:
        if not self.session.get(ProjectModel, request.project_id):
            raise NotFoundError("Project", request.project_id)
        dataset_model = self.session.get(DatasetVersionModel, request.dataset_version_id)
        if not dataset_model:
            raise NotFoundError("DatasetVersion", request.dataset_version_id)
        if dataset_model.status != "validated":
            raise ValidationError("数据集尚未通过准入检查，不能生成训练方案。")

        profile = request.dataset_profile
        risk_notes: list[str] = []
        preprocessing = ["normalize", "resize"]
        augmentations = ["random_brightness", "random_rotate"]
        hyperparameters: dict[str, Any] = {
            "epochs": 50,
            "batch_size": 8,
            "image_size": 640,
            "early_stopping": True,
        }
        evaluation_metrics = ["defect_recall", "false_pass_rate"]
        recommended, fallback = self._models(request)

        if profile.dataset_size < 100:
            risk_notes.append("数据量偏小，建议先 dry-run 验证流程并补充样本。")
        if request.resource_profile.gpu_count <= 0:
            risk_notes.append("未配置 GPU，真实训练将优先使用 CPU，耗时会明显增加。")
        elif request.resource_profile.gpu_memory_gb < 8:
            risk_notes.append("GPU 显存偏低，建议降低 batch_size 或改用轻量模型，避免 CUDA 资源分配失败。")
        elif request.resource_profile.gpu_memory_gb < 16 and request.task_type in {TaskType.detection, TaskType.segmentation}:
            risk_notes.append("检测/分割任务对显存较敏感，建议先使用 n/s 级模型和较小 image_size。")
        if profile.class_distribution:
            counts = list(profile.class_distribution.values())
            if min(counts) and max(counts) / min(counts) >= 5:
                risk_notes.append("类别分布不均衡，建议启用重采样或类别权重。")
        if request.task_type == TaskType.detection and profile.defect_size_distribution.get("small", 0) > 0:
            preprocessing.append("tile_inference")
            hyperparameters["image_size"] = 1024
        if request.business_priority == BusinessPriority.quality:
            hyperparameters["epochs"] = 100
            evaluation_metrics.insert(0, "map50_95" if request.task_type == TaskType.detection else "macro_f1")
        if request.latency_mode == LatencyMode.speed_first:
            hyperparameters["image_size"] = min(int(hyperparameters["image_size"]), 512)

        environment_setup, training_commands, validation_commands = self._command_guidance(request, recommended, hyperparameters)
        plan = TrainingPlan(
            training_plan_id=new_id("plan"),
            project_id=request.project_id,
            dataset_version_id=request.dataset_version_id,
            task_type=request.task_type,
            recommended_models=recommended,
            fallback_models=fallback,
            preprocessing=preprocessing,
            augmentations=augmentations,
            hyperparameters=hyperparameters,
            environment_setup=environment_setup,
            training_commands=training_commands,
            validation_commands=validation_commands,
            evaluation_metrics=evaluation_metrics,
            threshold_recommendations={
                "ok_release_threshold": 0.9 if request.latency_mode != LatencyMode.quality_first else 0.95,
                "human_review_threshold": 0.55 if request.latency_mode != LatencyMode.speed_first else 0.45,
            },
            risk_notes=risk_notes,
        )
        plan, plan_source = TrainingParameterAgent(self.session).small_model_plan(request, plan)
        plan.source = plan_source
        model = TrainingPlanModel(
            training_plan_id=plan.training_plan_id,
            project_id=plan.project_id,
            dataset_version_id=plan.dataset_version_id,
            task_type=plan.task_type.value,
            recommended_models=[item.model_dump(mode="json") for item in plan.recommended_models],
            fallback_models=plan.fallback_models,
            preprocessing=plan.preprocessing,
            augmentations=plan.augmentations,
            hyperparameters=plan.hyperparameters,
            environment_setup=plan.environment_setup,
            training_commands=plan.training_commands,
            validation_commands=plan.validation_commands,
            evaluation_metrics=plan.evaluation_metrics,
            export_formats=plan.export_formats,
            threshold_recommendations=plan.threshold_recommendations,
            risk_notes=plan.risk_notes,
        )
        self.session.add(model)
        self.audit.record(
            action="recommend_training_plan",
            resource_type="training_plan",
            resource_id=plan.training_plan_id,
            payload=request.model_dump(mode="json"),
        )
        GeneratedPlanRepository(self.session).record(
            project_id=plan.project_id,
            plan_type="small_model_training",
            title=f"小模型训练方案 / {', '.join(item.name for item in plan.recommended_models) or plan.training_plan_id}",
            summary=(
                f"推荐 {', '.join(item.name for item in plan.recommended_models) or '未指定模型'}；"
                f"指标 {', '.join(plan.evaluation_metrics) or '未指定'}；"
                f"风险提示 {len(plan.risk_notes)} 条。"
            ),
            source=plan_source,
            payload=plan.model_dump(mode="json"),
        )
        self.session.commit()
        self.session.refresh(model)
        return self._to_schema(model)

    def get(self, training_plan_id: str) -> TrainingPlan:
        model = self.session.get(TrainingPlanModel, training_plan_id)
        if not model:
            raise NotFoundError("TrainingPlan", training_plan_id)
        return self._to_schema(model)

    def _command_guidance(
        self,
        request: TrainingPlanRequest,
        recommended: list[RecommendedModel],
        hyperparameters: dict[str, Any],
    ) -> tuple[list[str], list[str], list[str]]:
        model_name = recommended[0].name if recommended else "baseline"
        epochs = int(hyperparameters.get("epochs", 50))
        batch_size = int(hyperparameters.get("batch_size", 8))
        image_size = int(hyperparameters.get("image_size", 640))
        learning_rate = float(hyperparameters.get("learning_rate", 0.001))
        dataset_arg = f"--dataset-version-id {request.dataset_version_id}"
        common_setup = [
            "python -m pip install -U pip setuptools wheel",
            "python - <<'PY'\nimport torch\nprint('torch', torch.__version__, 'cuda', torch.cuda.is_available())\nPY",
        ]
        if request.task_type == TaskType.classification:
            return (
                [
                    *common_setup,
                    "python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121",
                    "python -m pip install scikit-learn pandas pillow tqdm",
                ],
                [
                    (
                        "python -m app.cli.train_small_model "
                        f"--task classification {dataset_arg} "
                        f"--model \"{model_name}\" --epochs {epochs} --batch-size {batch_size} "
                        f"--image-size {image_size} --learning-rate {learning_rate}"
                    ),
                    "也可以在界面点击“启动训练”，由小模型训练智能体读取该方案并创建训练任务。",
                ],
                [
                    "python -m pip show torch torchvision",
                    "python - <<'PY'\nfrom torchvision import models\nprint('torchvision models ok', hasattr(models, 'convnext_tiny'))\nPY",
                    "训练完成后检查 accuracy、recall，并对少样本类别单独复核混淆样本。",
                ],
            )
        if request.task_type in {TaskType.detection, TaskType.segmentation}:
            mode = "segment" if request.task_type == TaskType.segmentation else "detect"
            return (
                [
                    *common_setup,
                    "python -m pip install ultralytics opencv-python-headless pandas tqdm",
                    "yolo checks",
                ],
                [
                    (
                        f"yolo {mode} train data=/path/to/data.yaml "
                        f"model={model_name}.pt epochs={epochs} imgsz={image_size} batch={batch_size}"
                    ),
                    "也可以由小模型训练智能体根据数据集体检结果生成 data.yaml 后再启动训练。",
                ],
                [
                    "yolo checks",
                    f"yolo {mode} val data=/path/to/data.yaml model=/path/to/best.pt",
                    "评估 map50_95、recall、false_pass_rate，并抽查低置信度样本。",
                ],
            )
        if request.task_type == TaskType.anomaly_detection:
            return (
                [
                    *common_setup,
                    "python -m pip install anomalib lightning openvino opencv-python-headless",
                ],
                [
                    (
                        "python -m app.cli.train_small_model "
                        f"--task anomaly_detection {dataset_arg} "
                        f"--model \"{model_name}\" --epochs {epochs} --image-size {image_size}"
                    ),
                    "异常检测建议先用 OK 样本训练基线，再把人工确认缺陷作为阈值校准集。",
                ],
                [
                    "python -m pip show anomalib",
                    "评估 image_auc、pixel_auc、recall，并记录误报最高的样本组。",
                ],
            )
        return (
            [*common_setup, "python -m pip install torch torchvision opencv-python-headless"],
            [
                (
                    "python -m app.cli.train_small_model "
                    f"--task {request.task_type.value} {dataset_arg} "
                    f"--model \"{model_name}\" --epochs {epochs} --batch-size {batch_size} --image-size {image_size}"
                )
            ],
            ["检查训练日志中的 accuracy、recall 和失败样本，并导出可复现配置。"],
        )

    def _models(self, request: TrainingPlanRequest) -> tuple[list[RecommendedModel], list[str]]:
        resource = request.resource_profile
        quality = request.business_priority == BusinessPriority.quality
        speed = request.latency_mode == LatencyMode.speed_first
        if request.task_type == TaskType.classification:
            if resource.gpu_count == 0 or resource.gpu_memory_gb < 4:
                return [RecommendedModel(name="MobileNetV3", reason="适合 CPU 或低显存分类任务。")], ["EfficientNet-Lite"]
            if resource.gpu_memory_gb >= 24:
                if quality:
                    return [
                        RecommendedModel(
                            name="ConvNeXt-Small",
                            reason="24GB 显存可承载更强的分类骨干，适合追求缺陷类别区分能力与稳定召回。",
                        )
                    ], ["EfficientNet-B4", "ResNet50", "ConvNeXt-Tiny"]
                return [
                    RecommendedModel(
                        name="EfficientNet-B3",
                        reason="24GB 显存下兼顾训练效率和分类精度，适合作为第一版强基线。",
                    )
                ], ["ResNet50", "ConvNeXt-Tiny"]
            if resource.gpu_memory_gb >= 12:
                return [
                    RecommendedModel(
                        name="EfficientNet-B2" if quality else "ResNet50",
                        reason="中等显存下比 tiny 模型更适合多类别缺陷分类，同时训练风险可控。",
                    )
                ], ["ConvNeXt-Tiny", "EfficientNet-B0"]
            return [
                RecommendedModel(
                    name="ConvNeXt-Tiny" if quality else "ResNet18",
                    reason="显存有限时优先保证训练可完成，再通过增强和复审闭环提升效果。",
                )
            ], ["EfficientNet-B0", "MobileNetV3"]
        if request.task_type == TaskType.detection:
            name = "YOLO11n" if speed else ("YOLO11m" if quality else "YOLO11s")
            return [RecommendedModel(name=name, reason="适合工业视觉质检的第一版基线。")], ["YOLO11n"]
        if request.task_type == TaskType.anomaly_detection:
            return [RecommendedModel(name="PatchCore", reason="适合 good-only 或未知缺陷异常检测。")], ["PaDiM"]
        return [RecommendedModel(name="YOLO11-seg", reason="适合有 mask 标注的分割任务。")], ["U-Net", "SegFormer-B0"]

    def _to_schema(self, model: TrainingPlanModel) -> TrainingPlan:
        return TrainingPlan(
            training_plan_id=model.training_plan_id,
            project_id=model.project_id,
            dataset_version_id=model.dataset_version_id,
            task_type=model.task_type,
            recommended_models=model.recommended_models,
            fallback_models=model.fallback_models,
            preprocessing=model.preprocessing,
            augmentations=model.augmentations,
            hyperparameters=model.hyperparameters,
            environment_setup=model.environment_setup,
            training_commands=model.training_commands,
            validation_commands=model.validation_commands,
            evaluation_metrics=model.evaluation_metrics,
            export_formats=model.export_formats,
            threshold_recommendations=model.threshold_recommendations,
            risk_notes=model.risk_notes,
            source="unknown",
            created_at=model.created_at,
        )


class BigModelFineTunePlanner:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditRepository(session)

    def recommend(self, request: BigModelFineTuneRequest) -> BigModelFineTunePlan:
        if not self.session.get(ProjectModel, request.project_id):
            raise NotFoundError("Project", request.project_id)

        gpu_memory = max(0, request.gpu_memory_gb)
        gpu_count = max(0, request.gpu_count)
        quality = request.quality_priority == "quality"
        local_dir = f"{settings.data_dir / 'foundation_models'}"
        notes = [
            "大模型用于复审解释、质检问答和报告生成，不替代小模型的产线实时检测。",
            "微调前建议先整理 instruction 数据：图片路径、问题、标准答案、缺陷依据、最终判定。",
            "训练过程中保留终止按钮；暂停通常不可靠，因此不提供暂停。",
            "评估至少输出准确率、召回率，并单独统计漏检率与误放率。",
        ]

        if gpu_count <= 0 or gpu_memory < 12:
            plan = BigModelFineTunePlan(
                recommended_model="暂不建议本地微调",
                backup_models=["API 大模型 + 本地知识库", "CPU 离线数据清洗与标注增强"],
                method="先做检索增强或云端/远程推理，等显存资源充足后再做 QLoRA",
                quantization="无",
                estimated_vram_gb=12,
                download_commands=[],
                fine_tune_commands=[
                    "python tools/build_vlm_sft_dataset.py --project <project_id> --output data/vlm_sft.jsonl",
                    "python tools/evaluate_vlm_answers.py --dataset data/vlm_eval.jsonl --metrics accuracy,recall",
                ],
                evaluation_metrics=["accuracy", "recall", "false_pass_rate", "miss_rate"],
                notes=[*notes, "当前显存低于 12GB，直接微调视觉语言模型很容易失败。建议先使用小模型训练和大模型在线复审。"],
                source="local-rule",
            )
            plan, plan_source = TrainingParameterAgent(self.session).big_model_plan(request, plan)
            self._record_plan(request, plan, plan_source)
            return plan

        if gpu_memory >= 48 or gpu_count >= 2:
            model = "Qwen2.5-VL-7B-Instruct" if quality else "InternVL2_5-4B"
            backups = ["InternVL2_5-8B", "Qwen2.5-VL-3B-Instruct", "MiniCPM-V-2.6"]
            estimated = 48 if "7B" in model or "8B" in model else 24
            batch = 2
        elif gpu_memory >= 24:
            model = "Qwen2.5-VL-3B-Instruct"
            backups = ["InternVL2_5-4B", "MiniCPM-V-2.6", "InternVL2_5-2B"]
            estimated = 24
            batch = 1
        else:
            model = "Qwen2.5-VL-3B-Instruct"
            backups = ["MiniCPM-V-2.6", "InternVL2_5-2B"]
            estimated = 16
            batch = 1
            notes.append("Qwen2.5-VL 官方开源尺寸不包含 1.5B；低显存场景使用 3B + 4bit QLoRA，并开启梯度检查点和较小分辨率。")

        repo_id = self._repo_id(model)
        local_model_name = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in repo_id.replace("/", "__"))
        local_model_path = f"{local_dir}/{local_model_name}"
        download_commands = [
            "python -m pip install -U huggingface_hub modelscope",
            f'hf download {repo_id} --local-dir "{local_model_path}"',
        ]
        fine_tune_commands = [
            "python -m pip install -U ms-swift peft bitsandbytes accelerate",
            (
                "swift sft "
                f"--model {local_model_path} "
                "--dataset /path/to/vlm_sft.jsonl "
                "--train_type lora "
                "--quant_bits 4 "
                "--num_train_epochs 3 "
                f"--per_device_train_batch_size {batch} "
                "--gradient_accumulation_steps 8 "
                "--learning_rate 1e-4 "
                f"--output_dir {settings.data_dir / 'big_model_runs'}"
            ),
            "python tools/evaluate_vlm_answers.py --dataset /path/to/vlm_eval.jsonl --metrics accuracy,recall",
        ]
        plan = BigModelFineTunePlan(
            recommended_model=model,
            backup_models=backups,
            method="QLoRA 4bit 指令微调",
            quantization="4bit NF4",
            estimated_vram_gb=estimated,
            download_commands=download_commands,
            fine_tune_commands=fine_tune_commands,
            evaluation_metrics=["accuracy", "recall", "false_pass_rate", "miss_rate", "review_consistency"],
            notes=notes,
            source="local-rule",
        )
        plan, plan_source = TrainingParameterAgent(self.session).big_model_plan(request, plan)
        self._record_plan(request, plan, plan_source)
        return plan

    def _record_plan(self, request: BigModelFineTuneRequest, plan: BigModelFineTunePlan, source: str) -> None:
        GeneratedPlanRepository(self.session).record(
            project_id=request.project_id,
            plan_type="big_model_finetune",
            title=f"大模型下载/微调方案 / {plan.recommended_model}",
            summary=(
                f"推荐 {plan.recommended_model}；"
                f"方式 {plan.method}；"
                f"预计显存 {plan.estimated_vram_gb}GB；"
                f"指标 {', '.join(plan.evaluation_metrics) or '未指定'}。"
            ),
            source=source,
            payload=plan.model_dump(mode="json"),
            commit=True,
        )

    def _with_llm_big_model_advice(
        self,
        request: BigModelFineTuneRequest,
        plan: BigModelFineTunePlan,
    ) -> BigModelFineTunePlan:
        advice = TrainingParameterAgent(self.session).big_model_advice(request, plan)
        if advice:
            plan.notes = [*plan.notes, advice]
        return plan

    def _repo_id(self, model_name: str) -> str:
        mapping = {
            "Qwen2.5-VL-3B-Instruct": "Qwen/Qwen2.5-VL-3B-Instruct",
            "Qwen2.5-VL-7B-Instruct": "Qwen/Qwen2.5-VL-7B-Instruct",
            "Qwen2.5-VL-1.5B-Instruct": "Qwen/Qwen2.5-VL-3B-Instruct",
            "InternVL2_5-4B": "OpenGVLab/InternVL2_5-4B",
            "InternVL2_5-8B": "OpenGVLab/InternVL2_5-8B",
            "InternVL2_5-2B": "OpenGVLab/InternVL2_5-2B",
            "MiniCPM-V-2.6": "openbmb/MiniCPM-V-2_6",
        }
        if model_name in mapping:
            return mapping[model_name]
        if "/" in model_name:
            return model_name
        if model_name.startswith("Qwen"):
            return f"Qwen/{model_name}"
        return model_name


class EnvironmentCheckRepository:
    def check(self, request: EnvironmentCheckRequest) -> EnvironmentCheckResult:
        checks: list[dict[str, Any]] = []
        suggestions: list[str] = []
        status = "ready"

        data_dir = settings.data_dir
        data_dir.mkdir(parents=True, exist_ok=True)
        usage = shutil.disk_usage(data_dir)
        free_gb = round(usage.free / 1024 / 1024 / 1024, 2)
        disk_ok = free_gb >= request.required_disk_gb
        checks.append(
            {
                "name": "磁盘空间",
                "ok": disk_ok,
                "message": f"可用 {free_gb}GB，建议至少 {request.required_disk_gb}GB。",
            }
        )
        if not disk_ok:
            status = "blocked"
            suggestions.append("磁盘空间不足，请清理旧模型、数据集缓存或更换 DATA_DIR。")

        if request.task_type == "small_model_training":
            checks.append(
                {
                    "name": "真实训练开关",
                    "ok": settings.enable_real_training,
                    "message": "ENABLE_REAL_TRAINING=true 后才会启动真实训练。",
                }
            )
            if not settings.enable_real_training:
                status = "blocked"
                suggestions.append("设置 ENABLE_REAL_TRAINING=true 并重启后端。")

        gpu_info = self._gpu_info()
        required_gpu = max(0, request.required_gpu_memory_gb)
        if required_gpu:
            gpu_ok = gpu_info["available"] and gpu_info["free_memory_gb"] >= required_gpu
            checks.append(
                {
                    "name": "GPU 显存",
                    "ok": gpu_ok,
                    "message": gpu_info["message"] if gpu_info["available"] else "未检测到 nvidia-smi 或 GPU 不可用。",
                }
            )
            if not gpu_ok:
                if status != "blocked":
                    status = "warning"
                suggestions.append("GPU 显存不足或被占用，可先停止其它训练任务，或降低 batch/image_size，或改用 CPU。")
        else:
            checks.append({"name": "GPU 显存", "ok": True, "message": gpu_info["message"]})

        if request.command:
            checks.append({"name": "执行命令", "ok": True, "message": request.command[:240]})

        return EnvironmentCheckResult(ok=status != "blocked", status=status, checks=checks, suggestions=suggestions)

    def _gpu_info(self) -> dict[str, Any]:
        try:
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=memory.free,memory.total", "--format=csv,noheader,nounits"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            if result.returncode != 0 or not result.stdout.strip():
                return {"available": False, "free_memory_gb": 0.0, "message": "未检测到可用 GPU。"}
            free_mb, total_mb = [float(item.strip()) for item in result.stdout.strip().splitlines()[0].split(",")[:2]]
            return {
                "available": True,
                "free_memory_gb": round(free_mb / 1024, 2),
                "message": f"GPU 可用显存 {round(free_mb / 1024, 2)}GB / 总显存 {round(total_mb / 1024, 2)}GB。",
            }
        except Exception:
            return {"available": False, "free_memory_gb": 0.0, "message": "无法读取 GPU 状态。"}


class ModelAssetTaskRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditRepository(session)

    def create(self, request: ModelAssetTaskCreate) -> ModelAssetTask:
        if not self.session.get(ProjectModel, request.project_id):
            raise NotFoundError("Project", request.project_id)
        task_id = new_id("asset")
        plan = dict(request.plan or {})
        repo_id = self._repo_id(str(plan.get("recommended_model") or request.task_type))
        if request.task_type == "download":
            target_dir = request.target_dir or str(self._default_model_dir(repo_id))
        elif request.task_type == "finetune":
            local_model_dir = self._find_local_model_dir(request.project_id, repo_id, plan)
            if not local_model_dir:
                raise ValidationError(
                    "本地模型库中未找到该模型权重。请先完成模型下载，或在方案/本地模型配置中指定已存在的模型目录。"
                )
            plan["local_model_dir"] = str(local_model_dir)
            target_dir = request.target_dir or str(settings.data_dir / "big_model_runs" / self._safe_name(repo_id) / task_id)
        else:
            target_dir = request.target_dir or str(settings.data_dir / "model_tasks" / task_id)
        effective_request = request.model_copy(update={"plan": plan})
        existing_download = request.task_type == "download" and self._has_real_artifacts(Path(target_dir))
        if existing_download and not request.command:
            command = f'echo "本地模型库已存在该模型权重：{target_dir}，跳过重复下载。"'
        else:
            command = request.command or self._generate_command(effective_request, target_dir)
        if request.task_type == "finetune":
            command = self._prepare_finetune_command(command, str(plan.get("local_model_dir") or ""), target_dir)
        agent_key = "model_pull_agent" if request.task_type == "download" else "model_finetune_agent"
        agent_status = AgentSettingRepository(self.session).status(agent_key)
        logs = ["任务已创建。", "执行前请确认环境评估已通过。", f"{agent_status.display_name}状态：{agent_status.message}"]
        status = "queued"
        progress = 0.0
        if request.task_type == "download":
            logs.append("智能体负责推荐模型与下载策略；真实下载由平台下载器接管，执行 endpoint 探测、断点续传和产物校验。")
            if existing_download:
                status = "succeeded"
                progress = 1.0
                logs.append(f"本地模型库已存在该模型权重：{target_dir}。已跳过重复下载。")
        if request.task_type == "finetune" and plan.get("local_model_dir"):
            logs.append(f"已绑定本地模型库：{plan['local_model_dir']}。微调任务不会重新下载该基础模型。")
        model = ModelAssetTaskModel(
            task_id=task_id,
            project_id=request.project_id,
            task_type=request.task_type,
            status=status,
            progress=progress,
            command=command,
            target_dir=target_dir,
            plan=plan,
            logs=logs,
        )
        self.session.add(model)
        self.audit.record(
            action="create_model_asset_task",
            resource_type="model_asset_task",
            resource_id=model.task_id,
            payload=request.model_dump(mode="json"),
        )
        self.session.commit()
        self.session.refresh(model)
        if model.status == "queued":
            self._start_worker(model.task_id)
        return self._to_schema(model)

    def list(self, project_id: str | None = None) -> list[ModelAssetTask]:
        stmt = select(ModelAssetTaskModel).order_by(ModelAssetTaskModel.created_at.desc())
        if project_id:
            stmt = stmt.where(ModelAssetTaskModel.project_id == project_id)
        return [self._to_schema(row) for row in self.session.scalars(stmt).all()]

    def prepare_finetune_package(self, project_id: str, plan: dict[str, Any]) -> dict[str, Any]:
        if not self.session.get(ProjectModel, project_id):
            raise NotFoundError("Project", project_id)
        effective_plan = dict(plan or {})
        repo_id = self._repo_id(str(effective_plan.get("recommended_model") or ""))
        local_model_dir = self._find_local_model_dir(project_id, repo_id, effective_plan) if repo_id else None
        if local_model_dir:
            effective_plan["local_model_dir"] = str(local_model_dir)
        dataset_path = self._ensure_default_vlm_sft_dataset(self.session, project_id)
        sample_count = self._count_jsonl_rows(dataset_path)
        package_dir = settings.data_dir / "finetune_packages" / project_id / f"pkg_{int(time.time())}"
        package_dir.mkdir(parents=True, exist_ok=True)
        package_dataset = package_dir / "vlm_sft.jsonl"
        shutil.copy2(dataset_path, package_dataset)
        command_path: Path | None = None
        notes = [
            "该数据包用于大模型微调实验，不属于产线主流程。",
            "推荐先用小模型训练 + 大模型 API/本地推理复审完成闭环，再决定是否投入真实微调。",
        ]
        if local_model_dir:
            command_path = package_dir / "run_swift_sft.sh"
            command_path.write_text(
                "#!/usr/bin/env bash\n"
                "set -euo pipefail\n"
                + self._fallback_finetune_command(str(local_model_dir), str(package_dir / "output"))
                + "\n",
                encoding="utf-8",
            )
            command_path.chmod(0o755)
            notes.append("已检测到本地基础模型，已生成可手动审阅后执行的 run_swift_sft.sh。")
        else:
            notes.append("未检测到对应本地基础模型；请先下载模型权重，或手动修改 README 中的模型路径。")
        readme_path = package_dir / "README.md"
        readme_path.write_text(
            "\n".join(
                [
                    "# 大模型微调实验包",
                    "",
                    f"- 项目 ID：{project_id}",
                    f"- 样本数：{sample_count}",
                    f"- 数据文件：{package_dataset}",
                    f"- 本地基础模型：{local_model_dir or '未检测到'}",
                    "",
                    "## 建议",
                    "",
                    "该包用于离线实验和命令审阅。真实微调依赖 ms-swift、CUDA、显存、模型模板和数据格式，稳定性不等同于小模型训练主链路。",
                    "生产闭环建议优先使用小模型训练、大模型 API/本地推理复审、经验记忆和报告智能体。",
                    "",
                    "## 手动执行",
                    "",
                    "如已生成 run_swift_sft.sh，请确认显存空闲、数据格式符合当前 ms-swift 版本后再执行。",
                ]
            ),
            encoding="utf-8",
        )
        GeneratedPlanRepository(self.session).record(
            project_id=project_id,
            plan_type="big_model_finetune_package",
            title="大模型微调实验包",
            summary=f"已生成 VLM SFT 数据 {sample_count} 条；真实微调作为高级实验入口保留。",
            source="system",
            payload={
                "package_dir": str(package_dir),
                "dataset_path": str(package_dataset),
                "readme_path": str(readme_path),
                "command_path": str(command_path) if command_path else None,
                "local_model_dir": str(local_model_dir) if local_model_dir else None,
                "sample_count": sample_count,
            },
            commit=True,
        )
        return {
            "project_id": project_id,
            "package_dir": str(package_dir),
            "dataset_path": str(package_dataset),
            "readme_path": str(readme_path),
            "command_path": str(command_path) if command_path else None,
            "sample_count": sample_count,
            "local_model_dir": str(local_model_dir) if local_model_dir else None,
            "notes": notes,
        }

    def pause(self, task_id: str) -> ModelAssetTask:
        model = self._get(task_id)
        if model.status == "running":
            self._terminate_process(model.process_id)
            model.status = "paused"
            model.process_id = None
            model.logs = [*model.logs, "任务已暂停。继续时会重新执行命令，并复用已有缓存/断点文件。"]
        self.session.commit()
        self.session.refresh(model)
        return self._to_schema(model)

    def resume(self, task_id: str) -> ModelAssetTask:
        model = self._get(task_id)
        if model.status in {"paused", "queued", "waiting_execution", "failed"}:
            if model.task_type == "download":
                repo_id = self._repo_id_from_download_command(model.command)
                if not repo_id and isinstance(model.plan, dict):
                    repo_id = self._repo_id(str(model.plan.get("recommended_model") or ""))
                if repo_id:
                    model.command = self._robust_download_command(repo_id, model.target_dir)
                    model.progress = 0.0
                else:
                    model.command = self._force_download_target_dir(model.command, model.target_dir)
                model.error_message = None
            elif model.task_type == "finetune":
                plan = dict(model.plan or {})
                repo_id = self._repo_id(str(plan.get("recommended_model") or ""))
                local_model_dir = str(plan.get("local_model_dir") or "")
                if not local_model_dir:
                    found = self._find_local_model_dir(model.project_id, repo_id, plan)
                    if found:
                        local_model_dir = str(found)
                        plan["local_model_dir"] = local_model_dir
                        model.plan = plan
                try:
                    model.command = self._prepare_finetune_command(model.command, local_model_dir, model.target_dir)
                except ValidationError:
                    model.command = self._fallback_finetune_command(local_model_dir, model.target_dir)
                    model.logs = [*model.logs, "检测到旧微调命令引用不存在的相对脚本，已切换为平台固定 swift sft 微调命令。"]
                model.error_message = None
            model.status = "queued"
            resume_log = "任务已继续，正在从当前进度恢复。"
            if model.task_type == "download":
                resume_log = f"{resume_log} 已切换为平台可靠下载器重新执行 endpoint 探测、断点续传和产物校验。"
            model.logs = [*model.logs, resume_log]
            self.session.commit()
            self._start_worker(task_id)
        self.session.refresh(model)
        return self._to_schema(model)

    def delete(self, task_id: str) -> dict[str, Any]:
        model = self._get(task_id)
        self._terminate_process(model.process_id)
        target_dir = Path(model.target_dir) if model.target_dir else None
        self.session.delete(model)
        self.audit.record(
            action="delete_model_asset_task",
            resource_type="model_asset_task",
            resource_id=task_id,
        )
        self.session.commit()
        removed = False
        if target_dir and target_dir.exists() and target_dir.is_relative_to(settings.data_dir):
            shutil.rmtree(target_dir, ignore_errors=True)
            removed = True
        return {"task_id": task_id, "removed_target_dir": removed}

    def _get(self, task_id: str) -> ModelAssetTaskModel:
        model = self.session.get(ModelAssetTaskModel, task_id)
        if not model:
            raise NotFoundError("ModelAssetTask", task_id)
        return model

    def _default_model_dir(self, repo_id: str) -> Path:
        return settings.data_dir / "foundation_models" / self._safe_name(repo_id)

    def _find_local_model_dir(self, project_id: str, repo_id: str, plan: dict[str, Any]) -> Path | None:
        candidates: list[Path] = []
        for key in ["local_model_dir", "base_model_dir", "model_dir", "model_path"]:
            value = str(plan.get(key) or "").strip()
            if value:
                candidates.append(Path(value))
        candidates.append(self._default_model_dir(repo_id))
        rows = self.session.scalars(
            select(ModelAssetTaskModel)
            .where(
                ModelAssetTaskModel.project_id == project_id,
                ModelAssetTaskModel.task_type == "download",
                ModelAssetTaskModel.status == "succeeded",
            )
            .order_by(ModelAssetTaskModel.updated_at.desc())
        ).all()
        for row in rows:
            row_repo_id = self._repo_id(str((row.plan or {}).get("recommended_model") or ""))
            if row_repo_id == repo_id and row.target_dir:
                candidates.append(Path(row.target_dir))
        seen: set[str] = set()
        for candidate in candidates:
            try:
                resolved = candidate.expanduser().resolve()
            except OSError:
                resolved = candidate
            key = str(resolved)
            if key in seen:
                continue
            seen.add(key)
            if self._has_real_artifacts(resolved):
                return resolved
        return None

    def _generate_command(self, request: ModelAssetTaskCreate, target_dir: str) -> str:
        fallback_commands = request.plan.get("download_commands" if request.task_type == "download" else "fine_tune_commands") or []
        fallback = "\n".join(str(item) for item in fallback_commands) or "echo 请先生成方案"
        if request.task_type == "download":
            repo_id = self._repo_id(str(request.plan.get("recommended_model") or ""))
            if repo_id:
                fallback = self._robust_download_command(repo_id, target_dir)
            fallback = self._force_download_target_dir(fallback, target_dir)
        if request.task_type == "finetune":
            fallback = self._fallback_finetune_command(str(request.plan.get("local_model_dir") or ""), target_dir)
        prompt = json.dumps(
            {
                "task_type": request.task_type,
                "plan": request.plan,
                "target_dir": target_dir,
                "local_model_dir": request.plan.get("local_model_dir"),
                "project_root": str(settings.project_root),
                "available_tools": {
                    "real_finetune": "swift sft",
                    "prepare_only": [str(settings.project_root / "tools" / "finetune_vision_expert.py")],
                },
                "target": "请独立生成适合当前平台的模型下载或微调命令，只返回命令文本，不要 Markdown，不要解释。",
                "constraints": [
                    "下载任务必须优先考虑网络可达性，Hugging Face 不可达时应给出镜像或 ModelScope 兼容方案。",
                    "Hugging Face 下载必须使用 hf download，不要使用已废弃的 huggingface-cli。",
                    "命令必须写入 target_dir 指定目录。",
                    "微调任务必须包含数据路径、输出目录、epoch、batch size、学习率和 LoRA/QLoRA 参数。",
                    "微调任务必须直接使用 local_model_dir 中的本地基础模型，不允许重新下载模型权重。",
                    "微调任务不得引用 train.py、finetune.py、sft.py 等不存在的相对脚本；如需 Python 脚本，必须使用 project_root 下真实存在的绝对路径。",
                    "tools/finetune_vision_expert.py 只是 dry-run 任务准备脚本，不是真实微调训练器，不得作为真实微调命令。",
                ],
            },
            ensure_ascii=False,
        )
        try:
            agent_key = "model_pull_agent" if request.task_type == "download" else "model_finetune_agent"
            text, _, _ = LLMProviderConfigRepository(self.session).call(
                prompt=prompt,
                system_prompt=AgentSettingRepository(self.session).prompt(
                    agent_key,
                    "你是模型拉取智能体。根据方案生成可执行命令，只返回命令，不解释。Hugging Face 下载必须使用 hf download，不要使用已废弃的 huggingface-cli。必须使用正确的模型仓库命名空间和目标路径。",
                ),
                task_type=f"model_asset:{request.task_type}",
                project_id=request.project_id,
                preferred_provider="deepseek",
                agent_key=agent_key,
                allow_fallback=False,
            )
            command = self._sanitize_command(text)
            if not command:
                if not request.allow_rule_fallback:
                    raise ValidationError("模型任务智能体未返回可执行命令，请检查模型拉取/微调智能体配置。")
                command = fallback
            if request.task_type == "download":
                repo_id = self._repo_id_from_download_command(command) or self._repo_id(str(request.plan.get("recommended_model") or ""))
                if not repo_id:
                    raise ValidationError("模型下载任务缺少可识别的 Hugging Face 仓库 ID。")
                command = self._robust_download_command(repo_id, target_dir)
            if request.task_type == "finetune":
                command = self._prepare_finetune_command(
                    command,
                    str(request.plan.get("local_model_dir") or ""),
                    target_dir,
                )
            return command.replace(str(request.plan.get("target_dir", "")), target_dir) if request.plan.get("target_dir") else command
        except Exception as exc:
            if not request.allow_rule_fallback:
                raise ValidationError(f"模型任务智能体未响应：{exc}") from exc
            if request.task_type == "download":
                return self._force_download_target_dir(fallback, target_dir)
            if request.task_type == "finetune":
                return self._prepare_finetune_command(fallback, str(request.plan.get("local_model_dir") or ""), target_dir)
            return fallback

    def _prepare_finetune_command(self, command: str, local_model_dir: str, target_dir: str) -> str:
        if not local_model_dir:
            raise ValidationError("微调任务缺少本地基础模型目录。")
        lines: list[str] = []
        removed_download = False
        normalized_command = re.sub(r"\\\s*\n", " ", command)
        for line in normalized_command.splitlines():
            segments = re.split(r"\s*&&\s*", line)
            kept_segments: list[str] = []
            for segment in segments:
                segment_normalized = segment.strip()
                if (
                    re.search(r"\b(?:hf|huggingface-cli|modelscope)\s+download\b", segment_normalized)
                    or "snapshot_download" in segment_normalized
                ):
                    removed_download = True
                    continue
                kept_segments.append(segment)
            if not kept_segments:
                removed_download = True
                continue
            line = " && ".join(kept_segments)
            line = self._normalize_python_script_command(line)
            if "finetune_vision_expert.py" in line:
                lines.append(
                    f'echo "检测到内置 dry-run 占位脚本 finetune_vision_expert.py，已切换为真实微调入口 swift sft。"'
                )
                lines.extend(self._fallback_finetune_command(local_model_dir, target_dir).splitlines())
                continue
            line = line.replace("/path/to/vlm_sft.jsonl", f"{settings.data_dir}/vlm_sft.jsonl")
            line = line.replace("/path/to/model", local_model_dir)
            line = line.replace("<local_model_dir>", local_model_dir)
            line = line.replace("{local_model_dir}", local_model_dir)
            line = self._force_finetune_dataset_arg(line)
            line = self._normalize_swift_sft_command(line, local_model_dir, target_dir)
            line = re.sub(r"--model\s+(\S+)", lambda _: f'--model "{local_model_dir}"', line, count=1)
            line = re.sub(
                r"--model_name_or_path\s+(\S+)",
                lambda _: f'--model "{local_model_dir}"',
                line,
                count=1,
            )
            line = re.sub(r"--output_dir\s+(\S+)", lambda _: f'--output_dir "{target_dir}"', line, count=1)
            lower_line = line.strip().lower()
            looks_like_training = (
                lower_line.startswith(("swift sft", "accelerate", "torchrun"))
                or ("train" in lower_line or "finetune" in lower_line or "sft" in lower_line)
                and not lower_line.startswith("python -m pip")
            )
            if "--output_dir" not in line and looks_like_training:
                line = f'{line} --output_dir "{target_dir}"'
            lines.append(line)
        prepared = "\n".join(item for item in lines if item.strip()).strip()
        if removed_download:
            prepared = f'echo "已检测到本地模型目录：{local_model_dir}，跳过重复下载。"\n{prepared}'
        return prepared

    def _fallback_finetune_command(self, local_model_dir: str, target_dir: str) -> str:
        if not local_model_dir:
            raise ValidationError("微调任务缺少本地基础模型目录。")
        dataset_path = settings.data_dir / "vlm_sft.jsonl"
        model_type = self._swift_model_type(local_model_dir, "") or "qwen2_5_vl"
        return "\n".join(
            [
                "python -m pip install -U ms-swift peft bitsandbytes accelerate",
                (
                    "swift sft "
                    f'--model "{local_model_dir}" '
                    f"--model_type {model_type} "
                    f"--template {model_type} "
                    f'--dataset "{dataset_path}" '
                    "--train_type lora "
                    "--quant_bits 4 "
                    "--num_train_epochs 3 "
                    "--per_device_train_batch_size 1 "
                    "--gradient_accumulation_steps 8 "
                    "--learning_rate 1e-4 "
                    f'--output_dir "{target_dir}"'
                ),
            ]
        )

    def _force_finetune_dataset_arg(self, line: str) -> str:
        dataset_path = str(settings.data_dir / "vlm_sft.jsonl")
        if "--dataset" in line:
            line = re.sub(r"--dataset\s+(\"[^\"]*\"|'[^']*'|\S+)", lambda _: f'--dataset "{dataset_path}"', line, count=1)
            line = re.sub(r"--dataset=(\"[^\"]*\"|'[^']*'|\S+)", lambda _: f'--dataset="{dataset_path}"', line, count=1)
        return line

    def _normalize_swift_sft_command(self, line: str, local_model_dir: str, target_dir: str) -> str:
        if "swift sft" not in line:
            return line
        line = re.sub(
            r"--model_name_or_path(?:=|\s+)(\"[^\"]*\"|'[^']*'|\S+)",
            lambda _: f'--model "{local_model_dir}"',
            line,
            count=1,
        )
        line = re.sub(
            r"--model(?:=|\s+)(\"[^\"]*\"|'[^']*'|\S+)",
            lambda _: f'--model "{local_model_dir}"',
            line,
            count=1,
        )
        if "--model " not in line and "--model=" not in line:
            line = f'{line} --model "{local_model_dir}"'
        model_type = self._swift_model_type(local_model_dir, line)
        if model_type:
            line = re.sub(
                r"--model_type(?:=|\s+)(\"[^\"]*\"|'[^']*'|\S+)",
                lambda _: f"--model_type {model_type}",
                line,
                count=1,
            )
            if "--model_type " not in line and "--model_type=" not in line:
                line = f"{line} --model_type {model_type}"
            line = re.sub(
                r"--template(?:=|\s+)(\"[^\"]*\"|'[^']*'|\S+)",
                lambda _: f"--template {model_type}",
                line,
                count=1,
            )
            if "--template " not in line and "--template=" not in line:
                line = f"{line} --template {model_type}"
        if "--dataset " not in line and "--dataset=" not in line:
            line = f'{line} --dataset "{settings.data_dir / "vlm_sft.jsonl"}"'
        if "--output_dir " not in line and "--output_dir=" not in line:
            line = f'{line} --output_dir "{target_dir}"'
        return line

    def _swift_model_type(self, local_model_dir: str, line: str) -> str:
        value = f"{local_model_dir} {line}".lower()
        if "qwen2_5-vl" in value or "qwen2.5-vl" in value or "qwen2_5_vl" in value:
            return "qwen2_5_vl"
        if "qwen2-vl" in value or "qwen2_vl" in value:
            return "qwen2_vl"
        if "internvl2_5" in value or "internvl2.5" in value:
            return "internvl"
        if "minicpm-v-2_6" in value or "minicpm-v-2.6" in value or "minicpmv2_6" in value:
            return "minicpmv2_6"
        return ""

    def _normalize_python_script_command(self, line: str) -> str:
        try:
            tokens = shlex.split(line)
        except ValueError:
            return line
        if len(tokens) < 2:
            return line
        executable = Path(tokens[0]).name.lower()
        if not (executable.startswith("python") or executable in {"uv", "rye"}):
            return line
        if tokens[1] == "-m":
            return line
        script = tokens[1]
        if not script.endswith(".py"):
            return line
        script_path = Path(script)
        if script_path.is_absolute():
            if script_path.exists():
                return line
            raise ValidationError(f"微调命令引用的脚本不存在：{script_path}")
        candidates = [
            settings.project_root / script_path,
            settings.project_root / "tools" / script_path.name,
        ]
        for candidate in candidates:
            if candidate.exists():
                return line.replace(script, str(candidate), 1)
        raise ValidationError(
            f"模型微调智能体生成了不存在的相对脚本：{script}。"
            "请重新生成方案，或确认使用固定规则生成基于 swift sft 的微调命令。"
        )

    def _force_download_target_dir(self, command: str, target_dir: str) -> str:
        lines: list[str] = []
        for line in command.splitlines():
            normalized = line.replace("huggingface-cli download", "hf download")
            if "hf download" not in normalized:
                lines.append(line)
                continue
            normalized = re.sub(
                r"--local-dir(?:=|\s+)(\"[^\"]*\"|'[^']*'|\S+)",
                f'--local-dir "{target_dir}"',
                normalized,
                count=1,
            )
            if "--local-dir" not in normalized:
                normalized = f'{normalized} --local-dir "{target_dir}"'
            lines.append(normalized)
        return "\n".join(lines)

    def _robust_download_command(self, repo_id: str, target_dir: str) -> str:
        payload = json.dumps({"repo_id": repo_id, "target_dir": target_dir}, ensure_ascii=False)
        return f"""python - <<'PY'
import json
import os
import sys
import traceback
import urllib.parse
import urllib.request
from pathlib import Path

payload = json.loads({payload!r})
repo_id = payload["repo_id"]
target_dir = Path(payload["target_dir"])
target_dir.mkdir(parents=True, exist_ok=True)
artifact_suffixes = {{".safetensors", ".bin", ".pt", ".pth", ".onnx", ".gguf"}}

def normalize(endpoint: str) -> str:
    endpoint = (endpoint or "").strip().rstrip("/")
    if not endpoint:
        return ""
    if endpoint.startswith(("http://", "https://")):
        return endpoint
    return "https://" + endpoint

def endpoint_available(endpoint: str) -> bool:
    if not endpoint:
        return False
    url = endpoint.rstrip("/") + "/api/models/" + urllib.parse.quote(repo_id, safe="/")
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            return 200 <= response.status < 400
    except Exception as exc:
        print(f"[endpoint] unavailable {{endpoint}}: {{exc}}", flush=True)
        return False

def has_artifact(root: Path) -> bool:
    return any(path.is_file() and path.suffix.lower() in artifact_suffixes and path.stat().st_size > 0 for path in root.rglob("*"))

def modelscope_repo_candidates(repo: str) -> list[str]:
    configured = (os.environ.get("MODELSCOPE_MODEL_ID") or "").strip()
    aliases = {{
        "Qwen/Qwen2.5-VL-1.5B-Instruct": "Qwen/Qwen2.5-VL-3B-Instruct",
        "qwen/Qwen2.5-VL-1.5B-Instruct": "Qwen/Qwen2.5-VL-3B-Instruct",
        "Qwen2.5-VL-1.5B-Instruct": "Qwen/Qwen2.5-VL-3B-Instruct",
    }}
    values = [configured, aliases.get(repo, ""), repo]
    if "/" in repo:
        org, name = repo.split("/", 1)
        values.extend([f"{{org.lower()}}/{{name}}", f"{{org.upper()}}/{{name}}"])
    seen = []
    for item in values:
        item = item.strip()
        if item and item not in seen:
            seen.append(item)
    return seen

configured = normalize(os.environ.get("HF_ENDPOINT", ""))
mirror = normalize(os.environ.get("HF_MIRROR_ENDPOINT", "https://hf-mirror.com"))
candidates = []
for endpoint in [configured, "https://huggingface.co", mirror]:
    if endpoint and endpoint not in candidates:
        candidates.append(endpoint)

errors = []
for endpoint in candidates:
    if not endpoint_available(endpoint):
        errors.append(f"endpoint unavailable: {{endpoint}}")
        continue
    try:
        print(f"[download] try Hugging Face endpoint={{endpoint}}, repo={{repo_id}}", flush=True)
        os.environ["HF_ENDPOINT"] = endpoint
        try:
            from huggingface_hub import snapshot_download
        except Exception as import_exc:
            raise RuntimeError("缺少 huggingface_hub，请先执行环境配置：python -m pip install -U huggingface_hub") from import_exc

        snapshot_download(
            repo_id=repo_id,
            local_dir=str(target_dir),
            local_dir_use_symlinks=False,
            resume_download=True,
        )
        if has_artifact(target_dir):
            print(f"[download] completed via Hugging Face endpoint={{endpoint}}, target={{target_dir}}", flush=True)
            sys.exit(0)
        raise RuntimeError(f"download finished but no model artifact found in {{target_dir}}")
    except Exception as exc:
        errors.append(f"Hugging Face failed at {{endpoint}}: {{exc}}")
        traceback.print_exc()

try:
    try:
        from modelscope import snapshot_download as modelscope_snapshot_download
    except Exception as import_exc:
        raise RuntimeError("缺少 modelscope，请先执行环境配置：python -m pip install -U modelscope") from import_exc

    last_exc = None
    for modelscope_repo_id in modelscope_repo_candidates(repo_id):
        try:
            print(f"[download] try ModelScope fallback, model={{modelscope_repo_id}}", flush=True)
            modelscope_snapshot_download(modelscope_repo_id, cache_dir=str(target_dir))
            if has_artifact(target_dir):
                print(f"[download] completed via ModelScope, model={{modelscope_repo_id}}, target={{target_dir}}", flush=True)
                sys.exit(0)
            raise RuntimeError(f"ModelScope finished but no model artifact found in {{target_dir}}")
        except Exception as exc:
            last_exc = exc
            errors.append(f"ModelScope failed for {{modelscope_repo_id}}: {{exc}}")
            traceback.print_exc()
    raise RuntimeError(last_exc or "ModelScope failed")
except Exception as exc:
    errors.append(f"ModelScope fallback exhausted: {{exc}}")

print("[download] all strategies failed:", flush=True)
for item in errors:
    print(" - " + item, flush=True)
sys.exit(2)
PY"""

    def _start_worker(self, task_id: str) -> None:
        thread = threading.Thread(target=self._run_worker, args=(task_id,), daemon=True)
        thread.start()

    def _run_worker(self, task_id: str) -> None:
        from app.db.session import SessionLocal

        db = SessionLocal()
        try:
            model = db.get(ModelAssetTaskModel, task_id)
            if not model:
                return
            if not settings.enable_model_asset_execution:
                model.status = "waiting_execution"
                model.progress = 0.0
                model.logs = [
                    *model.logs,
                    "真实模型下载/微调执行未启用：请设置 ENABLE_MODEL_ASSET_EXECUTION=true 后重启后端。",
                    "当前仅已生成命令，未下载任何模型权重。",
                ]
                db.commit()
                return

            target_dir = Path(model.target_dir)
            target_dir.mkdir(parents=True, exist_ok=True)
            if model.task_type == "finetune":
                self._ensure_default_vlm_sft_dataset(db, model.project_id)
                missing = self._missing_finetune_inputs(model.command)
                if missing:
                    model.status = "failed"
                    model.progress = 0.0
                    model.error_message = (
                        "大模型微调数据未准备完成，无法启动微调。"
                        f"缺失文件：{', '.join(missing)}。"
                        "请先生成/上传 VLM SFT 数据，例如 platform_runtime/vlm_sft.jsonl。"
                    )
                    model.logs = [*model.logs, model.error_message]
                    db.commit()
                    return
            command_path = target_dir / "task_command.sh"
            command_path.write_text(f"#!/usr/bin/env bash\nset -euo pipefail\n{model.command}\n", encoding="utf-8")
            command_path.chmod(0o755)
            log_path = target_dir / "task.log"
            with log_path.open("a", encoding="utf-8") as log_file:
                download_endpoint = self._select_hf_endpoint(model.command) if model.task_type == "download" else None
                download_plan = self._download_size_plan(model.command, download_endpoint) if model.task_type == "download" else None
                process_env = os.environ.copy()
                if download_endpoint:
                    process_env["HF_ENDPOINT"] = download_endpoint
                else:
                    process_env.pop("HF_ENDPOINT", None)
                process = subprocess.Popen(
                    ["/bin/bash", str(command_path)] if os.name != "nt" else model.command,
                    shell=os.name == "nt",
                    cwd=str(target_dir),
                    stdout=log_file,
                    stderr=subprocess.STDOUT,
                    text=True,
                    start_new_session=True,
                    env=process_env,
                )
                model.status = "running"
                model.process_id = process.pid
                model.progress = max(float(model.progress), 0.02)
                plan_hint = ""
                if download_endpoint:
                    plan_hint = f" 使用 Hugging Face endpoint: {download_endpoint}。"
                if download_plan and download_plan.get("total_bytes"):
                    plan_hint = f"{plan_hint}已获取仓库文件大小，预计下载 {self._format_bytes(int(download_plan['total_bytes']))}。"
                model.logs = [*model.logs, f"真实执行已启动，PID={process.pid}。日志: {log_path}{plan_hint}"]
                db.commit()
                started = time.time()
                last_log_hint = 0
                while True:
                    current = db.get(ModelAssetTaskModel, task_id)
                    if not current:
                        self._terminate_process(process.pid)
                        return
                    if current.status in {"paused", "cancelled"}:
                        self._terminate_process(process.pid)
                        current.process_id = None
                        db.commit()
                        return
                    return_code = process.poll()
                    if return_code is not None:
                        current.process_id = None
                        if return_code == 0 and self._has_real_artifacts(target_dir):
                            current.status = "succeeded"
                            current.progress = 1.0
                            current.logs = [*current.logs, "真实命令执行完成，已检测到模型/微调产物。"]
                        elif return_code == 0:
                            current.status = "failed"
                            current.error_message = "命令执行结束，但目标目录中没有检测到模型权重或微调产物。"
                            current.logs = [*current.logs, current.error_message]
                        else:
                            current.status = "failed"
                            tail = self._tail_log(log_path)
                            current.error_message = f"命令执行失败，退出码 {return_code}。请查看日志: {log_path}"
                            if tail:
                                current.error_message = f"{current.error_message}\n\n日志尾部:\n{tail}"
                            current.logs = [*current.logs, current.error_message]
                        db.commit()
                        return
                    elapsed = time.time() - started
                    progress_hint = ""
                    if download_plan and download_plan.get("total_bytes"):
                        progress_info = self._scan_download_progress(target_dir, int(download_plan["total_bytes"]))
                        current.progress = max(float(current.progress), progress_info["progress"])
                        progress_hint = (
                            f"当前下载进度 {progress_info['percent']}%，"
                            f"{self._format_bytes(progress_info['downloaded_bytes'])}/"
                            f"{self._format_bytes(int(download_plan['total_bytes']))}。"
                        )
                        if progress_info.get("current_file"):
                            progress_hint = f"{progress_hint} 最近写入：{progress_info['current_file']}。"
                    else:
                        current.progress = max(float(current.progress), 0.02)
                        tail = self._tail_log(log_path, max_lines=20)
                        epoch_hint = self._parse_epoch_hint(tail)
                        progress_hint = epoch_hint or "未能读取仓库总大小，当前不伪造百分比；请以日志尾部和目标目录文件写入为准。"
                    if elapsed - last_log_hint >= 60:
                        last_log_hint = elapsed
                        hint = f"任务仍在执行，已运行约 {int(elapsed)} 秒。{progress_hint}"
                        tail = self._tail_log(log_path, max_lines=8)
                        if tail:
                            hint = f"{hint}\n\n日志尾部:\n{tail}"
                        current.logs = [*current.logs, hint]
                    db.commit()
                    time.sleep(5)
        except Exception as exc:
            model = db.get(ModelAssetTaskModel, task_id)
            if model:
                model.status = "failed"
                model.process_id = None
                model.error_message = str(exc)
                model.logs = [*model.logs, f"任务失败: {exc}"]
                db.commit()
        finally:
            db.close()

    def _terminate_process(self, process_id: int | None) -> None:
        if not process_id:
            return
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(process_id)], capture_output=True, check=False)
            else:
                os.killpg(os.getpgid(process_id), signal.SIGTERM)
        except Exception:
            pass

    def _has_real_artifacts(self, target_dir: Path) -> bool:
        artifact_suffixes = {".safetensors", ".bin", ".pt", ".pth", ".onnx", ".gguf"}
        if not target_dir.exists():
            return False
        for path in target_dir.rglob("*"):
            if path.is_file() and path.suffix.lower() in artifact_suffixes and path.stat().st_size > 0:
                return True
        return False

    def _select_hf_endpoint(self, command: str) -> str | None:
        repo_id = self._repo_id_from_download_command(command)
        if not repo_id:
            return None
        mirror = self._normalize_endpoint(os.environ.get("HF_MIRROR_ENDPOINT", "https://hf-mirror.com"))
        candidates: list[str] = []
        configured = self._normalize_endpoint(os.environ.get("HF_ENDPOINT") or "")
        if configured:
            candidates.append(configured)
        candidates.extend(["https://huggingface.co", mirror])
        seen: set[str] = set()
        for endpoint in candidates:
            if not endpoint or endpoint in seen:
                continue
            seen.add(endpoint)
            if self._hf_endpoint_available(endpoint, repo_id):
                return endpoint
        return configured or None

    def _normalize_endpoint(self, endpoint: str) -> str:
        value = endpoint.strip().rstrip("/")
        if not value:
            return ""
        if value.startswith(("http://", "https://")):
            return value
        return f"https://{value}"

    def _hf_endpoint_available(self, endpoint: str, repo_id: str) -> bool:
        url = f"{endpoint.rstrip('/')}/api/models/{urllib.parse.quote(repo_id, safe='/')}"
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "defect-agent-platform/1.0"})
            with urllib.request.urlopen(request, timeout=8) as response:
                return 200 <= response.status < 400
        except Exception:
            return False

    def _download_size_plan(self, command: str, endpoint: str | None = None) -> dict[str, Any] | None:
        repo_id = self._repo_id_from_download_command(command)
        if not repo_id:
            return None
        try:
            from huggingface_hub import HfApi

            api = HfApi(endpoint=endpoint) if endpoint else HfApi()
            info = api.model_info(repo_id, files_metadata=True)
            files: dict[str, int] = {}
            for sibling in info.siblings or []:
                size = getattr(sibling, "size", None)
                name = getattr(sibling, "rfilename", "")
                if name and isinstance(size, int) and size > 0:
                    files[name] = size
            total = sum(files.values())
            return {"repo_id": repo_id, "total_bytes": total, "files": files} if total > 0 else None
        except Exception:
            return None

    def _repo_id_from_download_command(self, command: str) -> str | None:
        match = re.search(r"\b(?:hf|huggingface-cli)\s+download\s+([^\s]+)", command)
        if match:
            repo_id = match.group(1).strip().strip('"').strip("'")
            return repo_id if "/" in repo_id else None
        payload_match = re.search(r"json\.loads\((['\"])(?P<payload>\{.*?\})\1\)", command, re.DOTALL)
        if payload_match:
            try:
                payload = json.loads(payload_match.group("payload"))
            except json.JSONDecodeError:
                payload = {}
            repo_id = str(payload.get("repo_id") or "").strip()
            return repo_id if "/" in repo_id else None
        repo_match = re.search(r'"repo_id"\s*:\s*"([^"]+)"', command)
        if repo_match:
            repo_id = repo_match.group(1).strip()
            return repo_id if "/" in repo_id else None
        return None

    def _scan_download_progress(self, target_dir: Path, total_bytes: int) -> dict[str, Any]:
        ignored = {"task.log", "task_command.sh"}
        downloaded = 0
        newest_path: Path | None = None
        newest_mtime = -1.0
        if target_dir.exists():
            for path in target_dir.rglob("*"):
                if not path.is_file() or path.name in ignored:
                    continue
                try:
                    stat = path.stat()
                except OSError:
                    continue
                downloaded += max(0, stat.st_size)
                if stat.st_mtime > newest_mtime:
                    newest_mtime = stat.st_mtime
                    newest_path = path
        ratio = min(0.99, max(0.02, downloaded / max(total_bytes, 1)))
        current_file = ""
        if newest_path:
            try:
                current_file = str(newest_path.relative_to(target_dir))
            except ValueError:
                current_file = newest_path.name
        return {
            "downloaded_bytes": downloaded,
            "progress": ratio,
            "percent": round(ratio * 100, 1),
            "current_file": current_file,
        }

    def _missing_finetune_inputs(self, command: str) -> list[str]:
        paths: list[Path] = []
        for line in command.splitlines():
            for segment in re.split(r"\s*&&\s*", line):
                try:
                    tokens = shlex.split(segment)
                except ValueError:
                    continue
                for index, token in enumerate(tokens):
                    if token == "--dataset" and index + 1 < len(tokens):
                        paths.append(Path(tokens[index + 1]))
                    elif token.startswith("--dataset="):
                        paths.append(Path(token.split("=", 1)[1]))
        if not paths and "vlm_sft.jsonl" in command:
            paths.append(settings.data_dir / "vlm_sft.jsonl")
        missing: list[str] = []
        for path in paths:
            if not path.exists():
                missing.append(str(path))
        return missing

    def _count_jsonl_rows(self, path: Path) -> int:
        try:
            with path.open("r", encoding="utf-8") as handle:
                return sum(1 for line in handle if line.strip())
        except OSError:
            return 0

    def _ensure_default_vlm_sft_dataset(self, db: Session, project_id: str) -> Path:
        output = settings.data_dir / "vlm_sft.jsonl"
        if output.exists() and output.stat().st_size > 0:
            return output
        dataset = db.scalars(
            select(DatasetVersionModel)
            .where(
                DatasetVersionModel.project_id == project_id,
                DatasetVersionModel.status == "validated",
            )
            .order_by(DatasetVersionModel.created_at.desc())
        ).first()
        if not dataset:
            raise ValidationError("未找到已通过体检的数据集，无法自动生成 VLM SFT 数据。")
        root = DatasetRepository(db)._resolve_dataset_root(dataset.dataset_version_id, Path(dataset.source_uri))
        if not root.exists():
            raise ValidationError(f"数据集目录不存在，无法生成 VLM SFT 数据：{root}")
        label_names = {
            str(item.get("code") or item.get("name") or ""): str(item.get("name") or item.get("code") or "")
            for item in (dataset.label_map or [])
            if isinstance(item, dict)
        }
        rows: list[dict[str, Any]] = []
        image_rows: list[tuple[Path, str]] = []
        if dataset.task_type == TaskType.classification.value:
            for class_dir in sorted([path for path in root.iterdir() if path.is_dir()]):
                label = class_dir.name
                for image in sorted([path for path in class_dir.rglob("*") if path.suffix.lower() in IMAGE_SUFFIXES])[:80]:
                    image_rows.append((image, label))
        else:
            images_root = root / "images" if (root / "images").exists() else root
            for image in sorted([path for path in images_root.rglob("*") if path.suffix.lower() in IMAGE_SUFFIXES])[:300]:
                image_rows.append((image, "待复审"))
        if not image_rows:
            raise ValidationError("数据集中未找到可用于 VLM SFT 的图片。")
        for image, label in image_rows[:500]:
            label_name = label_names.get(label, label)
            rows.append(
                {
                    "images": [str(image)],
                    "messages": [
                        {
                            "role": "user",
                            "content": "<image>\n请作为工业视觉质检专家，判断图片中的缺陷类别，并给出简短依据。",
                        },
                        {
                            "role": "assistant",
                            "content": f"缺陷类别：{label_name}。依据：该样本来自已校验数据集的 {label} 类目录，可作为初始监督样本。",
                        },
                    ],
                    "label": label,
                    "source": "auto_from_validated_dataset",
                }
            )
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        return output

    def _parse_epoch_hint(self, text: str) -> str:
        if not text:
            return ""
        patterns = [
            r"epoch\s*[:=]?\s*(\d+)\s*/\s*(\d+)",
            r"Epoch\s*[:=]?\s*(\d+)\s*/\s*(\d+)",
            r"num_train_epochs['\"]?\s*[:=]\s*(\d+)",
        ]
        for pattern in patterns[:2]:
            match = re.search(pattern, text)
            if match:
                current, total = match.groups()
                return f"当前训练进度：epoch {current}/{total}。"
        step_matches = re.findall(r"(\d+)\s*/\s*(\d+)", text)
        if step_matches:
            current, total = step_matches[-1]
            return f"当前外部训练进度：step {current}/{total}。"
        epoch_total = re.search(patterns[2], text)
        if epoch_total:
            return f"外部微调正在运行，计划训练 {epoch_total.group(1)} 个 epoch。"
        return ""

    def _format_bytes(self, value: int) -> str:
        size = float(max(0, value))
        for unit in ["B", "KB", "MB", "GB", "TB"]:
            if size < 1024 or unit == "TB":
                return f"{size:.2f}{unit}" if unit != "B" else f"{int(size)}B"
            size /= 1024
        return f"{size:.2f}TB"

    def _tail_log(self, log_path: Path, max_lines: int = 30) -> str:
        try:
            lines = log_path.read_text(encoding="utf-8", errors="ignore").splitlines()
            return "\n".join(lines[-max_lines:])
        except Exception:
            return ""

    def _repo_id(self, model_name: str) -> str:
        normalized = model_name.strip().strip('"').strip("'")
        mapping = {
            "Qwen2.5-VL-3B-Instruct": "Qwen/Qwen2.5-VL-3B-Instruct",
            "Qwen2.5-VL-7B-Instruct": "Qwen/Qwen2.5-VL-7B-Instruct",
            "Qwen2.5-VL-1.5B-Instruct": "Qwen/Qwen2.5-VL-3B-Instruct",
            "InternVL2_5-4B": "OpenGVLab/InternVL2_5-4B",
            "InternVL2_5-8B": "OpenGVLab/InternVL2_5-8B",
            "InternVL2_5-2B": "OpenGVLab/InternVL2_5-2B",
            "MiniCPM-V-2.6": "openbmb/MiniCPM-V-2_6",
        }
        if normalized in mapping:
            return mapping[normalized]
        if "/" in normalized:
            return normalized
        if normalized.startswith("Qwen"):
            return f"Qwen/{normalized}"
        return normalized

    def _safe_name(self, value: Any) -> str:
        value = str(value or "model").replace("/", "__")
        return "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in value)

    def _sanitize_command(self, value: str) -> str:
        lines = []
        for line in value.strip().splitlines():
            stripped = line.strip()
            if stripped.startswith("```") or stripped.lower() in {"bash", "shell", "sh"}:
                continue
            lines.append(line)
        return "\n".join(lines).strip()

    def _to_schema(self, model: ModelAssetTaskModel) -> ModelAssetTask:
        return ModelAssetTask(
            task_id=model.task_id,
            project_id=model.project_id,
            task_type=model.task_type,
            status=model.status,
            progress=model.progress,
            command=model.command,
            target_dir=model.target_dir,
            process_id=model.process_id,
            logs=model.logs,
            error_message=model.error_message,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )


class ModelRegistryRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditRepository(session)

    def import_model(self, request: ModelImportRequest) -> ModelVersion:
        self._validate_manifest(request)
        if not self.session.get(ProjectModel, request.project_id):
            raise NotFoundError("Project", request.project_id)
        model = ModelVersionModel(
            model_version_id=new_id("model"),
            project_id=request.project_id,
            name=request.name,
            version=request.version,
            task_type=request.task_type.value,
            framework=request.framework,
            stage=ModelStage.candidate.value,
            artifact_uri=request.artifact_uri,
            manifest=request.manifest,
            metrics=request.metrics,
        )
        self.session.add(model)
        self.audit.record(
            action="import_model",
            resource_type="model_version",
            resource_id=model.model_version_id,
            payload=request.model_dump(mode="json"),
        )
        self.session.commit()
        self.session.refresh(model)
        return self._to_schema(model)

    def list(self, project_id: str | None = None) -> list[ModelVersion]:
        stmt = select(ModelVersionModel).order_by(ModelVersionModel.created_at.desc())
        if project_id:
            stmt = stmt.where(ModelVersionModel.project_id == project_id)
        return [self._to_schema(row) for row in self.session.scalars(stmt).all()]

    def get(self, model_version_id: str) -> ModelVersion:
        model = self.session.get(ModelVersionModel, model_version_id)
        if not model:
            raise NotFoundError("ModelVersion", model_version_id)
        return self._to_schema(model)

    def promote(self, model_version_id: str, target_stage: ModelStage) -> ModelVersion:
        model = self.session.get(ModelVersionModel, model_version_id)
        if not model:
            raise NotFoundError("ModelVersion", model_version_id)
        if target_stage == ModelStage.champion:
            champions = self.session.scalars(
                select(ModelVersionModel).where(
                    ModelVersionModel.project_id == model.project_id,
                    ModelVersionModel.stage == ModelStage.champion.value,
                    ModelVersionModel.model_version_id != model.model_version_id,
                )
            ).all()
            for champion in champions:
                champion.stage = ModelStage.archived.value
        model.stage = target_stage.value
        self.audit.record(
            action="promote_model",
            resource_type="model_version",
            resource_id=model_version_id,
            payload={"target_stage": target_stage.value},
        )
        self.session.commit()
        self.session.refresh(model)
        return self._to_schema(model)

    def archive(self, model_version_id: str) -> ModelVersion:
        return self.promote(model_version_id, ModelStage.archived)

    def delete(self, model_version_id: str) -> dict[str, Any]:
        model = self.session.get(ModelVersionModel, model_version_id)
        if not model:
            raise NotFoundError("ModelVersion", model_version_id)
        inference_count = self.session.scalar(
            select(func.count()).select_from(InferenceJobModel).where(InferenceJobModel.model_version_id == model_version_id)
        )
        if inference_count:
            raise ValidationError("该模型已有推理任务引用。请先删除相关推理任务，再删除模型版本。")
        self.session.query(TrainingRunModel).filter(TrainingRunModel.model_version_id == model_version_id).update(
            {"model_version_id": None},
            synchronize_session=False,
        )
        artifact = Path(model.artifact_uri) if model.artifact_uri else None
        self.session.delete(model)
        self.audit.record(
            action="delete_model_version",
            resource_type="model_version",
            resource_id=model_version_id,
        )
        self.session.commit()
        removed_artifact = False
        if artifact and artifact.exists():
            try:
                if artifact.resolve().is_relative_to(settings.data_dir.resolve()):
                    if artifact.is_dir():
                        shutil.rmtree(artifact, ignore_errors=True)
                    else:
                        artifact.unlink(missing_ok=True)
                    removed_artifact = True
            except OSError:
                removed_artifact = False
        return {"model_version_id": model_version_id, "removed_artifact": removed_artifact}

    def create_from_training(
        self,
        *,
        project_id: str,
        training_run_id: str,
        request: ModelImportRequest,
    ) -> ModelVersionModel:
        self._validate_manifest(request)
        model = ModelVersionModel(
            model_version_id=new_id("model"),
            project_id=project_id,
            name=request.name,
            version=request.version,
            task_type=request.task_type.value,
            framework=request.framework,
            stage=ModelStage.candidate.value,
            artifact_uri=request.artifact_uri,
            manifest=request.manifest,
            metrics=request.metrics,
        )
        self.session.add(model)
        self.audit.record(
            action="register_model_from_training",
            resource_type="model_version",
            resource_id=model.model_version_id,
            payload={"training_run_id": training_run_id, "project_id": project_id},
        )
        return model

    def _validate_manifest(self, request: ModelImportRequest) -> None:
        from app.core.exceptions import ValidationError

        if not request.name.strip():
            raise ValidationError("模型名称不能为空。")
        if not request.version.strip():
            raise ValidationError("模型版本不能为空。")
        if not request.artifact_uri.strip():
            raise ValidationError("artifact_uri 不能为空。")
        if request.manifest:
            model = request.manifest.get("model", request.manifest)
            for key in ["name", "version", "task_type"]:
                if key not in model:
                    raise ValidationError(f"模型 manifest 缺少字段: {key}")

    def _to_schema(self, model: ModelVersionModel) -> ModelVersion:
        return ModelVersion(
            model_version_id=model.model_version_id,
            project_id=model.project_id,
            name=model.name,
            version=model.version,
            task_type=model.task_type,
            framework=model.framework,
            stage=model.stage,
            artifact_uri=model.artifact_uri,
            manifest=model.manifest,
            metrics=model.metrics,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )


class TrainingRunRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditRepository(session)

    def create_run(self, request: TrainingRunCreate) -> TrainingRun:
        if not self.session.get(ProjectModel, request.project_id):
            raise NotFoundError("Project", request.project_id)
        if not self.session.get(DatasetVersionModel, request.dataset_version_id):
            raise NotFoundError("DatasetVersion", request.dataset_version_id)
        plan = self.session.get(TrainingPlanModel, request.training_plan.training_plan_id)
        if not plan:
            raise NotFoundError("TrainingPlan", request.training_plan.training_plan_id)
        agent_status = AgentSettingRepository(self.session).status("small_model_training_agent")
        run = TrainingRunModel(
            training_run_id=new_id("train"),
            project_id=request.project_id,
            dataset_version_id=request.dataset_version_id,
            training_plan_id=request.training_plan.training_plan_id,
            status=TrainingRunStatus.queued.value,
            progress=0.0,
            logs=["训练任务已入队。", f"{agent_status.display_name}状态：{agent_status.message}"],
            metrics={},
        )
        self.session.add(run)
        self.audit.record(
            action="create_training_run",
            resource_type="training_run",
            resource_id=run.training_run_id,
            payload=request.model_dump(mode="json"),
        )
        if request.dry_run:
            self._execute_dry_run(run, request)
        else:
            if not settings.enable_real_training:
                raise ValidationError("真实训练未启用。请设置 ENABLE_REAL_TRAINING=true 后重启后端。")
        self.session.commit()
        self.session.refresh(run)
        if not request.dry_run:
            from app.services.training_worker import training_job_manager

            training_job_manager.start(run.training_run_id)
        return self._to_schema(run)

    def list(self, project_id: str | None = None) -> list[TrainingRun]:
        stmt = select(TrainingRunModel).order_by(TrainingRunModel.created_at.desc())
        if project_id:
            stmt = stmt.where(TrainingRunModel.project_id == project_id)
        return [self._to_schema(row) for row in self.session.scalars(stmt).all()]

    def get(self, training_run_id: str) -> TrainingRun:
        run = self.session.get(TrainingRunModel, training_run_id)
        if not run:
            raise NotFoundError("TrainingRun", training_run_id)
        return self._to_schema(run)

    def cancel(self, training_run_id: str) -> TrainingRun:
        run = self.session.get(TrainingRunModel, training_run_id)
        if not run:
            raise NotFoundError("TrainingRun", training_run_id)
        from app.services.training_worker import training_job_manager

        training_job_manager.cancel(training_run_id)
        run.status = TrainingRunStatus.cancelled.value
        run.logs = [*run.logs, "任务已取消。"]
        self.audit.record(
            action="cancel_training_run",
            resource_type="training_run",
            resource_id=training_run_id,
        )
        self.session.commit()
        self.session.refresh(run)
        return self._to_schema(run)

    def delete(self, training_run_id: str) -> dict[str, Any]:
        run = self.session.get(TrainingRunModel, training_run_id)
        if not run:
            raise NotFoundError("TrainingRun", training_run_id)
        if run.status in {TrainingRunStatus.running.value, TrainingRunStatus.queued.value, TrainingRunStatus.evaluating.value, TrainingRunStatus.registering.value}:
            raise ValidationError("训练任务仍在运行，请先终止后再删除。")
        if run.model_version_id:
            model = self.session.get(ModelVersionModel, run.model_version_id)
            if model and model.stage == ModelStage.champion.value:
                raise ValidationError("该训练任务已产出 champion 模型，不能直接删除。")
            if model:
                self.session.delete(model)
        artifact_path = Path(run.artifact_uri) if run.artifact_uri else settings.data_dir / "training_runs" / training_run_id
        output_dir = settings.data_dir / "training_runs" / training_run_id
        self.session.delete(run)
        self.audit.record(
            action="delete_training_run",
            resource_type="training_run",
            resource_id=training_run_id,
        )
        self.session.commit()
        removed_paths: list[str] = []
        for path in [artifact_path, output_dir]:
            if DatasetRepository(self.session)._remove_path(path):
                removed_paths.append(str(path))
        return {"training_run_id": training_run_id, "removed_paths": removed_paths}

    def _execute_dry_run(self, run: TrainingRunModel, request: TrainingRunCreate) -> None:
        run.status = TrainingRunStatus.evaluating.value
        run.progress = 0.75
        run.logs = [*run.logs, "dry-run 模拟训练完成。", "dry-run 已生成 mock 指标。"]
        run.metrics = self._mock_metrics(request.training_plan.task_type.value)
        artifact_uri = f"mock://artifacts/{run.training_run_id}/model.onnx"
        model = ModelRegistryRepository(self.session).create_from_training(
            project_id=run.project_id,
            training_run_id=run.training_run_id,
            request=ModelImportRequest(
                project_id=run.project_id,
                name=request.training_plan.recommended_models[0].name,
                version=run.training_run_id,
                task_type=request.training_plan.task_type,
                framework="mock",
                artifact_uri=artifact_uri,
                manifest={
                    "model": {
                        "name": request.training_plan.recommended_models[0].name,
                        "version": run.training_run_id,
                        "task_type": request.training_plan.task_type.value,
                    }
                },
                metrics=run.metrics,
            ),
        )
        run.status = TrainingRunStatus.succeeded.value
        run.progress = 1.0
        run.artifact_uri = artifact_uri
        run.model_version_id = model.model_version_id
        run.logs = [*run.logs, "dry-run 训练完成并注册候选模型。"]

    def _execute_real_training(self, run: TrainingRunModel, request: TrainingRunCreate) -> None:
        dataset_model = self.session.get(DatasetVersionModel, run.dataset_version_id)
        if not dataset_model:
            raise NotFoundError("DatasetVersion", run.dataset_version_id)
        run.status = TrainingRunStatus.running.value
        run.progress = 0.15
        run.logs = [*run.logs, "真实训练启动。"]
        dataset_root, split_logs = DatasetRepository(self.session).prepare_for_training(
            run.dataset_version_id,
            run.training_run_id,
            request.training_plan.task_type,
            val_ratio=float(request.training_plan.hyperparameters.get("validation_ratio", 0.2)),
            seed=int(request.training_plan.hyperparameters.get("seed", 42)),
        )
        run.logs = [*run.logs, *split_logs]
        try:
            artifact, metrics, manifest, logs = TrainingRuntime().run(
                run_id=run.training_run_id,
                dataset_root=dataset_root,
                task_type=request.training_plan.task_type,
                plan=request.training_plan,
            )
            run.status = TrainingRunStatus.registering.value
            run.progress = 0.9
            run.logs = [*run.logs, *logs]
            run.metrics = metrics
            model = ModelRegistryRepository(self.session).create_from_training(
                project_id=run.project_id,
                training_run_id=run.training_run_id,
                request=ModelImportRequest(
                    project_id=run.project_id,
                    name=request.training_plan.recommended_models[0].name,
                    version=run.training_run_id,
                    task_type=request.training_plan.task_type,
                    framework=str(manifest.get("model", {}).get("framework", "torchvision")),
                    artifact_uri=str(artifact),
                    manifest=manifest,
                    metrics=metrics,
                ),
            )
            run.status = TrainingRunStatus.succeeded.value
            run.progress = 1.0
            run.artifact_uri = str(artifact)
            run.model_version_id = model.model_version_id
            run.logs = [*run.logs, "真实训练完成并注册候选模型。"]
        except Exception as exc:
            run.status = TrainingRunStatus.failed.value
            run.progress = 1.0
            run.error_message = str(exc)
            run.logs = [*run.logs, f"真实训练失败: {exc}"]

    def _mock_metrics(self, task_type: str) -> dict[str, float]:
        if task_type == "classification":
            return {"accuracy": 0.91, "macro_f1": 0.88, "defect_recall": 0.93, "false_pass_rate": 0.02}
        if task_type == "anomaly_detection":
            return {"auroc": 0.94, "aupr": 0.9, "threshold": 0.72}
        if task_type == "segmentation":
            return {"miou": 0.81, "dice": 0.86, "defect_recall": 0.9}
        return {"map50": 0.83, "map50_95": 0.66, "defect_recall": 0.92, "false_pass_rate": 0.015}

    def _to_schema(self, run: TrainingRunModel) -> TrainingRun:
        return TrainingRun(
            training_run_id=run.training_run_id,
            project_id=run.project_id,
            dataset_version_id=run.dataset_version_id,
            training_plan_id=run.training_plan_id,
            status=run.status,
            progress=run.progress,
            logs=run.logs,
            metrics=run.metrics,
            artifact_uri=run.artifact_uri,
            model_version_id=run.model_version_id,
            error_message=run.error_message,
            created_at=run.created_at,
            updated_at=run.updated_at,
        )


class InferenceRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditRepository(session)

    def create_threshold(self, request: ThresholdProfileCreate) -> ThresholdProfile:
        if not self.session.get(ProjectModel, request.project_id):
            raise NotFoundError("Project", request.project_id)
        model = ThresholdProfileModel(
            threshold_profile_id=new_id("threshold"),
            project_id=request.project_id,
            name=request.name,
            latency_mode=request.latency_mode.value,
            ok_release_threshold=request.ok_release_threshold,
            defect_alarm_threshold=request.defect_alarm_threshold,
            big_model_escalation_threshold=request.big_model_escalation_threshold,
            human_review_threshold=request.human_review_threshold,
            max_false_pass_rate=request.max_false_pass_rate,
            per_class_thresholds=request.per_class_thresholds,
            settings=request.settings,
        )
        self.session.add(model)
        self.audit.record(
            action="create_threshold_profile",
            resource_type="threshold_profile",
            resource_id=model.threshold_profile_id,
            payload=request.model_dump(mode="json"),
        )
        self.session.commit()
        return self._threshold_to_schema(model)

    def list_thresholds(self, project_id: str | None = None) -> list[ThresholdProfile]:
        stmt = select(ThresholdProfileModel)
        if project_id:
            stmt = stmt.where(ThresholdProfileModel.project_id == project_id)
        return [self._threshold_to_schema(row) for row in self.session.scalars(stmt).all()]

    def get_threshold(self, threshold_profile_id: str) -> ThresholdProfile:
        model = self.session.get(ThresholdProfileModel, threshold_profile_id)
        if not model:
            raise NotFoundError("ThresholdProfile", threshold_profile_id)
        return self._threshold_to_schema(model)

    def create_job(self, request: InferenceJobCreate) -> InferenceJob:
        if not self.session.get(ProjectModel, request.project_id):
            raise NotFoundError("Project", request.project_id)
        model_version = self.session.get(ModelVersionModel, request.model_version_id)
        if not model_version:
            raise NotFoundError("ModelVersion", request.model_version_id)
        threshold = self._resolve_threshold(request)
        image_paths = self._resolve_image_paths(request)
        classification_runtime = None
        classification_runtime_error = ""
        try:
            classification_runtime = self._load_classification_runtime(model_version)
        except Exception as exc:
            classification_runtime_error = f"真实分类模型加载失败: {exc}"
        job = InferenceJobModel(
            inference_job_id=new_id("infer"),
            project_id=request.project_id,
            model_version_id=request.model_version_id,
            status=InferenceJobStatus.running.value,
            total=len(image_paths),
            succeeded=0,
            failed=0,
        )
        self.session.add(job)
        self.session.flush()

        succeeded = 0
        failed = 0
        for image_uri in image_paths:
            try:
                if classification_runtime_error:
                    raise ValidationError(classification_runtime_error)
                result = (
                    self._classification_result(job, image_uri, threshold, classification_runtime)
                    if classification_runtime
                    else self._mock_result(job, image_uri, threshold)
                )
                self.session.add(result)
                succeeded += 1
                if result.routing_decision in {
                    RoutingDecision.create_review_task.value,
                    RoutingDecision.create_alert.value,
                }:
                    ReviewRepository(self.session).create_task(
                        project_id=job.project_id,
                        inference_result_id=result.inference_result_id,
                        reason=f"路由策略触发: {result.routing_decision}",
                        priority=int(result.risk_score * 100),
                    )
            except Exception as exc:  # pragma: no cover - defensive per-item failure path
                failed += 1
                self.session.add(
                    InferenceResultModel(
                        inference_result_id=new_id("res"),
                        inference_job_id=job.inference_job_id,
                        image_id=Path(image_uri).stem,
                        image_uri=image_uri,
                        decision=InspectionDecision.UNCERTAIN.value,
                        defects=[],
                        small_model_confidence=0.0,
                        risk_score=1.0,
                        routing_decision=RoutingDecision.create_review_task.value,
                        model_version_id=job.model_version_id,
                        threshold_profile_id=threshold.threshold_profile_id,
                        active_learning_candidate=True,
                        error_message=str(exc),
                    )
                )
        job.succeeded = succeeded
        job.failed = failed
        job.status = (
            InferenceJobStatus.succeeded.value
            if failed == 0
            else InferenceJobStatus.partially_failed.value
        )
        self.audit.record(
            action="create_inference_job",
            resource_type="inference_job",
            resource_id=job.inference_job_id,
            payload=request.model_dump(mode="json"),
        )
        self.session.commit()
        self.session.refresh(job)
        return self._job_to_schema(job)

    def list_jobs(self, project_id: str | None = None) -> list[InferenceJob]:
        stmt = select(InferenceJobModel).order_by(InferenceJobModel.created_at.desc())
        if project_id:
            stmt = stmt.where(InferenceJobModel.project_id == project_id)
        return [self._job_to_schema(row) for row in self.session.scalars(stmt).all()]

    def get_job(self, inference_job_id: str) -> InferenceJob:
        model = self.session.get(InferenceJobModel, inference_job_id)
        if not model:
            raise NotFoundError("InferenceJob", inference_job_id)
        return self._job_to_schema(model)

    def results(self, inference_job_id: str) -> list[InferenceResult]:
        if not self.session.get(InferenceJobModel, inference_job_id):
            raise NotFoundError("InferenceJob", inference_job_id)
        stmt = select(InferenceResultModel).where(
            InferenceResultModel.inference_job_id == inference_job_id
        )
        return [self._result_to_schema(row) for row in self.session.scalars(stmt).all()]

    def export(self, inference_job_id: str, fmt: str = "json") -> dict[str, str]:
        rows = [item.model_dump(mode="json") for item in self.results(inference_job_id)]
        output_dir = settings.data_dir / "exports"
        output_dir.mkdir(parents=True, exist_ok=True)
        if fmt == "csv":
            path = output_dir / f"{inference_job_id}.csv"
            with path.open("w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=sorted(rows[0].keys()) if rows else ["empty"])
                writer.writeheader()
                writer.writerows(rows)
        else:
            path = output_dir / f"{inference_job_id}.json"
            path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        self.audit.record(
            action="export_inference_results",
            resource_type="inference_job",
            resource_id=inference_job_id,
            payload={"format": fmt, "path": str(path)},
        )
        self.session.commit()
        return {"path": str(path), "format": fmt}

    def delete_job(self, inference_job_id: str) -> dict[str, Any]:
        job = self.session.get(InferenceJobModel, inference_job_id)
        if not job:
            raise NotFoundError("InferenceJob", inference_job_id)
        result_ids = [
            row[0]
            for row in self.session.execute(
                select(InferenceResultModel.inference_result_id).where(InferenceResultModel.inference_job_id == inference_job_id)
            ).all()
        ]
        task_ids: list[str] = []
        if result_ids:
            task_ids = [
                row[0]
                for row in self.session.execute(
                    select(ReviewTaskModel.review_task_id).where(ReviewTaskModel.inference_result_id.in_(result_ids))
                ).all()
            ]
        if task_ids:
            self.session.query(ReviewDecisionModel).filter(ReviewDecisionModel.review_task_id.in_(task_ids)).delete(synchronize_session=False)
            self.session.query(MemoryItemModel).filter(MemoryItemModel.source_ref.in_(task_ids)).delete(synchronize_session=False)
            self.session.query(ReviewTaskModel).filter(ReviewTaskModel.review_task_id.in_(task_ids)).delete(synchronize_session=False)
        if result_ids:
            self.session.query(InferenceResultModel).filter(InferenceResultModel.inference_result_id.in_(result_ids)).delete(synchronize_session=False)
        self.session.delete(job)
        self.audit.record(
            action="delete_inference_job",
            resource_type="inference_job",
            resource_id=inference_job_id,
            payload={"result_count": len(result_ids), "review_task_count": len(task_ids)},
        )
        self.session.commit()
        return {"inference_job_id": inference_job_id, "deleted_results": len(result_ids), "deleted_review_tasks": len(task_ids)}

    def delete_result(self, inference_result_id: str) -> dict[str, Any]:
        result = self.session.get(InferenceResultModel, inference_result_id)
        if not result:
            raise NotFoundError("InferenceResult", inference_result_id)
        job_id = result.inference_job_id
        task_ids = [
            row[0]
            for row in self.session.execute(
                select(ReviewTaskModel.review_task_id).where(ReviewTaskModel.inference_result_id == inference_result_id)
            ).all()
        ]
        if task_ids:
            self.session.query(ReviewDecisionModel).filter(ReviewDecisionModel.review_task_id.in_(task_ids)).delete(synchronize_session=False)
            self.session.query(MemoryItemModel).filter(MemoryItemModel.source_ref.in_(task_ids)).delete(synchronize_session=False)
            self.session.query(ReviewTaskModel).filter(ReviewTaskModel.review_task_id.in_(task_ids)).delete(synchronize_session=False)
        self.session.delete(result)
        job = self.session.get(InferenceJobModel, job_id)
        if job:
            remaining = self.session.scalars(select(InferenceResultModel).where(InferenceResultModel.inference_job_id == job_id)).all()
            job.total = len(remaining)
            job.succeeded = len([item for item in remaining if not item.error_message])
            job.failed = len([item for item in remaining if item.error_message])
        self.audit.record(
            action="delete_inference_result",
            resource_type="inference_result",
            resource_id=inference_result_id,
            payload={"review_task_count": len(task_ids)},
        )
        self.session.commit()
        return {"inference_result_id": inference_result_id, "deleted_review_tasks": len(task_ids)}

    def _resolve_threshold(self, request: InferenceJobCreate) -> ThresholdProfile:
        if request.threshold_profile_id:
            return self.get_threshold(request.threshold_profile_id)
        profiles = self.list_thresholds(request.project_id)
        if profiles:
            return profiles[0]
        return self.create_threshold(
            ThresholdProfileCreate(
                project_id=request.project_id,
                latency_mode=request.latency_mode,
            )
        )

    def _resolve_image_paths(self, request: InferenceJobCreate) -> list[str]:
        if request.image_paths:
            return request.image_paths
        if not request.input_uri:
            return []
        root = Path(request.input_uri)
        if root.is_dir():
            return [str(path) for path in sorted(root.rglob("*")) if path.suffix.lower() in IMAGE_SUFFIXES]
        return [request.input_uri]

    def _mock_result(
        self,
        job: InferenceJobModel,
        image_uri: str,
        threshold: ThresholdProfile,
    ) -> InferenceResultModel:
        value = int(hashlib.sha1(image_uri.encode("utf-8")).hexdigest()[:8], 16)
        confidence = round(0.45 + (value % 55) / 100, 3)
        risk_score = round(1.0 - confidence + ((value // 7) % 20) / 100, 3)
        predicted_label = self._predicted_label_for_job(job, value)
        decision = self._quality_decision(predicted_label, confidence, threshold)
        routing = routing_service.route(
            confidence=confidence,
            decision=decision,
            risk_score=min(1.0, risk_score),
            ood_score=((value // 11) % 100) / 100,
            memory_conflict_score=self._memory_conflict_score(job.project_id, Path(image_uri).name),
            threshold_profile=threshold,
        )
        return InferenceResultModel(
            inference_result_id=new_id("res"),
            inference_job_id=job.inference_job_id,
            image_id=Path(image_uri).stem,
            image_uri=image_uri,
            decision=decision.value,
            defects=[
                {
                    "label": predicted_label,
                    "confidence": confidence,
                    "source": "classification_label",
                }
            ],
            small_model_confidence=confidence,
            risk_score=min(1.0, risk_score),
            routing_decision=routing.value,
            model_version_id=job.model_version_id,
            threshold_profile_id=threshold.threshold_profile_id,
            active_learning_candidate=False,
        )

    def _load_classification_runtime(self, model_version: ModelVersionModel) -> dict[str, Any] | None:
        if model_version.task_type != TaskType.classification.value:
            return None
        artifact = Path(model_version.artifact_uri)
        if not artifact.exists() or artifact.suffix != ".pt":
            return None
        try:
            import torch
            from torchvision import models, transforms
        except ImportError as exc:
            raise ValidationError("真实分类推理需要安装 torch 和 torchvision。") from exc

        requested_device = (settings.training_device or "auto").lower()
        device = torch.device("cuda" if requested_device == "cuda" and torch.cuda.is_available() else "cpu")
        checkpoint = torch.load(artifact, map_location=device)
        classes = [str(item) for item in checkpoint.get("classes", []) if str(item).strip()]
        if not classes:
            classes = self._model_classes(model_version)
        if not classes:
            raise ValidationError("模型产物中没有类别列表，无法执行分类推理。")
        model_name = str(checkpoint.get("model_name") or model_version.name or "resnet18")
        model = self._classification_model_for_inference(model_name, len(classes), models, torch)
        model.load_state_dict(checkpoint["model_state_dict"])
        model.to(device)
        model.eval()
        image_size = int(model_version.manifest.get("model", {}).get("image_size", 224)) if isinstance(model_version.manifest, dict) else 224
        transform = transforms.Compose(
            [
                transforms.Resize((max(32, image_size), max(32, image_size))),
                transforms.ToTensor(),
                transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
            ]
        )
        return {
            "torch": torch,
            "model": model,
            "classes": classes,
            "device": device,
            "transform": transform,
        }

    def _classification_result(
        self,
        job: InferenceJobModel,
        image_uri: str,
        threshold: ThresholdProfile,
        runtime: dict[str, Any],
    ) -> InferenceResultModel:
        from PIL import Image

        torch = runtime["torch"]
        model = runtime["model"]
        classes = runtime["classes"]
        device = runtime["device"]
        transform = runtime["transform"]
        with Image.open(image_uri) as image:
            tensor = transform(image.convert("RGB")).unsqueeze(0).to(device)
        with torch.no_grad():
            logits = model(tensor)
            probabilities = torch.softmax(logits, dim=1)[0]
            confidence_tensor, index_tensor = probabilities.max(dim=0)
        confidence = round(float(confidence_tensor.item()), 4)
        predicted_label = str(classes[int(index_tensor.item())])
        risk_score = round(max(0.0, min(1.0, 1.0 - confidence)), 4)
        decision = self._quality_decision(predicted_label, confidence, threshold)
        routing = routing_service.route(
            confidence=confidence,
            decision=decision,
            risk_score=risk_score,
            ood_score=0.0,
            memory_conflict_score=self._memory_conflict_score(job.project_id, Path(image_uri).name),
            threshold_profile=threshold,
        )
        return InferenceResultModel(
            inference_result_id=new_id("res"),
            inference_job_id=job.inference_job_id,
            image_id=Path(image_uri).stem,
            image_uri=image_uri,
            decision=decision.value,
            defects=[
                {
                    "label": predicted_label,
                    "confidence": confidence,
                    "source": "trained_classification_model",
                }
            ],
            small_model_confidence=confidence,
            risk_score=risk_score,
            routing_decision=routing.value,
            model_version_id=job.model_version_id,
            threshold_profile_id=threshold.threshold_profile_id,
            active_learning_candidate=routing != RoutingDecision.accept,
        )

    def _classification_model_for_inference(self, name: str, num_classes: int, models: Any, torch: Any) -> Any:
        normalized = name.lower()
        if "mobilenet" in normalized:
            model = models.mobilenet_v3_small(weights=None)
            model.classifier[-1] = torch.nn.Linear(model.classifier[-1].in_features, num_classes)
            return model
        if "efficientnet-b4" in normalized or "efficientnet_b4" in normalized:
            model = models.efficientnet_b4(weights=None)
            model.classifier[-1] = torch.nn.Linear(model.classifier[-1].in_features, num_classes)
            return model
        if "efficientnet-b3" in normalized or "efficientnet_b3" in normalized:
            model = models.efficientnet_b3(weights=None)
            model.classifier[-1] = torch.nn.Linear(model.classifier[-1].in_features, num_classes)
            return model
        if "efficientnet-b2" in normalized or "efficientnet_b2" in normalized:
            model = models.efficientnet_b2(weights=None)
            model.classifier[-1] = torch.nn.Linear(model.classifier[-1].in_features, num_classes)
            return model
        if "efficientnet" in normalized:
            model = models.efficientnet_b0(weights=None)
            model.classifier[-1] = torch.nn.Linear(model.classifier[-1].in_features, num_classes)
            return model
        if "convnext-base" in normalized or "convnext_base" in normalized:
            model = models.convnext_base(weights=None)
            model.classifier[-1] = torch.nn.Linear(model.classifier[-1].in_features, num_classes)
            return model
        if "convnext-small" in normalized or "convnext_small" in normalized:
            model = models.convnext_small(weights=None)
            model.classifier[-1] = torch.nn.Linear(model.classifier[-1].in_features, num_classes)
            return model
        if "convnext" in normalized:
            model = models.convnext_tiny(weights=None)
            model.classifier[-1] = torch.nn.Linear(model.classifier[-1].in_features, num_classes)
            return model
        if "resnet50" in normalized:
            model = models.resnet50(weights=None)
            model.fc = torch.nn.Linear(model.fc.in_features, num_classes)
            return model
        model = models.resnet18(weights=None)
        model.fc = torch.nn.Linear(model.fc.in_features, num_classes)
        return model

    def _model_classes(self, model_version: ModelVersionModel) -> list[str]:
        manifest = model_version.manifest if isinstance(model_version.manifest, dict) else {}
        model_manifest = manifest.get("model") if isinstance(manifest.get("model"), dict) else {}
        manifest_classes = model_manifest.get("classes") if isinstance(model_manifest, dict) else None
        if isinstance(manifest_classes, list):
            return [str(label) for label in manifest_classes if str(label).strip()]
        return []

    def _predicted_label_for_job(self, job: InferenceJobModel, value: int) -> str:
        labels: list[str] = []
        model = self.session.get(ModelVersionModel, job.model_version_id)
        if model:
            labels = self._model_classes(model)

        if not labels:
            project = self.session.get(ProjectModel, job.project_id)
            if project and isinstance(project.labels, list):
                labels = [str(label) for label in project.labels if str(label).strip()]

        return labels[value % len(labels)] if labels else "unknown"

    def _quality_decision(
        self,
        predicted_label: str,
        confidence: float,
        threshold: ThresholdProfile,
    ) -> InspectionDecision:
        if confidence < threshold.human_review_threshold:
            return InspectionDecision.UNCERTAIN
        normalized = predicted_label.strip().lower()
        ok_labels = {"ok", "pass", "good", "normal", "none", "no_defect", "无缺陷", "正常", "合格", "良品"}
        return InspectionDecision.OK if normalized in ok_labels else InspectionDecision.NG

    def _memory_conflict_score(self, project_id: str, text: str) -> float:
        terms = {term.lower() for term in text.split() if term.strip()}
        stmt = select(MemoryItemModel).where(MemoryItemModel.project_id == project_id)
        for item in self.session.scalars(stmt).all():
            if not terms or terms & {term.lower() for term in item.content.split()}:
                return 0.35
        return 0.0

    def _threshold_to_schema(self, model: ThresholdProfileModel) -> ThresholdProfile:
        return ThresholdProfile(
            threshold_profile_id=model.threshold_profile_id,
            project_id=model.project_id,
            name=model.name,
            latency_mode=model.latency_mode,
            ok_release_threshold=model.ok_release_threshold,
            defect_alarm_threshold=model.defect_alarm_threshold,
            big_model_escalation_threshold=model.big_model_escalation_threshold,
            human_review_threshold=model.human_review_threshold,
            max_false_pass_rate=model.max_false_pass_rate,
            per_class_thresholds=model.per_class_thresholds,
            settings=model.settings,
        )

    def _job_to_schema(self, model: InferenceJobModel) -> InferenceJob:
        return InferenceJob(
            inference_job_id=model.inference_job_id,
            project_id=model.project_id,
            model_version_id=model.model_version_id,
            status=model.status,
            total=model.total,
            succeeded=model.succeeded,
            failed=model.failed,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    def _result_to_schema(self, model: InferenceResultModel) -> InferenceResult:
        return InferenceResult(
            inference_result_id=model.inference_result_id,
            inference_job_id=model.inference_job_id,
            image_id=model.image_id,
            image_uri=model.image_uri,
            decision=model.decision,
            defects=model.defects,
            small_model_confidence=model.small_model_confidence,
            big_model_confidence=model.big_model_confidence,
            risk_score=model.risk_score,
            routing_decision=model.routing_decision,
            model_version_id=model.model_version_id,
            threshold_profile_id=model.threshold_profile_id,
            final_decision=model.final_decision,
            active_learning_candidate=model.active_learning_candidate,
            error_message=model.error_message,
        )


class ReviewRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditRepository(session)

    def create_task(
        self,
        *,
        project_id: str,
        inference_result_id: str,
        reason: str,
        priority: int = 50,
    ) -> ReviewTaskModel:
        task = ReviewTaskModel(
            review_task_id=new_id("review"),
            project_id=project_id,
            inference_result_id=inference_result_id,
            reason=reason,
            priority=priority,
            status=ReviewStatus.pending.value,
        )
        self.session.add(task)
        self.audit.record(
            action="create_review_task",
            resource_type="review_task",
            resource_id=task.review_task_id,
            payload={"inference_result_id": inference_result_id, "reason": reason},
        )
        return task

    def list(self, project_id: str | None = None, status: str | None = None) -> list[ReviewTask]:
        stmt = select(ReviewTaskModel).order_by(ReviewTaskModel.created_at.desc())
        if project_id:
            stmt = stmt.where(ReviewTaskModel.project_id == project_id)
        if status:
            stmt = stmt.where(ReviewTaskModel.status == status)
        return [self._task_to_schema(row) for row in self.session.scalars(stmt).all()]

    def get(self, review_task_id: str) -> ReviewTask:
        model = self.session.get(ReviewTaskModel, review_task_id)
        if not model:
            raise NotFoundError("ReviewTask", review_task_id)
        return self._task_to_schema(model)

    def delete(self, review_task_id: str) -> dict[str, Any]:
        task = self.session.get(ReviewTaskModel, review_task_id)
        if not task:
            raise NotFoundError("ReviewTask", review_task_id)
        self.session.query(ReviewDecisionModel).filter(ReviewDecisionModel.review_task_id == review_task_id).delete(synchronize_session=False)
        self.session.query(MemoryItemModel).filter(MemoryItemModel.source_ref == review_task_id).delete(synchronize_session=False)
        self.session.delete(task)
        self.audit.record(
            action="delete_review_task",
            resource_type="review_task",
            resource_id=review_task_id,
        )
        self.session.commit()
        return {"review_task_id": review_task_id}

    def decide(self, review_task_id: str, request: ReviewDecisionCreate) -> ReviewDecision:
        task = self.session.get(ReviewTaskModel, review_task_id)
        if not task:
            raise NotFoundError("ReviewTask", review_task_id)
        decision = ReviewDecisionModel(
            review_decision_id=new_id("decision"),
            review_task_id=review_task_id,
            decision_type=request.decision_type.value,
            final_label=request.final_label,
            final_decision=request.final_decision,
            comment=request.comment,
            reviewer=request.reviewer,
        )
        self.session.add(decision)
        task.status = ReviewStatus.resolved.value
        task.resolved_at = utc_now()
        result = self.session.get(InferenceResultModel, task.inference_result_id)
        if result:
            result.final_decision = request.final_decision or result.decision
            result.active_learning_candidate = True
        if request.final_label or request.comment:
            self.session.add(
                MemoryItemModel(
                    memory_id=new_id("mem"),
                    project_id=task.project_id,
                    memory_type=MemoryType.case_memory.value,
                    content=f"复审结论: {request.final_label or request.final_decision}; {request.comment}",
                    defect_type=request.final_label,
                    source_ref=review_task_id,
                    expert_verified=True,
                    tags=["review", "active_learning"],
                    embedding_ref=f"mock://embedding/{new_id('emb')}",
                )
            )
        self.audit.record(
            action="submit_review_decision",
            resource_type="review_task",
            resource_id=review_task_id,
            payload=request.model_dump(mode="json"),
        )
        self.session.commit()
        self.session.refresh(decision)
        return self._decision_to_schema(decision)

    def _task_to_schema(self, model: ReviewTaskModel) -> ReviewTask:
        return ReviewTask(
            review_task_id=model.review_task_id,
            project_id=model.project_id,
            inference_result_id=model.inference_result_id,
            reason=model.reason,
            priority=model.priority,
            status=model.status,
            assigned_to=model.assigned_to,
            created_at=model.created_at,
            resolved_at=model.resolved_at,
        )

    def _decision_to_schema(self, model: ReviewDecisionModel) -> ReviewDecision:
        return ReviewDecision(
            review_decision_id=model.review_decision_id,
            review_task_id=model.review_task_id,
            decision_type=model.decision_type,
            final_label=model.final_label,
            final_decision=model.final_decision,
            comment=model.comment,
            reviewer=model.reviewer,
            created_at=model.created_at,
        )


class MemoryRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditRepository(session)

    def create(self, request: MemoryCreate) -> MemoryItem:
        if not self.session.get(ProjectModel, request.project_id):
            raise NotFoundError("Project", request.project_id)
        model = MemoryItemModel(
            memory_id=new_id("mem"),
            project_id=request.project_id,
            memory_type=request.memory_type.value,
            content=request.content,
            defect_type=request.defect_type,
            source_ref=request.source_ref,
            expert_verified=request.expert_verified,
            tags=request.tags,
            embedding_ref=f"mock://embedding/{new_id('emb')}",
        )
        self.session.add(model)
        self.audit.record(
            action="write_memory",
            resource_type="memory_item",
            resource_id=model.memory_id,
            payload=request.model_dump(mode="json"),
        )
        self.session.commit()
        self.session.refresh(model)
        return self._to_schema(model)

    def list(self, project_id: str | None = None) -> list[MemoryItem]:
        stmt = select(MemoryItemModel).order_by(MemoryItemModel.created_at.desc())
        if project_id:
            stmt = stmt.where(MemoryItemModel.project_id == project_id)
        return [self._to_schema(row) for row in self.session.scalars(stmt).all()]

    def search(self, request: MemorySearchRequest) -> list[MemorySearchHit]:
        stmt = select(MemoryItemModel).where(MemoryItemModel.project_id == request.project_id)
        if request.expert_verified_only:
            stmt = stmt.where(MemoryItemModel.expert_verified.is_(True))
        if request.defect_type:
            stmt = stmt.where(MemoryItemModel.defect_type == request.defect_type)
        terms = {term.lower() for term in request.query_text.split() if term.strip()}
        hits: list[MemorySearchHit] = []
        for row in self.session.scalars(stmt).all():
            item = self._to_schema(row)
            content_terms = {term.lower() for term in item.content.split()}
            overlap = len(terms & content_terms)
            bonus = 1 if request.query_text and request.query_text in item.content else 0
            score = min(1.0, 0.2 + 0.2 * overlap + 0.3 * bonus + (0.1 if item.expert_verified else 0))
            if score > 0.2 or not terms:
                hits.append(MemorySearchHit(item=item, relevance_score=round(score, 3)))
        hits = sorted(hits, key=lambda hit: hit.relevance_score, reverse=True)[: request.top_k]
        self.audit.record(
            action="search_memory",
            resource_type="memory_item",
            resource_id=request.project_id,
            payload=request.model_dump(mode="json") | {"hits": len(hits)},
        )
        self.session.commit()
        return hits

    def delete(self, memory_id: str) -> dict[str, Any]:
        model = self.session.get(MemoryItemModel, memory_id)
        if not model:
            raise NotFoundError("MemoryItem", memory_id)
        self.session.delete(model)
        self.audit.record(
            action="delete_memory_item",
            resource_type="memory_item",
            resource_id=memory_id,
        )
        self.session.commit()
        return {"memory_id": memory_id}

    def _to_schema(self, model: MemoryItemModel) -> MemoryItem:
        return MemoryItem(
            memory_id=model.memory_id,
            project_id=model.project_id,
            memory_type=model.memory_type,
            content=model.content,
            defect_type=model.defect_type,
            source_ref=model.source_ref,
            expert_verified=model.expert_verified,
            tags=model.tags,
            embedding_ref=model.embedding_ref,
            created_at=model.created_at,
        )


class ReportRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditRepository(session)

    def create(self, request: ReportCreate) -> ReportJob:
        if not self.session.get(ProjectModel, request.project_id):
            raise NotFoundError("Project", request.project_id)
        results = self._project_results(request.project_id)
        review_tasks = self.session.scalars(
            select(ReviewTaskModel).where(ReviewTaskModel.project_id == request.project_id)
        ).all()
        memory_count = (
            self.session.scalar(
                select(func.count())
                .select_from(MemoryItemModel)
                .where(MemoryItemModel.project_id == request.project_id)
            )
            or 0
        )
        summary = {
            "inference_results": len(results),
            "ng_or_uncertain": sum(1 for row in results if row.decision != InspectionDecision.OK.value),
            "review_tasks": len(review_tasks),
            "memory_items": int(memory_count),
        }
        chart_data = {"decision_counts": self._count_by(results, "decision")}
        factual_narrative = (
            f"本报告基于平台事实表生成：共统计 {summary['inference_results']} 条推理结果，"
            f"其中 NG 或不确定样本 {summary['ng_or_uncertain']} 条，"
            f"复审任务 {summary['review_tasks']} 条，经验记忆条目 {summary['memory_items']} 条。"
        )
        source = "local-rule"
        try:
            prompt = json.dumps(
                {
                    "task": "请基于平台事实生成质量报告正文，只返回中文报告正文，不要 Markdown 表格。",
                    "request": request.model_dump(mode="json"),
                    "facts": {
                        "summary": summary,
                        "chart_data": chart_data,
                        "sample_results": [
                            {
                                "image_id": row.image_id,
                                "decision": row.decision,
                                "risk_score": row.risk_score,
                                "routing_decision": row.routing_decision,
                                "defects": row.defects,
                            }
                            for row in results[:20]
                        ],
                        "review_tasks": [
                            {"review_task_id": task.review_task_id, "status": task.status, "reason": task.reason}
                            for task in review_tasks[:20]
                        ],
                    },
                    "constraints": [
                        "只能基于 facts 中的事实数据撰写，不允许编造未出现的指标。",
                        "如果数据不足，必须明确写出缺口和下一步采集建议。",
                        "结构包含结论、推理概况、复审风险、记忆沉淀和后续动作。",
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
            narrative, provider, _ = LLMProviderConfigRepository(self.session).call(
                prompt=prompt,
                system_prompt=AgentSettingRepository(self.session).prompt(
                    "report_agent",
                    "你是质量报告智能体。必须基于事实数据生成结构清晰、结论先行、可追溯的中文质检报告。",
                ),
                task_type="report_agent:quality_report",
                project_id=request.project_id,
                preferred_provider="deepseek",
                agent_key="report_agent",
                allow_fallback=False,
            )
            source = f"{provider.provider}/{provider.model_name}" if provider else "report_agent"
        except Exception as exc:
            if not request.allow_rule_fallback:
                raise ValidationError(f"报告智能体未响应：{exc}") from exc
            narrative = factual_narrative
            summary["source_warning"] = f"报告智能体未响应，已按用户确认使用事实模板：{exc}"
        summary["source"] = source
        model = ReportJobModel(
            report_job_id=new_id("report"),
            project_id=request.project_id,
            status=ReportJobStatus.succeeded.value,
            report_type=request.report_type,
            summary=summary,
            chart_data=chart_data,
            narrative=narrative,
        )
        self.session.add(model)
        self.session.flush()
        model.artifact_uri = self._write_artifact(model, request.format)
        self.audit.record(
            action="create_report",
            resource_type="report_job",
            resource_id=model.report_job_id,
            payload=request.model_dump(mode="json"),
        )
        self.session.commit()
        self.session.refresh(model)
        return self._to_schema(model)

    def list(self, project_id: str | None = None) -> list[ReportJob]:
        stmt = select(ReportJobModel).order_by(ReportJobModel.created_at.desc())
        if project_id:
            stmt = stmt.where(ReportJobModel.project_id == project_id)
        return [self._to_schema(row) for row in self.session.scalars(stmt).all()]

    def get(self, report_job_id: str) -> ReportJob:
        model = self.session.get(ReportJobModel, report_job_id)
        if not model:
            raise NotFoundError("ReportJob", report_job_id)
        return self._to_schema(model)

    def delete(self, report_job_id: str) -> dict[str, Any]:
        model = self.session.get(ReportJobModel, report_job_id)
        if not model:
            raise NotFoundError("ReportJob", report_job_id)
        artifact = Path(model.artifact_uri) if model.artifact_uri else None
        self.session.delete(model)
        self.audit.record(
            action="delete_report_job",
            resource_type="report_job",
            resource_id=report_job_id,
        )
        self.session.commit()
        removed_artifact = False
        if artifact and artifact.exists():
            try:
                if artifact.resolve().is_relative_to(settings.data_dir.resolve()):
                    artifact.unlink(missing_ok=True)
                    removed_artifact = True
            except OSError:
                removed_artifact = False
        return {"report_job_id": report_job_id, "removed_artifact": removed_artifact}

    def _project_results(self, project_id: str) -> list[InferenceResultModel]:
        stmt = (
            select(InferenceResultModel)
            .join(InferenceJobModel, InferenceJobModel.inference_job_id == InferenceResultModel.inference_job_id)
            .where(InferenceJobModel.project_id == project_id)
        )
        return list(self.session.scalars(stmt).all())

    def _count_by(self, rows: list[InferenceResultModel], attr: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for row in rows:
            key = str(getattr(row, attr))
            counts[key] = counts.get(key, 0) + 1
        return counts

    def _write_artifact(self, report: ReportJobModel, fmt: str) -> str:
        output_dir = settings.data_dir / "reports"
        output_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "report_job_id": report.report_job_id,
            "project_id": report.project_id,
            "status": report.status,
            "report_type": report.report_type,
            "summary": report.summary,
            "chart_data": report.chart_data,
            "narrative": report.narrative,
        }
        if fmt == "json":
            path = output_dir / f"{report.report_job_id}.json"
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            path = output_dir / f"{report.report_job_id}.html"
            path.write_text(
                "<!doctype html><meta charset='utf-8'>"
                f"<h1>{report.report_type}</h1><p>{report.narrative}</p>"
                f"<pre>{json.dumps(report.summary, ensure_ascii=False, indent=2)}</pre>",
                encoding="utf-8",
            )
        return str(path)

    def _to_schema(self, model: ReportJobModel) -> ReportJob:
        return ReportJob(
            report_job_id=model.report_job_id,
            project_id=model.project_id,
            status=model.status,
            report_type=model.report_type,
            summary=model.summary,
            chart_data=model.chart_data,
            narrative=model.narrative,
            artifact_uri=model.artifact_uri,
            error_message=model.error_message,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )


class AgentSettingRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditRepository(session)

    def list(self) -> list[AgentSetting]:
        return [self.get(agent_key) for agent_key in AGENT_SETTING_DEFAULTS]

    def get(self, agent_key: str) -> AgentSetting:
        if agent_key not in AGENT_SETTING_DEFAULTS:
            raise NotFoundError("AgentSetting", agent_key)
        model = self.session.get(AgentSettingModel, agent_key)
        return self._to_schema(agent_key, model)

    def upsert(self, agent_key: str, request: AgentSettingUpdate) -> AgentSetting:
        if agent_key not in AGENT_SETTING_DEFAULTS:
            raise NotFoundError("AgentSetting", agent_key)
        if request.provider_config_id and not self.session.get(LLMProviderConfigModel, request.provider_config_id):
            raise NotFoundError("LLMProviderConfig", request.provider_config_id)
        runtime_type = (request.runtime_type or "api").strip().lower()
        if runtime_type not in {"api", "local_fastapi", "local_model"}:
            raise ValidationError("智能体运行方式仅支持 api、local_fastapi 或 local_model。")
        model = self.session.get(AgentSettingModel, agent_key)
        if not model:
            model = AgentSettingModel(agent_key=agent_key)
            self.session.add(model)
        model.provider_config_id = request.provider_config_id
        model.runtime_type = runtime_type
        model.local_service_type = request.local_service_type.strip()
        model.local_base_url = request.local_base_url.strip()
        model.local_model_name = request.local_model_name.strip()
        model.local_model_path = request.local_model_path.strip()
        model.system_prompt = request.system_prompt or AGENT_SETTING_DEFAULTS[agent_key]["system_prompt"]
        model.enabled = request.enabled
        model.notes = request.notes
        self.audit.record(
            action="upsert_agent_setting",
            resource_type="agent_setting",
            resource_id=agent_key,
            payload=request.model_dump(mode="json"),
        )
        self.session.commit()
        self.session.refresh(model)
        return self._to_schema(agent_key, model)

    def prompt(self, agent_key: str, fallback: str | None = None) -> str:
        if agent_key not in AGENT_SETTING_DEFAULTS:
            return fallback or ""
        model = self.session.get(AgentSettingModel, agent_key)
        if model and model.enabled and model.system_prompt.strip():
            return model.system_prompt
        return fallback or AGENT_SETTING_DEFAULTS[agent_key]["system_prompt"]

    def provider_config_id(self, agent_key: str) -> str | None:
        model = self.session.get(AgentSettingModel, agent_key)
        if model and model.enabled and model.runtime_type == "api" and model.provider_config_id:
            return model.provider_config_id
        return None

    def status(self, agent_key: str) -> AgentRuntimeStatus:
        return self._status_from_schema(self.get(agent_key))

    def list_statuses(self) -> list[AgentRuntimeStatus]:
        return [self.status(agent_key) for agent_key in AGENT_SETTING_DEFAULTS]

    def management_export(self) -> list[AgentManagementExportItem]:
        return [self._management_export_item(agent_key) for agent_key in AGENT_SETTING_DEFAULTS]

    def _management_export_item(self, agent_key: str) -> AgentManagementExportItem:
        setting = self.get(agent_key)
        status = self.status(agent_key)
        suggested_status = "running"
        if status.status in {"disabled", "not_configured"}:
            suggested_status = status.status
        task_type = self._management_task_type(agent_key)
        return AgentManagementExportItem(
            agent_key=agent_key,
            agent_name=setting.display_name,
            description=setting.description,
            default_parameters={
                "runtime_type": setting.runtime_type,
                "temperature": "由所绑定模型 API 配置决定",
                "allow_rule_fallback": False,
                "task_type": task_type,
                "business_endpoint": self._management_business_endpoint(agent_key),
            },
            api_endpoint="{BACKEND_BASE_URL}/api/v1/agents/tasks",
            suggested_initial_status=suggested_status,
        )

    def _management_task_type(self, agent_key: str) -> str:
        return {
            "training_plan_agent": "training_plan",
            "big_model_plan_agent": "big_model_plan",
            "vision_expert_agent": "vision_expert_review",
            "report_agent": "task_report",
        }.get(agent_key, "")

    def _management_business_endpoint(self, agent_key: str) -> str:
        return {
            "training_plan_agent": "POST {BACKEND_BASE_URL}/api/v1/agents/tasks",
            "small_model_training_agent": "POST {BACKEND_BASE_URL}/api/v1/training/environment-check; POST {BACKEND_BASE_URL}/api/v1/training/runs",
            "dataset_config_agent": "POST {BACKEND_BASE_URL}/api/v1/datasets/{dataset_version_id}/config-plan",
            "big_model_plan_agent": "POST {BACKEND_BASE_URL}/api/v1/agents/tasks; POST {BACKEND_BASE_URL}/api/v1/training/big-model-plan",
            "model_pull_agent": "POST {BACKEND_BASE_URL}/api/v1/training/model-tasks",
            "model_finetune_agent": "POST {BACKEND_BASE_URL}/api/v1/training/prepare-finetune-package; POST {BACKEND_BASE_URL}/api/v1/training/model-tasks",
            "vision_expert_agent": "POST {BACKEND_BASE_URL}/api/v1/agents/tasks",
            "report_agent": "POST {BACKEND_BASE_URL}/api/v1/reports",
            "review_reflection_agent": "POST {BACKEND_BASE_URL}/api/v1/review/tasks/{review_task_id}/decision",
            "experience_management_agent": "POST {BACKEND_BASE_URL}/api/v1/memory/search",
        }.get(agent_key, "POST {BACKEND_BASE_URL}/api/v1/agents/tasks")

    def _status_from_schema(self, setting: AgentSetting) -> AgentRuntimeStatus:
        status = "ready"
        message = "智能体已启用。"
        default_model: LLMProviderConfigModel | None = None
        if not setting.enabled:
            status = "disabled"
            message = "智能体已停用。"
        elif setting.runtime_type == "api":
            if setting.provider_config_id:
                message = f"使用模型 API：{setting.provider_name or setting.provider_config_id}。"
            else:
                default_model = LLMProviderConfigRepository(self.session).default_model()
                if default_model:
                    status = "default_ready"
                    message = f"未单独绑定，运行时使用默认模型 API：{default_model.name} / {default_model.provider} / {default_model.model_name}。"
                else:
                    status = "fallback"
                    message = "未绑定模型 API，也未设置可用默认模型；运行时会使用本地规则回退。"
        elif setting.runtime_type == "local_fastapi":
            if setting.local_base_url:
                message = f"使用本地 FastAPI 服务：{setting.local_base_url}。"
            else:
                status = "not_configured"
                message = "已选择本地 FastAPI，但未填写服务地址。"
        elif setting.runtime_type == "local_model":
            if setting.local_model_path or setting.local_model_name:
                message = f"使用本地模型：{setting.local_model_name or setting.local_model_path}。"
            else:
                status = "not_configured"
                message = "已选择本地模型，但未填写模型名或模型路径。"
        return AgentRuntimeStatus(
            agent_key=setting.agent_key,
            display_name=setting.display_name,
            enabled=setting.enabled,
            status=status,
            runtime_type=setting.runtime_type,
            message=message,
            provider_config_id=(
                setting.provider_config_id
                if setting.provider_config_id
                else (default_model.config_id if setting.runtime_type == "api" and default_model else None)
            ),
            provider_name=(
                setting.provider_name
                if setting.provider_name
                else (
                    f"{default_model.name} / {default_model.provider} / {default_model.model_name}"
                    if setting.runtime_type == "api" and default_model
                    else None
                )
            ),
            local_service_type=setting.local_service_type,
            local_base_url=setting.local_base_url,
            local_model_name=setting.local_model_name,
            local_model_path=setting.local_model_path,
        )

    def _to_schema(self, agent_key: str, model: AgentSettingModel | None) -> AgentSetting:
        defaults = AGENT_SETTING_DEFAULTS[agent_key]
        provider_name = None
        provider_config_id = model.provider_config_id if model else None
        if provider_config_id:
            provider = self.session.get(LLMProviderConfigModel, provider_config_id)
            if provider:
                provider_name = f"{provider.name} / {provider.provider} / {provider.model_name}"
        return AgentSetting(
            agent_key=agent_key,
            display_name=defaults["display_name"],
            description=defaults["description"],
            provider_config_id=provider_config_id,
            provider_name=provider_name,
            runtime_type=model.runtime_type if model else "api",
            local_service_type=model.local_service_type if model else "",
            local_base_url=model.local_base_url if model else "",
            local_model_name=model.local_model_name if model else "",
            local_model_path=model.local_model_path if model else "",
            system_prompt=(model.system_prompt if model and model.system_prompt else defaults["system_prompt"]),
            enabled=model.enabled if model else True,
            notes=model.notes if model else "",
            created_at=model.created_at if model else None,
            updated_at=model.updated_at if model else None,
        )


class LLMProviderConfigRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditRepository(session)

    def create(self, request: LLMProviderConfigCreate) -> LLMProviderConfig:
        self._validate(request.name, request.provider, request.model_name)
        if request.is_default:
            self._clear_default()
        model = LLMProviderConfigModel(
            config_id=new_id("llm"),
            name=request.name.strip(),
            provider=request.provider.strip().lower(),
            model_name=request.model_name.strip(),
            base_url=(request.base_url or "").strip() or llm_gateway.default_base_url(request.provider.strip().lower()),
            # The legacy api_key column remains only for backward-compatible schema migration.
            # New credentials are never written to it.
            api_key="",
            api_key_encrypted=llm_secret_cipher.encrypt(request.api_key),
            enabled=request.enabled,
            is_default=request.is_default,
            monthly_budget_cny=max(0.0, float(request.monthly_budget_cny)),
            used_budget_cny=0.0,
            notes=request.notes.strip(),
        )
        self.session.add(model)
        self.audit.record(
            action="create_llm_provider_config",
            resource_type="llm_provider_config",
            resource_id=model.config_id,
            payload={**request.model_dump(mode="json"), "api_key": "***"},
        )
        self.session.commit()
        self.session.refresh(model)
        return self._to_schema(model)

    def list(self) -> list[LLMProviderConfig]:
        stmt = select(LLMProviderConfigModel).order_by(
            LLMProviderConfigModel.is_default.desc(),
            LLMProviderConfigModel.created_at.desc(),
        )
        return [self._to_schema(row) for row in self.session.scalars(stmt).all()]

    def get(self, config_id: str) -> LLMProviderConfig:
        model = self._get_model(config_id)
        return self._to_schema(model)

    def update(self, config_id: str, request: LLMProviderConfigUpdate) -> LLMProviderConfig:
        model = self._get_model(config_id)
        payload = request.model_dump(exclude_unset=True)
        if "name" in payload:
            model.name = str(payload["name"]).strip()
        if "provider" in payload:
            model.provider = str(payload["provider"]).strip().lower()
        if "model_name" in payload:
            model.model_name = str(payload["model_name"]).strip()
        if "base_url" in payload:
            model.base_url = (str(payload["base_url"] or "").strip() or llm_gateway.default_base_url(model.provider))
        if "api_key" in payload and payload["api_key"] is not None:
            value = str(payload["api_key"]).strip()
            if value:
                model.api_key_encrypted = llm_secret_cipher.encrypt(value)
                model.api_key = ""
        if "enabled" in payload:
            model.enabled = bool(payload["enabled"])
        if "is_default" in payload:
            model.is_default = bool(payload["is_default"])
            if model.is_default:
                self._clear_default(except_config_id=config_id)
        if "monthly_budget_cny" in payload:
            model.monthly_budget_cny = max(0.0, float(payload["monthly_budget_cny"] or 0))
        if "notes" in payload:
            model.notes = str(payload["notes"] or "").strip()
        self._validate(model.name, model.provider, model.model_name)
        self.audit.record(
            action="update_llm_provider_config",
            resource_type="llm_provider_config",
            resource_id=config_id,
            payload={**payload, "api_key": "***" if "api_key" in payload else None},
        )
        self.session.commit()
        self.session.refresh(model)
        return self._to_schema(model)

    def delete(self, config_id: str) -> dict[str, Any]:
        model = self._get_model(config_id)
        for setting in self.session.scalars(
            select(AgentSettingModel).where(AgentSettingModel.provider_config_id == config_id)
        ).all():
            setting.provider_config_id = None
        self.session.query(LLMUsageEventModel).filter(LLMUsageEventModel.config_id == config_id).delete(
            synchronize_session=False
        )
        self.session.delete(model)
        self.audit.record(
            action="delete_llm_provider_config",
            resource_type="llm_provider_config",
            resource_id=config_id,
        )
        self.session.commit()
        return {"config_id": config_id}

    def test(self, config_id: str, prompt: str) -> LLMProviderTestResult:
        model = self._get_model(config_id)
        try:
            result = llm_gateway.chat(
                config=self._call_config(model),
                system_prompt="你是工业视觉质检平台的模型 API 连通性测试助手。请简短回答。",
                user_prompt=prompt,
                require_real=True,
            )
            self._record_usage(model, None, "connection_test", result.prompt_tokens, result.completion_tokens, result.estimated_cost_cny)
            self.session.commit()
            return LLMProviderTestResult(ok=True, reply=result.text, estimated_cost_cny=result.estimated_cost_cny)
        except Exception as exc:
            return LLMProviderTestResult(ok=False, reply="", error=str(exc))

    def default_model(self, config_id: str | None = None, preferred_provider: str | None = None) -> LLMProviderConfigModel | None:
        if config_id:
            model = self.session.get(LLMProviderConfigModel, config_id)
            if model and model.enabled:
                return model
            return None
        if preferred_provider:
            preferred_stmt = (
                select(LLMProviderConfigModel)
                .where(
                    LLMProviderConfigModel.enabled.is_(True),
                    LLMProviderConfigModel.provider == preferred_provider,
                )
                .order_by(LLMProviderConfigModel.is_default.desc(), LLMProviderConfigModel.created_at.desc())
            )
            preferred = self.session.scalars(preferred_stmt).first()
            if preferred:
                return preferred
        stmt = (
            select(LLMProviderConfigModel)
            .where(LLMProviderConfigModel.enabled.is_(True))
            .order_by(LLMProviderConfigModel.is_default.desc(), LLMProviderConfigModel.created_at.desc())
        )
        return self.session.scalars(stmt).first()

    def call(
        self,
        *,
        prompt: str,
        system_prompt: str,
        task_type: str,
        project_id: str | None = None,
        config_id: str | None = None,
        preferred_provider: str | None = None,
        agent_key: str | None = None,
        allow_fallback: bool = True,
    ) -> tuple[str, LLMProviderConfigModel | None, float]:
        agent_status: AgentRuntimeStatus | None = None
        if agent_key:
            agent_status = AgentSettingRepository(self.session).status(agent_key)
            if agent_status.status in {"disabled", "not_configured"}:
                if not allow_fallback:
                    raise ValidationError(f"智能体不可用：{agent_status.message}")
                fallback = llm_gateway.chat(
                    config=None,
                    system_prompt=system_prompt,
                    user_prompt=f"{prompt}\n\n智能体状态：{agent_status.message}",
                )
                return f"{fallback.text}\n\n智能体未使用外部模型：{agent_status.message}", None, 0.0
        if not config_id and agent_key:
            config_id = AgentSettingRepository(self.session).provider_config_id(agent_key)
        if agent_status and agent_status.runtime_type in {"local_fastapi", "local_model"}:
            if not allow_fallback:
                raise ValidationError(f"当前智能体配置为{agent_status.runtime_type}，尚未接入可调用的本地推理接口：{agent_status.message}")
            fallback = llm_gateway.chat(
                config=None,
                system_prompt=system_prompt,
                user_prompt=f"{prompt}\n\n智能体状态：{agent_status.message}",
            )
            return f"{fallback.text}\n\n当前智能体配置为{agent_status.runtime_type}，已记录配置并使用本地规则回退：{agent_status.message}", None, 0.0
        model = self.default_model(config_id, preferred_provider)
        try:
            result = llm_gateway.chat(
                config=self._call_config(model) if model else None,
                system_prompt=system_prompt,
                user_prompt=prompt,
                require_real=not allow_fallback,
            )
            if model:
                self._record_usage(model, project_id, task_type, result.prompt_tokens, result.completion_tokens, result.estimated_cost_cny)
            return result.text, model, result.estimated_cost_cny
        except Exception as exc:
            if not allow_fallback:
                raise
            fallback = llm_gateway.chat(config=None, system_prompt=system_prompt, user_prompt=f"{prompt}\n\n调用失败: {exc}")
            return f"{fallback.text}\n\n模型 API 调用失败，已回退本地规则：{exc}", model, 0.0

    def _record_usage(
        self,
        model: LLMProviderConfigModel,
        project_id: str | None,
        task_type: str,
        prompt_tokens: int,
        completion_tokens: int,
        estimated_cost_cny: float,
    ) -> None:
        model.used_budget_cny = float(model.used_budget_cny or 0) + estimated_cost_cny
        self.session.add(
            LLMUsageEventModel(
                usage_event_id=new_id("usage"),
                config_id=model.config_id,
                project_id=project_id,
                task_type=task_type,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                estimated_cost_cny=estimated_cost_cny,
            )
        )

    def _get_model(self, config_id: str) -> LLMProviderConfigModel:
        model = self.session.get(LLMProviderConfigModel, config_id)
        if not model:
            raise NotFoundError("LLMProviderConfig", config_id)
        return model

    def _clear_default(self, except_config_id: str | None = None) -> None:
        stmt = select(LLMProviderConfigModel).where(LLMProviderConfigModel.is_default.is_(True))
        for row in self.session.scalars(stmt).all():
            if row.config_id != except_config_id:
                row.is_default = False

    def _validate(self, name: str, provider: str, model_name: str) -> None:
        if not name.strip():
            raise ValidationError("配置名称不能为空。")
        if provider.strip().lower() not in {"deepseek", "qwen", "openai", "gpt", "custom"}:
            raise ValidationError("供应商仅支持 deepseek、qwen、openai/gpt 或 custom。")
        if not model_name.strip():
            raise ValidationError("模型名称不能为空。")

    def _call_config(self, model: LLMProviderConfigModel) -> LLMCallConfig:
        return LLMCallConfig(
            provider=model.provider,
            model_name=model.model_name,
            api_key=llm_secret_cipher.decrypt(model.api_key_encrypted),
            base_url=model.base_url,
        )

    def _key_status(self, model: LLMProviderConfigModel) -> str:
        if llm_secret_cipher.is_encrypted(model.api_key_encrypted):
            return "ready"
        if model.api_key_encrypted == "legacy:v1:needs-reentry":
            return "needs_key_reentry"
        if model.api_key:
            return "needs_key_reentry"
        return "missing"

    def _to_schema(self, model: LLMProviderConfigModel) -> LLMProviderConfig:
        used = float(model.used_budget_cny or 0)
        budget = float(model.monthly_budget_cny or 0)
        remaining = max(0.0, budget - used) if budget else 0.0
        quota_percent = min(1.0, used / budget) if budget else 0.0
        return LLMProviderConfig(
            config_id=model.config_id,
            name=model.name,
            provider=model.provider,
            model_name=model.model_name,
            base_url=model.base_url,
            masked_api_key="已加密保存" if self._key_status(model) == "ready" else "需要重新配置",
            key_status=self._key_status(model),
            enabled=model.enabled,
            is_default=model.is_default,
            monthly_budget_cny=round(budget, 4),
            used_budget_cny=round(used, 4),
            remaining_budget_cny=round(remaining, 4),
            quota_percent=round(quota_percent, 4),
            notes=model.notes,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )


class AgentTaskRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditRepository(session)

    def execute(self, request: AgentTaskRequest) -> AgentTask:
        title = request.title.strip() or self._task_title(request.task_type)
        task = AgentTaskModel(
            task_id=new_id("task"),
            project_id=request.project_id,
            task_type=request.task_type,
            title=title,
            status="running",
            steps=self._task_steps(request.task_type),
            result={},
            provider_config_id=request.provider_config_id,
        )
        self.session.add(task)
        self.session.flush()
        try:
            prompt = self._build_prompt(request)
            text, model, cost = LLMProviderConfigRepository(self.session).call(
                prompt=prompt,
                system_prompt=AgentSettingRepository(self.session).prompt(
                    self._agent_key(request.task_type),
                    "你是工业视觉质检智能体的任务编排中枢。输出必须面向工程落地，包含执行步骤、风险、验收标准和下一步建议。",
                ),
                task_type=request.task_type,
                project_id=request.project_id,
                config_id=request.provider_config_id,
                agent_key=self._agent_key(request.task_type),
                allow_fallback=request.allow_rule_fallback,
            )
            task.provider_config_id = model.config_id if model else request.provider_config_id
            task.status = "succeeded"
            task.result = {
                "content": text,
                "estimated_cost_cny": cost,
                "provider": model.provider if model else "mock",
                "model": model.model_name if model else "mock-local",
            }
        except Exception as exc:
            task.status = "failed"
            task.error = str(exc)
            task.result = {"content": f"任务执行失败：{exc}"}
            if not request.allow_rule_fallback:
                self.session.commit()
                raise ValidationError(f"智能体任务未响应：{exc}") from exc
        self.audit.record(
            action="execute_agent_task",
            resource_type="agent_task",
            resource_id=task.task_id,
            payload=request.model_dump(mode="json"),
        )
        self.session.commit()
        self.session.refresh(task)
        return self._to_schema(task)

    def list(self, project_id: str | None = None) -> list[AgentTask]:
        stmt = select(AgentTaskModel).order_by(AgentTaskModel.created_at.desc())
        if project_id:
            stmt = stmt.where(AgentTaskModel.project_id == project_id)
        return [self._to_schema(row) for row in self.session.scalars(stmt).all()]

    def get(self, task_id: str) -> AgentTask:
        model = self.session.get(AgentTaskModel, task_id)
        if not model:
            raise NotFoundError("AgentTask", task_id)
        return self._to_schema(model)

    def _build_prompt(self, request: AgentTaskRequest) -> str:
        project_payload: dict[str, Any] = {}
        if request.project_id:
            project = self.session.get(ProjectModel, request.project_id)
            if project:
                project_payload = {
                    "project": {
                        "name": project.name,
                        "task_type": project.task_type,
                        "object_type": project.object_type,
                        "labels": project.labels,
                    },
                    "datasets": [
                        {
                            "name": row.name,
                            "status": row.status,
                            "labels": row.labels,
                            "source_uri": row.source_uri,
                        }
                        for row in self.session.scalars(
                            select(DatasetVersionModel)
                            .where(DatasetVersionModel.project_id == request.project_id)
                            .order_by(DatasetVersionModel.created_at.desc())
                            .limit(3)
                        ).all()
                    ],
                    "training_runs": [
                        {
                            "status": row.status,
                            "progress": row.progress,
                            "metrics": row.metrics,
                            "error_message": row.error_message,
                        }
                        for row in self.session.scalars(
                            select(TrainingRunModel)
                            .where(TrainingRunModel.project_id == request.project_id)
                            .order_by(TrainingRunModel.created_at.desc())
                            .limit(5)
                        ).all()
                    ],
                }
        return json.dumps(
            {
                "task_type": request.task_type,
                "user_requirement": request.user_requirement,
                "context": request.context,
                **project_payload,
            },
            ensure_ascii=False,
            indent=2,
        )

    def _task_title(self, task_type: str) -> str:
        return {
            "task_report": "任务报告",
            "plan_schedule": "方案安排",
            "vision_expert_review": "视觉专家评审",
            "training_plan": "训练方案",
            "big_model_plan": "大模型微调方案",
        }.get(task_type, "智能体任务")

    def _agent_key(self, task_type: str) -> str:
        if task_type == "training_plan":
            return "training_plan_agent"
        if task_type == "big_model_plan":
            return "big_model_plan_agent"
        if task_type == "task_report":
            return "report_agent"
        if task_type == "plan_schedule":
            return "training_plan_agent"
        if task_type == "vision_expert_review":
            return "vision_expert_agent"
        return "experience_management_agent"

    def _task_steps(self, task_type: str) -> list[str]:
        common = ["收集项目上下文", "调用默认大模型配置", "生成结构化建议", "记录调用与额度"]
        task_steps = {
            "task_report": ["汇总数据集、训练、推理和复审事实", "生成管理视角报告"],
            "plan_schedule": ["拆解建设阶段", "安排模型、数据、复审和上线任务"],
            "vision_expert_review": ["提取视觉风险点", "给出专家复审准则"],
            "training_plan": ["分析数据与资源", "生成小模型训练建议"],
            "big_model_plan": ["分析显存资源", "生成大模型下载与微调建议"],
        }
        return [*common, *task_steps.get(task_type, [])]

    def _to_schema(self, model: AgentTaskModel) -> AgentTask:
        return AgentTask(
            task_id=model.task_id,
            project_id=model.project_id,
            task_type=model.task_type,
            title=model.title,
            status=model.status,
            steps=model.steps,
            result=model.result,
            provider_config_id=model.provider_config_id,
            error=model.error,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )


class AgentToolRegistryRepository:
    def list(self, category: str | None = None) -> list[AgentToolSpec]:
        rows = AGENT_TOOL_REGISTRY
        if category:
            rows = [row for row in rows if row["category"] == category]
        return [AgentToolSpec(**row) for row in rows]

    def get(self, name: str) -> AgentToolSpec:
        for row in AGENT_TOOL_REGISTRY:
            if row["name"] == name:
                return AgentToolSpec(**row)
        raise NotFoundError("AgentTool", name)


ORCHESTRATOR_DEFINITIONS: dict[str, dict[str, Any]] = {
    "training_orchestrator": {
        "display_name": "训练编排智能体",
        "description": "将数据准入、训练规划、训练执行、评估和模型注册组织为可审计的训练闭环。",
        "purpose": "从数据接入推进到候选模型注册。",
        "members": [
            ("training_intake_agent", "训练任务受理智能体", "澄清训练目标、资源和验收标准。", ["project.create"]),
            ("dataset_config_agent", "数据管家与配置智能体", "完成数据体检、划分和增强方案。", ["dataset.validate", "dataset.generate_config_plan"]),
            ("training_plan_agent", "训练规划智能体", "生成模型、参数和评估计划。", ["training.generate_small_model_plan"]),
            ("small_model_training_agent", "小模型训练智能体", "启动训练并监控任务状态。", ["training.start_small_model_run"]),
            ("model_pull_agent", "模型资产智能体", "准备基础模型下载或微调实验包。", ["model.download_foundation_model", "model.prepare_finetune_package"]),
            ("model_evaluation_registry_agent", "评估与模型注册智能体", "评估结果并注册候选模型。", ["model.evaluate_and_register"]),
        ],
    },
    "inspection_report_orchestrator": {
        "display_name": "识别报告智能体",
        "description": "将模型识别、视觉分析、人工复审、经验沉淀和报告生成组织为质检闭环。",
        "purpose": "从批量识别推进到可追溯质量报告。",
        "members": [
            ("inference_router_agent", "推理路由智能体", "选择模型与阈值策略，创建识别任务。", ["inference.create_job"]),
            ("vision_expert_agent", "视觉专家智能体", "分析缺陷依据、混淆类别和风险。", ["inference.inspect_results"]),
            ("review_agent", "复审智能体", "组织人工复审并记录最终决策。", ["review.decide_task"]),
            ("review_reflection_agent", "反思与记忆智能体", "从人工纠错中提炼可复用经验。", ["memory.search"]),
            ("report_agent", "报告生成智能体", "汇总事实、复审与记忆，生成质量报告。", ["report.generate"]),
        ],
    },
}


class OrchestrationRepository:
    """Two top-level, deterministic orchestration workflows for the platform dry-run mode."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditRepository(session)
        self.tool_registry = AgentToolRegistryRepository()

    def list_definitions(self) -> list[OrchestratorDefinition]:
        return [self.get_definition(key) for key in ORCHESTRATOR_DEFINITIONS]

    def get_definition(self, orchestrator_key: str) -> OrchestratorDefinition:
        definition = ORCHESTRATOR_DEFINITIONS.get(orchestrator_key)
        if not definition:
            raise NotFoundError("OrchestratorDefinition", orchestrator_key)
        return OrchestratorDefinition(
            orchestrator_key=orchestrator_key,
            display_name=definition["display_name"],
            description=definition["description"],
            purpose=definition["purpose"],
            members=[
                OrchestratorMember(
                    agent_key=agent_key,
                    display_name=display_name,
                    description=description,
                    sequence=index,
                    tool_bindings=[self._binding(agent_key, tool_name) for tool_name in tool_names],
                )
                for index, (agent_key, display_name, description, tool_names) in enumerate(definition["members"], start=1)
            ],
        )

    def start(self, request: OrchestrationRunRequest) -> OrchestrationRun:
        definition = self.get_definition(request.orchestrator_key)
        if request.project_id and not self.session.get(ProjectModel, request.project_id):
            raise NotFoundError("Project", request.project_id)
        title = request.title.strip() or f"{definition.display_name}任务"
        run = OrchestrationRunModel(
            orchestration_run_id=new_id("orch"),
            project_id=request.project_id,
            orchestrator_key=request.orchestrator_key,
            title=title,
            user_requirement=request.user_requirement.strip(),
            status="running",
            context=request.context,
            final_result={},
        )
        self.session.add(run)
        self.session.flush()
        for member in definition.members:
            self.session.add(
                OrchestrationStepModel(
                    step_id=new_id("ostep"),
                    orchestration_run_id=run.orchestration_run_id,
                    agent_key=member.agent_key,
                    display_name=member.display_name,
                    sequence=member.sequence,
                    status="pending",
                    tool_names=[binding.tool_name for binding in member.tool_bindings],
                )
            )
        self.session.flush()
        self._advance(run)
        self.audit.record(
            action="start_orchestration",
            resource_type="orchestration_run",
            resource_id=run.orchestration_run_id,
            payload=request.model_dump(mode="json"),
        )
        self.session.commit()
        return self.get(run.orchestration_run_id)

    def decide_approval(self, approval_request_id: str, request: ApprovalDecisionRequest) -> OrchestrationRun:
        approval = self.session.get(ApprovalRequestModel, approval_request_id)
        if not approval:
            raise NotFoundError("ApprovalRequest", approval_request_id)
        if approval.status != "pending":
            raise ValidationError("该审批已处理，不能重复提交。")
        run = self.session.get(OrchestrationRunModel, approval.orchestration_run_id)
        if not run:
            raise NotFoundError("OrchestrationRun", approval.orchestration_run_id)
        step = self.session.get(OrchestrationStepModel, approval.step_id)
        if not step:
            raise NotFoundError("OrchestrationStep", approval.step_id)
        approval.status = "approved" if request.approved else "rejected"
        approval.decision_note = request.decision_note.strip()
        approval.decided_at = utc_now()
        if request.approved:
            step.status = "succeeded"
            step.result = {
                "mode": "dry_run",
                "tool": approval.tool_name,
                "message": "人工审批已通过；默认 dry-run 模式仅记录编排结果，不会启动真实高风险操作。",
            }
            step.completed_at = utc_now()
            run.status = "running"
            self._advance(run)
        else:
            step.status = "rejected"
            step.result = {"message": "人工拒绝了此高风险步骤。"}
            step.completed_at = utc_now()
            run.status = "cancelled"
            run.completed_at = utc_now()
            run.final_result = {"message": "编排因审批被拒绝而停止。", "rejected_tool": approval.tool_name}
        self.audit.record(
            action="decide_orchestration_approval",
            resource_type="approval_request",
            resource_id=approval_request_id,
            payload=request.model_dump(mode="json"),
        )
        self.session.commit()
        return self.get(run.orchestration_run_id)

    def list(self, project_id: str | None = None) -> list[OrchestrationRun]:
        stmt = select(OrchestrationRunModel).order_by(OrchestrationRunModel.created_at.desc())
        if project_id:
            stmt = stmt.where(OrchestrationRunModel.project_id == project_id)
        return [self._to_schema(row) for row in self.session.scalars(stmt).all()]

    def get(self, orchestration_run_id: str) -> OrchestrationRun:
        run = self.session.get(OrchestrationRunModel, orchestration_run_id)
        if not run:
            raise NotFoundError("OrchestrationRun", orchestration_run_id)
        return self._to_schema(run)

    def _advance(self, run: OrchestrationRunModel) -> None:
        steps = self.session.scalars(
            select(OrchestrationStepModel)
            .where(OrchestrationStepModel.orchestration_run_id == run.orchestration_run_id)
            .order_by(OrchestrationStepModel.sequence.asc())
        ).all()
        for step in steps:
            if step.status != "pending":
                continue
            step.started_at = utc_now()
            high_risk_tool = next((name for name in step.tool_names if self.tool_registry.get(name).requires_human_confirmation), None)
            if high_risk_tool:
                step.status = "waiting_approval"
                self.session.add(
                    ApprovalRequestModel(
                        approval_request_id=new_id("approval"),
                        orchestration_run_id=run.orchestration_run_id,
                        step_id=step.step_id,
                        tool_name=high_risk_tool,
                        risk_level=self.tool_registry.get(high_risk_tool).risk_level,
                        status="pending",
                        payload={"project_id": run.project_id, "context": run.context},
                    )
                )
                run.status = "waiting_approval"
                run.final_result = {"message": f"等待人工审批：{step.display_name}。", "pending_tool": high_risk_tool}
                return
            step.status = "succeeded"
            step.completed_at = utc_now()
            step.result = {
                "mode": "dry_run",
                "tools": step.tool_names,
                "message": "已完成编排准备与上下文校验；真实业务调用由后续执行器按授权开关接管。",
            }
        run.status = "succeeded"
        run.completed_at = utc_now()
        run.final_result = {"message": "编排流程已完成。", "mode": "dry_run"}

    def _binding(self, agent_key: str, tool_name: str) -> AgentToolBinding:
        tool = self.tool_registry.get(tool_name)
        return AgentToolBinding(
            agent_key=agent_key,
            tool_name=tool_name,
            risk_level=tool.risk_level,
            requires_human_confirmation=tool.requires_human_confirmation,
        )

    def _to_schema(self, run: OrchestrationRunModel) -> OrchestrationRun:
        steps = self.session.scalars(
            select(OrchestrationStepModel)
            .where(OrchestrationStepModel.orchestration_run_id == run.orchestration_run_id)
            .order_by(OrchestrationStepModel.sequence.asc())
        ).all()
        approvals = self.session.scalars(
            select(ApprovalRequestModel)
            .where(ApprovalRequestModel.orchestration_run_id == run.orchestration_run_id)
            .order_by(ApprovalRequestModel.requested_at.asc())
        ).all()
        return OrchestrationRun(
            orchestration_run_id=run.orchestration_run_id,
            project_id=run.project_id,
            orchestrator_key=run.orchestrator_key,
            title=run.title,
            user_requirement=run.user_requirement,
            status=run.status,
            context=run.context,
            steps=[
                OrchestrationStep(
                    step_id=step.step_id,
                    agent_key=step.agent_key,
                    display_name=step.display_name,
                    sequence=step.sequence,
                    status=step.status,
                    tool_names=step.tool_names,
                    result=step.result,
                    error=step.error,
                    started_at=step.started_at,
                    completed_at=step.completed_at,
                )
                for step in steps
            ],
            approvals=[
                ApprovalRequest(
                    approval_request_id=item.approval_request_id,
                    orchestration_run_id=item.orchestration_run_id,
                    step_id=item.step_id,
                    tool_name=item.tool_name,
                    risk_level=item.risk_level,
                    status=item.status,
                    payload=item.payload,
                    decision_note=item.decision_note,
                    requested_at=item.requested_at,
                    decided_at=item.decided_at,
                )
                for item in approvals
            ],
            final_result=run.final_result,
            error=run.error,
            created_at=run.created_at,
            completed_at=run.completed_at,
        )


class AgentRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.audit = AuditRepository(session)

    def chat(self, request: AgentChatRequest) -> AgentRun:
        intent = llm_gateway.classify_intent(request.message)
        run = AgentRunModel(
            agent_run_id=new_id("agent"),
            project_id=request.project_id,
            user_request=request.message,
            parsed_intent=intent,
            plan=[
                f"识别意图：{intent}",
                "选择可用平台工具",
                "返回结构化执行结果",
            ],
            final_result={},
        )
        self.session.add(run)
        self.session.flush()
        tool_calls: list[ToolCallLog] = []

        try:
            preflight_reply, preflight_model, preflight_cost = LLMProviderConfigRepository(self.session).call(
                prompt=json.dumps(
                    {
                        "message": request.message,
                        "intent": intent,
                        "project_id": request.project_id,
                        "task": "请确认是否理解用户意图，并用一句话说明将调用的平台能力。",
                    },
                    ensure_ascii=False,
                ),
                system_prompt=AgentSettingRepository(self.session).prompt(
                    "experience_management_agent",
                    "你是工业视觉质检平台智能体调度器。必须先理解用户意图，再决定调用平台工具。",
                ),
                task_type=f"chat_preflight:{intent}",
                project_id=request.project_id,
                agent_key="experience_management_agent",
                allow_fallback=request.allow_rule_fallback,
            )
            tool_calls.append(
                self._record_tool(
                    run.agent_run_id,
                    "agent_preflight",
                    {"project_id": request.project_id, "intent": intent},
                    {
                        "reply": preflight_reply,
                        "provider": preflight_model.provider if preflight_model else "mock",
                        "model": preflight_model.model_name if preflight_model else "mock-local",
                        "estimated_cost_cny": preflight_cost,
                    },
                )
            )
            if intent == "create_report" and request.project_id:
                report = ReportRepository(self.session).create(
                    ReportCreate(
                        project_id=request.project_id,
                        report_type="agent_report",
                        format="json",
                        allow_rule_fallback=request.allow_rule_fallback,
                    )
                )
                tool_calls.append(
                    self._record_tool(
                        run.agent_run_id,
                        "generate_report",
                        {"project_id": request.project_id},
                        report.model_dump(mode="json"),
                    )
                )
                run.final_result = {
                    "reply": "已生成项目事实报告。",
                    "report_job_id": report.report_job_id,
                    "artifact_uri": report.artifact_uri,
                }
            elif intent == "search_memory" and request.project_id:
                hits = MemoryRepository(self.session).search(
                    MemorySearchRequest(project_id=request.project_id, query_text=request.message)
                )
                tool_calls.append(
                    self._record_tool(
                        run.agent_run_id,
                        "search_memory",
                        {"project_id": request.project_id, "query": request.message},
                        {"count": len(hits)},
                    )
                )
                run.final_result = {
                    "reply": "已检索长期经验记忆。",
                    "hits": [hit.model_dump(mode="json") for hit in hits],
                }
            else:
                reply, model, cost = LLMProviderConfigRepository(self.session).call(
                    prompt=json.dumps(
                        {
                            "message": request.message,
                            "context": request.context,
                            "intent": intent,
                            "project_id": request.project_id,
                        },
                        ensure_ascii=False,
                    ),
                    system_prompt=AgentSettingRepository(self.session).prompt(
                        "experience_management_agent",
                        "你是工业视觉质检平台智能体。请给出可执行、简洁、工程化的回答。",
                    ),
                    task_type=f"chat:{intent}",
                    project_id=request.project_id,
                    agent_key="experience_management_agent",
                    allow_fallback=request.allow_rule_fallback,
                )
                tool_calls.append(
                    self._record_tool(
                        run.agent_run_id,
                        "llm_chat",
                        {"project_id": request.project_id, "intent": intent},
                        {
                            "provider": model.provider if model else "mock",
                            "model": model.model_name if model else "mock-local",
                            "estimated_cost_cny": cost,
                        },
                    )
                )
                run.final_result = {
                    "reply": reply,
                    "intent": intent,
                }
        except Exception as exc:  # pragma: no cover - defensive log path
            run.error = str(exc)
            run.final_result = {"reply": f"智能体执行失败：{exc}"}
            if not request.allow_rule_fallback:
                run.completed_at = utc_now()
                self.session.commit()
                raise ValidationError(f"智能体问答未响应：{exc}") from exc

        run.completed_at = utc_now()
        self.audit.record(
            action="agent_chat",
            resource_type="agent_run",
            resource_id=run.agent_run_id,
            payload={"intent": intent, "tool_calls": len(tool_calls)},
        )
        self.session.commit()
        self.session.refresh(run)
        return self._run_to_schema(run)

    def get(self, agent_run_id: str) -> AgentRun:
        run = self.session.get(AgentRunModel, agent_run_id)
        if not run:
            raise NotFoundError("AgentRun", agent_run_id)
        return self._run_to_schema(run)

    def trace(self, agent_run_id: str) -> AgentTraceSummary:
        run = self.session.get(AgentRunModel, agent_run_id)
        if not run:
            raise NotFoundError("AgentRun", agent_run_id)
        schema = self._run_to_schema(run)
        status = "failed" if schema.error else ("completed" if schema.completed_at else "running")
        return AgentTraceSummary(
            agent_run_id=schema.agent_run_id,
            project_id=schema.project_id,
            user_request=schema.user_request,
            parsed_intent=schema.parsed_intent,
            status=status,
            plan=schema.plan,
            tool_count=len(schema.tool_calls),
            tools=schema.tool_calls,
            final_result=schema.final_result,
            error=schema.error,
            started_at=schema.created_at,
            completed_at=schema.completed_at,
        )

    def list(self, project_id: str | None = None) -> list[AgentRun]:
        stmt = select(AgentRunModel).order_by(AgentRunModel.created_at.desc())
        if project_id:
            stmt = stmt.where(AgentRunModel.project_id == project_id)
        return [self._run_to_schema(row) for row in self.session.scalars(stmt).all()]

    def _record_tool(
        self,
        agent_run_id: str,
        tool_name: str,
        arguments: dict[str, Any],
        result: dict[str, Any],
    ) -> ToolCallLog:
        model = ToolCallLogModel(
            tool_call_id=new_id("tool"),
            agent_run_id=agent_run_id,
            tool_name=tool_name,
            arguments=arguments,
            result=result,
        )
        self.session.add(model)
        self.session.flush()
        return self._tool_to_schema(model)

    def _run_to_schema(self, model: AgentRunModel) -> AgentRun:
        tool_stmt = (
            select(ToolCallLogModel)
            .where(ToolCallLogModel.agent_run_id == model.agent_run_id)
            .order_by(ToolCallLogModel.created_at.asc())
        )
        return AgentRun(
            agent_run_id=model.agent_run_id,
            project_id=model.project_id,
            user_request=model.user_request,
            parsed_intent=model.parsed_intent,
            plan=model.plan,
            tool_calls=[self._tool_to_schema(row) for row in self.session.scalars(tool_stmt).all()],
            final_result=model.final_result,
            error=model.error,
            created_at=model.created_at,
            completed_at=model.completed_at,
        )

    def _tool_to_schema(self, model: ToolCallLogModel) -> ToolCallLog:
        return ToolCallLog(
            tool_call_id=model.tool_call_id,
            agent_run_id=model.agent_run_id,
            tool_name=model.tool_name,
            arguments=model.arguments,
            result=model.result,
            error=model.error,
            created_at=model.created_at,
        )
