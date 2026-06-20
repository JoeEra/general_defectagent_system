# 通用缺陷检测智能体平台开发文档（面试版）

本文档用于面试讲解和技术复盘，重点说明系统目标、架构设计、核心链路、关键技术点、难点取舍和可继续优化方向。

## 1. 项目定位

本项目是一个面向工业视觉质检场景的智能体平台，不是单一的“缺陷检测模型 + 聊天框”，而是围绕质检业务闭环构建的平台型系统。

核心目标：

- 支持用户创建质检项目，并按任务类型接入数据集。
- 对上传数据集进行完整性和健康性检查。
- 基于数据规模、任务类型、GPU 资源生成训练方案。
- 支持小模型训练、模型注册、模型管理和推理任务。
- 推理结果进入人工复审，复审结论沉淀为经验记忆。
- 支持报告生成、智能体问答、视觉专家分析和方案生成。
- 对大模型下载和微调保留实验能力，但生产主链路不依赖大模型微调。

系统当前采用 FastAPI + React + SQLAlchemy 的 monorepo 结构，前后端分离，数据库持久化平台状态。

## 2. 技术栈

后端：

- Python 3.11
- FastAPI
- Pydantic v2
- SQLAlchemy 2.x
- Alembic
- SQLite（当前服务器部署），可迁移 PostgreSQL
- PyTorch / torchvision（可选真实小模型训练）
- ms-swift / huggingface_hub / modelscope（大模型实验能力）

前端：

- React 19
- TypeScript
- Vite
- Ant Design
- lucide-react
- ECharts（预留可视化能力）

工程化：

- Monorepo：`backend`、`frontend`、`docs`、`tools`、`tests`
- Alembic 管理数据库迁移
- 环境变量控制真实训练、真实 LLM、模型资产执行
- `run_platform_all.sh` 一键启动前后端

## 3. 目录结构

```text
agent-service-toolkit-main/
├── backend/app
│   ├── api/v1/endpoints      # FastAPI 路由层
│   ├── schemas               # Pydantic 请求/响应模型
│   ├── db/models.py          # SQLAlchemy 表模型
│   ├── db/repositories.py    # 主要业务仓储和领域逻辑
│   ├── db/migrations         # Alembic 迁移脚本
│   ├── services              # 路由策略、LLM 网关、训练 worker
│   └── ml                    # 小模型训练 runtime
├── frontend
│   ├── src/main.tsx          # 主前端页面和业务交互
│   ├── src/api/client.ts     # HTTP 客户端
│   └── src/styles.css        # UI 样式
├── docs                      # 架构、API、部署、数据格式文档
├── tools                     # 本地训练/微调辅助脚本
└── tests/platform            # 平台核心闭环测试
```

## 4. 总体架构

系统采用典型的前后端分离架构：

```text
React 前端
  ↓ HTTP API
FastAPI 路由层
  ↓
Pydantic Schema 校验
  ↓
Repository 业务仓储
  ↓
SQLAlchemy ORM
  ↓
SQLite / PostgreSQL
```

智能体规范化层：

```text
Agent Setting
  ↓
LLM Provider Config
  ↓
Agent Tool Registry
  ↓
Tool Call Log / Agent Trace
  ↓
业务工具：数据集、训练、推理、复审、记忆、报告
```

当前系统已经提供标准化工具和 trace 接口：

- `GET /api/v1/agents/tools`
- `GET /api/v1/agents/tools/{tool_name}`
- `GET /api/v1/agents/runs/{agent_run_id}/trace`

这些接口用于说明平台有哪些可被智能体调用的工具、每个工具的输入输出 schema、风险等级、是否需要人工确认、是否启动长任务，以及一次智能体运行中实际调用了哪些工具。

后端的业务逻辑主要集中在 Repository 层，例如：

- `ProjectRepository`
- `DatasetRepository`
- `TrainingPlanRepository`
- `TrainingRunRepository`
- `ModelRegistryRepository`
- `InferenceRepository`
- `ReviewRepository`
- `MemoryRepository`
- `ReportRepository`
- `AgentRepository`
- `ModelAssetTaskRepository`

这种设计的好处是 API 层保持轻量，业务闭环集中在仓储层，方便后续替换真实模型、真实向量库、真实训练 worker。

## 5. 核心业务闭环

### 5.1 项目创建

用户在前端创建质检项目，选择任务类型，例如：

- 缺陷分类
- 目标检测
- 分割
- 异常检测

项目会落库到 `projects` 表，后续数据集、训练计划、模型版本、推理任务、复审任务、记忆、报告都以 `project_id` 关联。

### 5.2 数据集接入与体检

系统不再让用户手动输入服务器路径，而是通过前端上传数据集文件或压缩包。

分类任务约定：

```text
dataset/
├── C1/
│   ├── xxx.jpg
├── D1/
│   ├── xxx.jpg
└── OK/
    ├── xxx.jpg
```

检测、分割、异常检测也预留了标准结构，后端会进行基础检查。

数据集体检内容：

- 图片数量
- 类别分布
- 空标签数量
- 损坏图片数量
- 重复图片数量
- manifest 文件生成
- label map 自动生成或用户后续配置

相关表：

- `dataset_versions`
- `dataset_validation_reports`

### 5.3 数据处理

数据配置页支持：

- 训练集 / 验证集 / 留出集划分
- 头部 / 中部 / 尾部数据划分
- 分类任务轻量增强
- 生成模型能力预留

设计取舍：

- 小模型训练前必须先完成数据体检。
- 数据增强目前优先支持分类，检测/分割增强需要同步变换 bbox/mask，暂时不强行做。
- 尾部样本可以暂不投入主训练，用于后续补样或主动学习。

### 5.4 小模型训练方案生成

小模型方案生成默认必须请求智能体 LLM。系统会把以下信息交给训练方案生成智能体：

- 任务类型
- 数据集规模
- 类别数量
- 类别分布
- GPU 数量和显存
- 业务优先级
- 延迟优先或质量优先

如果 LLM 不可用，前端会询问用户是否使用固定规则回退；未经确认不会直接输出固定方案。

训练方案包含：

- 推荐模型
- 备选模型
- 预处理策略
- 数据增强策略
- 超参数
- 环境配置命令
- 训练命令
- 验证与评估命令
- accuracy、recall 等评估指标

相关表：

- `training_plans`
- `generated_plans`

### 5.5 小模型真实训练

当前系统支持：

- dry-run 训练
- 分类任务 PyTorch / torchvision 真实训练
- 训练任务进度记录
- 训练失败原因记录
- 训练取消
- 训练完成后注册 candidate 模型

真实训练由环境变量控制：

```bash
export ENABLE_REAL_TRAINING=true
```

训练产物：

```text
platform_runtime/training_runs/{training_run_id}/
├── model.pt
├── metrics.json
└── manifest.json
```

相关表：

- `training_runs`
- `model_versions`

### 5.6 模型管理

模型管理页独立展示可用模型，包括：

- 小模型训练产物
- 下载的大模型基础权重
- 大模型微调实验产物

模型版本支持：

- candidate
- staging
- champion
- archived

推理时优先使用 champion 或用户选择的模型。

### 5.7 推理与复审

推理模块支持批量上传图片，创建推理任务。

推理结果会包含：

- 预测标签
- 置信度
- 风险分
- 路由决策
- 是否需要复审
- 缺陷结构化信息

复审触发依据：

- 置信度低
- 风险分高
- 超过人工复审阈值
- 记忆冲突
- 策略要求严格复审

相关表：

- `inference_jobs`
- `inference_results`
- `review_tasks`
- `review_decisions`
- `threshold_profiles`

### 5.8 复审、反思与经验记忆

人工复审可以修正模型结果，系统会把复审结论沉淀为长期经验。

记忆类型包括：

- case
- rule
- failure
- threshold
- report_preference
- drift

经验记忆用于：

- 推理路由
- 复审解释
- 报告生成
- 智能体问答

当前记忆检索为数据库关键词检索，后续可替换向量数据库。

### 5.9 报告生成

报告智能体基于事实表生成，不允许编造未出现指标。

报告来源包括：

- 推理结果
- 复审任务
- 经验记忆
- 模型版本
- 数据集状态

LLM 不可用时，同样需要用户确认后才使用事实模板回退。

### 5.10 智能体配置

系统内置多类智能体：

- 数据集配置方案智能体
- 训练方案生成智能体
- 小模型训练智能体
- 大模型方案生成智能体
- 模型下载智能体
- 模型微调智能体
- 视觉专家智能体
- 报告智能体
- 复审反思智能体
- 经验管理智能体

LLM API 配置支持：

- DeepSeek
- Qwen
- OpenAI / GPT
- OpenAI-compatible 本地服务

每个智能体可以绑定不同模型 API、提示词和本地模型配置。

## 6. 大模型能力的设计取舍

项目早期尝试把大模型微调做成主流程一键能力，但实际接入时遇到很多框架复杂度：

- 不同模型需要不同 `model_type`
- 不同模型需要不同 `template`
- ms-swift 数据格式和参数变化较大
- CUDA、显存、依赖版本容易成为失败点
- LLM 生成 shell 命令不可靠，必须后端强约束

因此系统当前把大模型微调降级为高级实验能力：

默认主流程：

- 生成大模型方案
- 下载基础模型
- 生成 VLM SFT 实验包
- 导出 README 和可审阅命令

高级入口：

- 用户显式打开“高级实验执行”
- 确认环境、数据、模型模板后再启动真实微调

生产推荐链路：

```text
小模型训练负责稳定检测
大模型 API / 本地 VLM 负责复审解释、报告、问答
经验记忆负责长期闭环
大模型微调作为实验增强，不阻塞主流程
```

这个取舍体现了工程落地意识：优先保证主业务闭环稳定，而不是把系统绑定到高风险训练框架。

## 7. 智能体调用与回退策略

系统要求所有“方案生成类”功能优先调用智能体 LLM：

- 数据集配置方案
- 小模型训练方案
- 大模型下载/微调方案
- 模型下载命令
- 模型微调命令
- 报告生成
- 质检问答
- 复审反思

设计原则：

- 默认 `allow_rule_fallback=false`
- LLM 不可用或返回字段不完整时抛错
- 前端弹窗询问用户是否使用固定规则
- 用户确认后才允许本地规则回退
- 方案记录中保存 `source`，区分 `deepseek/xxx` 和 `local-rule`

这解决了“看起来调用智能体，实际固定规则生成”的问题。

### 7.1 工具注册表

系统已引入 Agent Tool Registry，每个工具包含：

- 稳定工具名
- 中文展示名
- 工具说明
- 分类
- 输入 schema
- 输出 schema
- 是否需要项目上下文
- 是否需要人工确认
- 是否启动长任务
- 风险等级
- 对应内部 API
- 是否适合作为 MCP tool 暴露

示例工具：

- `dataset.validate`
- `dataset.generate_config_plan`
- `training.generate_small_model_plan`
- `training.start_small_model_run`
- `model.download_foundation_model`
- `model.prepare_finetune_package`
- `inference.create_job`
- `review.decide_task`
- `memory.search`
- `report.generate`

### 7.2 Trace 与可追溯性

每次智能体问答会生成 `agent_run`，工具调用会生成 `tool_call_log`。

Trace 接口返回：

- 用户请求
- 意图解析结果
- 执行计划
- 工具调用列表
- 工具参数
- 工具结果
- 最终响应
- 错误信息
- 开始和结束时间

这使系统具备基础 Agent observability，便于面试时说明“智能体不是黑盒调用，而是可审计的工具链执行”。

## 8. 数据库设计概览

核心表：

```text
projects
dataset_versions
dataset_validation_reports
training_plans
training_runs
model_versions
model_asset_tasks
inference_jobs
inference_results
review_tasks
review_decisions
memory_items
report_jobs
agent_runs
agent_tasks
agent_settings
llm_provider_configs
llm_usage_events
generated_plans
audit_logs
```

设计特点：

- 所有业务对象以 `project_id` 串联。
- 训练方案、报告、智能体任务、模型资产任务都有持久记录。
- 支持删除缓存、删除任务、删除方案记录。
- 审计日志记录关键操作，方便排查。

## 9. 前端设计

前端采用单页应用，主要页面包括：

- 概览
- 数据集
- 训练模型
- 模型管理
- 推理
- 复审
- 记忆报告
- 智能体配置

交互设计特点：

- 侧边项目列表
- 抽屉式详情查看
- 表格批量选择和删除
- 训练/下载任务卡片化展示
- 长内容容器滚动，避免页面被撑爆
- 真实训练、真实微调操作前二次确认
- 大模型微调被隔离到高级实验区

## 10. 部署方式

服务器固定路径：

```bash
cd /home/cgz/HSJ/Agent/agent-service-toolkit-main
```

安装后端依赖：

```bash
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

数据库迁移：

```bash
python -m alembic upgrade head
```

启动前后端：

```bash
bash run_platform_all.sh
```

常用环境变量：

```bash
export DATA_DIR=/home/cgz/HSJ/Agent/platform_runtime
export DATABASE_URL=sqlite:////home/cgz/HSJ/Agent/platform_runtime/platform.db
export ENABLE_REAL_TRAINING=true
export ENABLE_REAL_LLM=true
export ENABLE_MODEL_ASSET_EXECUTION=false
```

前端访问：

```text
http://服务器IP:5173
```

后端访问：

```text
http://服务器IP:8080
```

## 11. 面试可讲的技术亮点

### 11.1 平台闭环，而不是单模型 Demo

可以这样讲：

> 我没有只做一个缺陷分类模型，而是把质检流程拆成数据接入、训练方案、模型注册、推理、复审、经验记忆、报告和智能体配置。这样系统可以随着数据积累形成闭环，而不是一次性 Demo。

### 11.2 数据集先体检再训练

可以这样讲：

> 工业数据质量不稳定，所以我设计了数据集体检和处理流程。训练前会检查类别分布、图片损坏、空标签和 manifest，避免用户直接拿脏数据训练。

### 11.3 LLM 不是直接替代业务规则

可以这样讲：

> 系统里 LLM 负责方案生成、报告、复审解释等智能体能力，但 LLM 不直接绕过业务校验。所有结构化方案都需要满足 schema，不完整就失败；是否使用固定规则回退由用户确认。

### 11.4 工具注册表和 Trace

可以这样讲：

> 我给系统补了 Agent Tool Registry。每个工具都有稳定名称、输入输出 schema、风险等级、是否需要人工确认和对应内部 API。智能体运行会落库 agent_run 和 tool_call_log，并提供 trace 接口，所以可以回看一次智能体到底调用了什么工具、参数是什么、结果是什么。

### 11.5 人工复审与经验记忆闭环

可以这样讲：

> 推理结果不是终点，低置信或高风险样本会进入复审，复审结论会写入经验记忆，用于后续路由和报告。这样系统有持续学习和知识沉淀能力。

### 11.6 大模型微调的工程取舍

可以这样讲：

> 我尝试接入真实大模型微调后发现，模型类型、template、数据格式、CUDA 资源都很复杂，所以最终把大模型微调降级为高级实验能力。主链路采用更稳定的小模型训练 + 大模型 API/本地推理复审，这是更适合落地的架构。

### 11.7 任务状态和资源保护

可以这样讲：

> 训练和模型下载都是长任务，所以系统设计了任务状态、进度、日志、取消、删除缓存和环境预检，避免用户不知道任务是否还在跑，也避免错误任务堆积。

## 12. 常见面试追问与回答

### Q1：为什么不用一个端到端大模型直接做缺陷检测？

答：

工业质检通常要求稳定、低延迟、可部署、可复审。大模型更适合做解释、报告、辅助判断和复杂样本复审；产线实时检测更适合小模型。系统采用小模型主检测、大模型做专家能力的组合。

### Q2：智能体生成的方案可靠吗？

答：

LLM 生成的内容不直接信任。系统要求输出结构化 JSON，并进行字段完整性校验。失败时不会自动用固定规则，而是询问用户是否回退。方案来源也会记录，便于审计。

### Q3：如何支持不同任务类型？

答：

项目创建时区分分类、检测、分割、异常检测。数据集体检和训练方案会根据任务类型调整。当前分类真实训练最完整，检测/分割/异常检测保留标准数据结构和方案生成，后续可接 YOLO、SegFormer、PatchCore 等 trainer。

### Q4：为什么大模型微调没有作为核心功能？

答：

真实微调依赖框架、模型类型、template、数据格式和显存，兼容成本高。为了保证产品主流程稳定，我把它设计成实验包导出和高级执行入口。这样既保留扩展能力，又不影响主业务闭环。

### Q5：系统如何处理服务器资源不足？

答：

训练和微调前有环境评估，会检查 GPU、显存、磁盘和命令风险。CUDA 资源不足会在任务日志中记录，用户可取消任务或切换 CPU/降低 batch。长任务都有状态和日志。

### Q6：后续如何升级为生产系统？

答：

主要方向包括：

- SQLite 切换 PostgreSQL
- 记忆检索从关键词升级向量库
- 训练 worker 独立成 Celery/RQ/Arq 队列
- 接入 YOLO/SegFormer/PatchCore 等真实 trainer
- 推理 runtime 接 ONNX/TensorRT
- 报告和审计增强权限控制
- 大模型能力通过 RAG 和本地推理服务稳定化

## 13. 当前边界与后续优化

当前已完成：

- 平台数据库闭环
- 项目与数据集管理
- 数据体检、划分、增强
- 小模型方案生成和分类真实训练
- 模型注册和模型管理
- 批量推理和复审
- 经验记忆和报告
- 智能体 API 配置
- 大模型下载、实验包生成和高级微调入口

仍需优化：

- 检测/分割/异常检测真实训练器接入
- 推理 runtime 从 mock/基础模型升级为生产推理服务
- 向量数据库和 RAG 检索
- 权限系统和多用户隔离
- 更完整的日志监控和任务队列
- 大模型微调数据格式针对 ms-swift 版本精调
- 前端按模块拆分，降低单文件复杂度

## 14. 一分钟项目介绍

可以在面试开头这样说：

> 我做的是一个工业视觉质检智能体平台，技术栈是 FastAPI、React、SQLAlchemy 和 TypeScript。它不是单一模型 Demo，而是覆盖数据集接入、健康检查、训练方案生成、小模型训练、模型管理、批量推理、人工复审、经验记忆、报告生成和智能体配置的完整闭环。系统里所有方案生成默认调用 LLM 智能体，失败时才由用户确认是否走固定规则。真实落地上，我把小模型训练作为主检测能力，大模型主要用于复审解释、方案和报告；大模型微调因为兼容成本高，被设计为高级实验包能力。这体现了我对 AI 系统工程落地、可靠性和可维护性的考虑。
