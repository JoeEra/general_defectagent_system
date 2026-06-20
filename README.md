# 通用缺陷检测智能体平台

这是一个面向工业视觉质检场景的智能体平台。项目采用 FastAPI + React + SQLAlchemy 的 monorepo 结构，支持项目管理、数据集接入、训练规划、模型注册、批量推理、人工复审、经验记忆、报告生成和智能体编排。

## 当前状态

- 后端位于 `backend/app`，提供 FastAPI API、Pydantic Schema、SQLAlchemy 模型、Repository 和业务服务。
- 前端位于 `frontend`，使用 React、TypeScript、Vite、Ant Design 和 ECharts。
- 数据库迁移位于 `backend/app/db/migrations`，通过 Alembic 管理。
- 平台默认使用 dry-run/mock 能力，真实训练、真实大模型调用和模型资产执行都通过环境变量显式开启。
- 本地运行数据默认写入项目上级目录的 `platform_runtime`，不纳入 Git。

## 目录结构

```text
general_defectagent_system/
  backend/app/                 FastAPI 后端应用
    api/v1/endpoints/          API 路由
    core/                      配置和异常
    db/                        SQLAlchemy 模型、仓储和 Alembic 迁移
    ml/                        训练运行时和通用训练逻辑
    schemas/                   Pydantic DTO
    services/                  业务服务
  frontend/                    React + TypeScript + Vite 前端
  docs/                        架构、API、数据库、部署和流程文档
  docker/                      后端和前端容器构建文件
  tests/platform/              平台闭环测试
  tools/                       本地训练、微调等辅助工具
  privatecredentials/          本地私密凭据占位目录，仅提交 .gitkeep
```

## 快速启动

### 1. 安装后端依赖

```bash
cd general_defectagent_system
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

### 2. 配置环境变量

```bash
cp .env.example .env
```

默认配置使用 SQLite：

```env
DATA_DIR=../platform_runtime
DATABASE_URL=sqlite:///../platform_runtime/platform.db
```

### 3. 启动后端

```bash
bash run_platform_backend.sh
```

后端默认监听 `http://127.0.0.1:8080`。

### 4. 启动前端

```bash
cd frontend
npm install
npm run dev -- --port 5173
```

也可以在项目根目录运行：

```bash
bash run_platform_frontend.sh -- --port 5173
```

前端默认监听 `http://127.0.0.1:5173`。

### 5. 一键启动

```bash
bash run_platform_all.sh
```

## 本地校验

```bash
pytest tests/platform
npm --prefix frontend install
npm --prefix frontend run build
```

## 可选能力

开启真实缺陷分类训练：

```bash
python -m pip install -e ".[real-training]"
export ENABLE_REAL_TRAINING=true
bash run_platform_all.sh
```

开启真实大模型 API 调用：

```bash
export ENABLE_REAL_LLM=true
bash run_platform_all.sh
```

开启真实模型资产下载和微调命令执行：

```bash
export ENABLE_MODEL_ASSET_EXECUTION=true
bash run_platform_all.sh
```

未开启对应开关时，平台会使用本地规则、mock worker 或等待执行状态，避免默认下载大模型或触发长时间任务。

## Git 提交建议

建议提交：

- `backend/`
- `frontend/src/`
- `frontend/package.json`
- `frontend/package-lock.json`
- `docs/`
- `tests/`
- `tools/`
- `docker/`
- `pyproject.toml`
- `alembic.ini`
- `compose.yaml`
- `run_platform_*.sh`
- `.env.example`
- `.gitignore`
- `.dockerignore`
- `README.md`
- `AGENTS.md`

不要提交：

- `.env` 或其他真实密钥文件
- `frontend/node_modules/`
- `frontend/dist/`
- `data/`
- `output/`
- `platform_runtime/`
- `*.db`、`*.sqlite3`、模型权重和二进制缓存
- `privatecredentials/` 中除 `.gitkeep` 外的文件

推送前建议检查：

```bash
git status --short
git check-ignore -v frontend/node_modules frontend/dist .env
```

## 文档

- [架构](docs/architecture.md)
- [API](docs/api.md)
- [数据库](docs/database.md)
- [数据集格式](docs/dataset_formats.md)
- [训练流程](docs/training_pipeline.md)
- [推理路由](docs/inference_routing.md)
- [复审与记忆闭环](docs/review_memory_loop.md)
- [部署](docs/deployment.md)
- [智能体规范化](docs/agent_standardization.md)
- [开发说明](docs/interview_development_guide.md)
