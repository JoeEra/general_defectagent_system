# 系统架构

这是一个面向工业视觉质检的智能体平台，把数据接入、训练规划、模型管理、推理、人工复审、经验沉淀和报告生成组织为同一条可追溯业务链路。默认使用 dry-run/mock 模式；真实训练、推理、LLM 和模型资产执行必须由环境变量显式启用。

## 业务闭环

```text
项目 → 数据集 → 体检/划分/增强 → 训练方案 → 训练运行 → 模型注册
  → 批量推理/阈值路由 → 人工复审 → 经验记忆 → 质量报告
```

横向能力包括 LLM 配置、Agent 设置、工具注册表、编排、审批、运行 Trace 和审计日志。

## 当前结构与演进

```text
backend/app/
  api/v1/endpoints/   HTTP 路由
  core/               配置与异常
  db/                 SQLAlchemy 模型、仓储、Alembic 迁移
  schemas/            Pydantic 契约
  services/、ml/      LLM、路由、训练运行时与后台任务
frontend/src/         React 应用与 HTTP 客户端
tests/platform/       平台闭环测试
```

当前后端业务实现主要集中在 `db/repositories.py`，前端页面主要集中在 `frontend/src/main.tsx`。后续按领域拆分：`projects`、`datasets`、`training`、`models`、`inference`、`review`、`memory`、`reports`、`agents`、`orchestration`；Repository 只负责查询和事务，外部 LLM、文件系统和训练引擎移入 integrations。

核心实体为 `Project`、`DatasetVersion`、`TrainingPlan`、`TrainingRun`、`ModelVersion`、`InferenceJob`、`ReviewTask`、`MemoryItem`、`ReportJob`、`AgentRun`、`ToolCallLog` 和 `AuditLog`。数据库由 SQLAlchemy 与 Alembic 管理，任何表变更必须新增 migration。

## 智能体与安全

平台已有训练闭环和识别报告闭环两种确定性编排。编排记录成员、顺序、工具绑定、审批、步骤状态和审计日志；高风险步骤进入人工审批。

系统保存任务摘要、执行计划、工具输入输出、状态与错误，供 Trace 和审计使用；不记录或展示模型隐藏推理过程。训练、下载、微调、模型上线、阈值修改和删除操作需保留审批和审计边界。
