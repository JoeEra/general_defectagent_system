# AGENTS.md

## 项目名称

通用缺陷检测智能体平台 Universal Defect Inspection Agent Platform。

## 项目目标

本项目面向工业视觉质检场景，构建一个通用缺陷检测智能体平台，支持分类、目标检测、分割、异常检测任务。平台必须打通数据、模型、训练任务、推理任务、复审、长期记忆、报告和审计闭环。

优先交付可运行、可测试、可扩展的工程骨架。真实 YOLO 训练、真实大模型调用、真实 ONNX/PyTorch 推理必须通过插件或配置启用；默认开发和测试使用 dry-run、mock worker 和 tiny fixture。

当用户要求“自主开发”“今晚自动开发”“继续下一阶段”或类似长期推进任务时，必须读取 `skills/autonomous-defect-agent-development/SKILL.md`，并按其中的阶段路线、安全边界、测试和进度报告要求执行。

## 技术栈约定

- Backend: Python 3.11+、FastAPI、Pydantic v2、SQLAlchemy 2.x/Alembic 预留、PostgreSQL/SQLite 预留、Celery 预留、对象存储/向量数据库/MLflow 预留。
- Frontend: TypeScript、React、Vite、Ant Design 优先、ECharts 或 Plotly 预留。
- DevOps: Docker、docker-compose、pytest、ruff、mypy、pre-commit、Makefile。

## 推荐仓库结构

```text
backend/app/
  main.py
  core/
  api/v1/endpoints/
  schemas/
  services/
  agents/
  workers/
  ml/
frontend/
docs/
scripts/
tests/
```

旧 `src/` 目录保留为 legacy 兼容层，新功能优先在 `backend/app` 与 `frontend` 中实现。不要删除用户数据集、模型输出、历史报告或凭据目录，除非用户明确要求。

## 工程原则

1. 先搭建可运行骨架，再逐步实现复杂能力。
2. 每个阶段都必须保持项目可启动、可测试。
3. 长任务必须异步化并有状态、进度、日志、错误信息和重试/取消预留。
4. 所有高风险操作必须写入 AuditLog。
5. 生产模型上线、阈值变更、外部模型导入、数据删除、关闭复审等操作必须预留审批机制。
6. 所有外部服务必须有抽象层，不能把 API Key 或密码写入代码。
7. 新增 API 必须有 Pydantic Schema。
8. 新增业务逻辑必须有测试。
9. 默认不得下载大型模型或运行长时间训练。
10. 所有时间统一使用 UTC。

## 核心领域实体

Project、DatasetVersion、ImageAsset、Annotation、LabelTaxonomy、TrainingRun、ModelVersion、ModelArtifact、EvaluationResult、ThresholdProfile、InferenceJob、InferenceResult、ReviewTask、ReviewDecision、MemoryItem、ReportTemplate、ReportJob、AlertEvent、AgentRun、ToolCallLog、AuditLog。

## 核心状态

- TrainingRunStatus: pending、validating_dataset、planning、queued、running、evaluating、registering、succeeded、failed、cancelled
- ModelStage: imported、candidate、staging、champion、archived、rejected
- InferenceJobStatus: pending、queued、running、routing、waiting_review、succeeded、partially_failed、failed、cancelled
- ReviewStatus: pending、assigned、in_progress、resolved、escalated、rejected
- ReportJobStatus: pending、querying、generating_charts、composing、exporting、succeeded、failed

## 智能体设计

智能体必须采用工具调用式架构，不要写成巨大的 prompt 函数。至少预留：

- AgentOrchestrator
- TaskIntakeAgent
- DataStewardAgent
- TrainingPlannerAgent
- InferenceRouterAgent
- ReviewAgent
- MemoryAgent
- ReportAgent

每次智能体运行必须记录 AgentRun 和 ToolCallLog。

## 里程碑

M0 工程骨架；M1 数据库模型；M2 Project API；M3 Dataset Service；M4 Training Planner；M5 dry-run Training + Model Registry；M6 mock Inference + Routing；M7 Review Workflow；M8 Memory Service；M9 Report Service；M10 Agent Chat + LLM Gateway；M11 Frontend MVP；M12 真实小模型训练；M13 真实推理与模型导入；M14 生产化增强。

## 当前实现状态

- M0: 已建立 `backend/app`、`frontend`、文档和启动脚本。
- M1: 已建立 SQLAlchemy/Alembic 数据库骨架。
- M2: Project API 已切换到数据库 repository。
- M3: Dataset API 已切换到数据库 repository，支持目录和 zip 数据集体检。
- M4: Training Planner 已切换到数据库 repository。
- M5: dry-run Training 和 Model Registry 已切换到数据库 repository。
- M6: mock Inference、ThresholdProfile 和 Routing 已切换到数据库 repository。
- M7: Review Workflow 已切换到数据库 repository，复审会更新推理结果并生成记忆候选。
