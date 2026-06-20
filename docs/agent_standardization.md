# 智能体规范化设计说明

本文档说明平台如何从“业务型智能体功能”逐步演进为更规范的 Agentic Workflow 平台。

## 1. 当前定位

本系统不是通用 Agent Runtime，而是面向工业视觉质检的垂直领域智能体平台。当前已经具备基础 Agent 要素：

- 指令：每个智能体有独立 system prompt 和运行配置。
- 工具：后端数据集、训练、推理、复审、记忆、报告等能力可作为工具调用。
- 记忆：复审经验、失败案例、规则和报告偏好会沉淀到数据库。
- 人工确认：训练、下载、微调和固定规则回退需要用户确认。
- Trace：智能体运行记录和工具调用日志落库，可回看执行过程。

## 2. 标准工具注册表

平台新增工具注册表接口：

```text
GET /api/v1/agents/tools
GET /api/v1/agents/tools/{tool_name}
```

每个工具包含：

- `name`: 稳定工具名，例如 `training.generate_small_model_plan`
- `display_name`: 中文展示名
- `description`: 工具用途
- `category`: 工具分类
- `input_schema`: 输入契约
- `output_schema`: 输出契约
- `requires_project`: 是否需要项目上下文
- `requires_human_confirmation`: 是否需要人工确认
- `starts_long_running_task`: 是否启动长任务
- `risk_level`: 风险等级
- `endpoint`: 对应内部 API
- `mcp_ready`: 是否适合优先包装为 MCP tool

这样面试时可以说明：系统不是随意让 LLM 调接口，而是把业务能力抽象成可审计、可授权、可迁移的工具协议。

## 3. 智能体运行 Trace

平台新增 trace 接口：

```text
GET /api/v1/agents/runs/{agent_run_id}/trace
```

Trace 输出包括：

- 用户请求
- 解析意图
- 执行计划
- 工具调用数量
- 工具调用参数
- 工具调用结果
- 最终结果
- 错误信息
- 开始和结束时间

当前 trace 复用已有 `agent_runs` 和 `tool_call_logs` 表，避免增加迁移复杂度。

## 4. 和主流 Agent 规范的对应关系

| 规范能力 | 当前支持情况 | 后续增强 |
|---|---|---|
| Instructions | 已支持智能体 system prompt | 增加 prompt version 和评测集 |
| Tools | 已新增工具注册表 | 支持动态工具权限和 MCP 暴露 |
| Memory | 已支持数据库长期记忆 | 升级向量库/RAG/冲突检测 |
| Human-in-the-loop | 已支持关键操作确认 | 加审批流和多角色复核 |
| Trace | 已支持 run/tool trace | 增加 token、latency、span、成本 |
| Handoff | 目前是业务路由 | 增加显式 agent handoff 协议 |
| Guardrails | 已有 schema 校验和回退确认 | 增加安全策略、输出检查、权限边界 |

## 5. 推荐后续路线

### 阶段一：工具规范化

- 完成工具注册表。
- 统一工具输入输出 schema。
- 前端显示工具列表、风险等级和是否需确认。
- 让智能体 prompt 引用工具注册表，而不是写死内部 API 名。

### 阶段二：MCP 适配

优先把以下工具包装为 MCP tools：

- `dataset.validate`
- `dataset.generate_config_plan`
- `training.generate_small_model_plan`
- `inference.create_job`
- `memory.search`
- `report.generate`

同时把项目、数据集、模型、报告包装为 MCP resources。

### 阶段三：Trace 与观测

补充：

- LLM provider
- model name
- token 使用
- latency
- fallback reason
- tool duration
- error type

### 阶段四：生产安全

补充：

- 用户体系
- RBAC
- 项目级隔离
- API key 加密
- 文件上传安全扫描
- 训练/微调资源锁

## 6. 面试表述

可以这样说明：

> 我把系统从普通 LLM 调接口，进一步抽象成 Agent Tool Registry。每个工具都有稳定名称、输入输出 schema、风险等级、是否需要人工确认、是否会启动长任务和对应内部 API。智能体运行时会记录 run 和 tool call trace，所以能回看一次智能体决策用了哪些工具、参数是什么、结果是什么。这是我对齐 OpenAI Agents、LangGraph、MCP 这类智能体规范的第一步。
