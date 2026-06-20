# 数据库

当前平台使用 SQLAlchemy 2.x 和 Alembic 管理核心业务表。默认数据库地址来自 `DATABASE_URL`，服务器部署示例：

```bash
DATABASE_URL=sqlite:////home/cgz/HSJ/Agent/agent-service-toolkit-main/data/platform_runtime/platform.db
```

## 核心表

- `projects`: 质检项目和场景配置
- `dataset_versions`: 数据集版本
- `dataset_validation_reports`: 数据体检结果
- `training_plans`: 训练方案
- `training_runs`: 训练任务
- `model_versions`: 模型注册表
- `threshold_profiles`: 推理阈值策略
- `inference_jobs`: 推理任务
- `inference_results`: 推理结果
- `review_tasks`: 人工复审任务
- `review_decisions`: 复审结论
- `memory_items`: 专家经验记忆
- `report_jobs`: 报告任务与产物路径
- `agent_runs`: 智能体运行记录
- `tool_call_logs`: 工具调用记录
- `audit_logs`: 审计日志

## 迁移命令

```bash
alembic upgrade head
```

生成新迁移：

```bash
alembic revision --autogenerate -m "change description"
```

## Repository 接入进度

- `ProjectRepository`: 已接入 `/api/v1/projects`
- `DatasetRepository`: 已接入 `/api/v1/datasets`
- `TrainingPlanRepository`: 已接入 `/api/v1/training/plans`
- `TrainingRunRepository`: 已接入 `/api/v1/training/runs`
- `ModelRegistryRepository`: 已接入 `/api/v1/models`
- `InferenceRepository`: 已接入 `/api/v1/inference`
- `ReviewRepository`: 已接入 `/api/v1/review`
- `MemoryRepository`: 已接入 `/api/v1/memory`
- `ReportRepository`: 已接入 `/api/v1/reports`
- `AgentRepository`: 已接入 `/api/v1/agents/chat` 和 `/api/v1/agents/runs/{agent_run_id}`

旧内存服务和 legacy orchestrator 已移除，新平台 API 统一通过数据库仓储读写。
