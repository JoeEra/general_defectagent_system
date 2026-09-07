# 通用缺陷检测智能体平台

面向工业视觉质检的全流程平台。系统将数据集接入、训练规划、模型管理、批量推理、人工复审、经验记忆、报告生成和智能体编排串成可审计闭环。

这份 README 是交接入口。接手开发前请先阅读 [`AGENTS.md`](AGENTS.md) 和下方四份核心文档。

## 现状与边界

- 后端：Python 3.11+、FastAPI、Pydantic、SQLAlchemy、Alembic。
- 前端：React、TypeScript、Vite、Ant Design。
- 默认模式：dry-run/mock。真实训练、推理、外部 LLM、模型下载/微调都必须显式开启。
- 当前已具备：项目、数据集体检、训练方案、训练运行、模型注册、推理/路由、复审、记忆、报告、Agent Task、工具注册表、编排、审批、Trace 与审计。
- 当前需重点重构：后端业务逻辑集中在 `backend/app/db/repositories.py`，前端集中在 `frontend/src/main.tsx`。拆分时按领域迁移，保持 API 契约不变。

## 目录地图

```text
backend/app/            HTTP API、配置、数据模型/仓储、Schema、服务与运行时
frontend/               React 前端
tests/platform/         平台闭环测试
tools/                  本地训练/微调辅助脚本
docker/                 容器构建文件
docs/                   仅保留长期维护文档
privatecredentials/     仅允许提交 .gitkeep
runtime/                本地生成的数据库、数据、报告和模型（不提交）
```

## 环境划分

项目不再依赖旧服务器绝对路径。运行配置通过 `ENV_FILE` 选择：

| 场景 | 配置文件 | 数据目录 | 启动方式 |
| --- | --- | --- | --- |
| Windows 本地开发 | `.env.local` | `runtime/local` | `run_platform_backend.ps1 -Environment local` |
| Linux 服务器 | `.env.server` | `runtime/server` | `run_platform_backend.sh` |
| Docker | `.env.server` | `runtime/server` | `docker compose up --build` |

`.env.local`、`.env.server` 和所有运行数据都不提交。模板文件可提交。

## 本地快速启动（Windows PowerShell）

### 1. 初始化

```powershell
Copy-Item .env.local.example .env.local
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

如果 `.venv` 不存在，创建并安装依赖：

```powershell
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

### 2. 启动后端

```powershell
.\run_platform_backend.ps1 -Environment local
```

后端与 API 文档：`http://127.0.0.1:8080`、`http://127.0.0.1:8080/docs`。

### 3. 启动前端

另开一个 PowerShell 窗口：

```powershell
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

前端地址：`http://127.0.0.1:5173`。

## 服务器与 Docker

```bash
cp .env.server.example .env.server
bash run_platform_backend.sh
```

或：

```bash
cp .env.server.example .env.server
docker compose up --build
```

部署前必须在 `.env.server` 中确认数据目录、数据库连接、端口和功能开关；不要将真实密钥写入源码或提交到 Git。

外部模型 API 使用前，先在 `.env.local` 或 `.env.server` 设置 `LLM_ENCRYPTION_KEY`，再在“智能体 → API 池与额度”录入 DeepSeek 等 API Key。详见[本地运行与运维](docs/operations.md)。

## 运行与安全规则

- 数据库结构变更只能新增 Alembic migration，不能改写已发布迁移。
- 新 API 必须有 Pydantic Schema；新增业务逻辑必须补测试。
- 长任务必须具备状态、进度、日志、错误、取消与审计能力。
- 训练、下载、微调、模型上线、阈值调整和删除应经过审批并写入 `AuditLog`。
- Agent Trace 记录计划摘要和工具调用；不要持久化模型隐藏推理过程或密钥。
- 默认禁止下载大模型或启动长时间训练；按需开启：`ENABLE_REAL_TRAINING`、`ENABLE_REAL_INFERENCE`、`ENABLE_REAL_LLM`、`ENABLE_MODEL_ASSET_EXECUTION`。

## 验证与提交

```powershell
& .\.venv\Scripts\python.exe -m pytest tests/platform
cd frontend
npm run build
```

不要提交：`.env*`（模板除外）、`runtime/`、`data/`、`output/`、`frontend/node_modules/`、`frontend/dist/`、`.venv/`、`.pytest_cache/`、`.codex-pytest-tmp*/`、模型权重、SQLite 数据库和真实凭据。

提交前检查：

```powershell
git status --short
```

## 核心文档

- [系统架构](docs/architecture.md)：业务闭环、分层与重构方向。
- [API](docs/api.md)：接口清单；字段详情以后端 `/docs` 为准。
- [本地运行与运维](docs/operations.md)：配置、数据集、训练和日常清理。
- [智能体集成](docs/integration.md)：外部平台接入、工具、编排与 Trace。
