# 通用缺陷检测智能体平台架构

本项目已经重构为 monorepo 形态，目标是支撑“数据接入、训练规划、模型注册、推理路由、人工复审、经验记忆、报告生成、智能体编排”的完整质检闭环。

## 目录结构

- `backend/app`: FastAPI、Pydantic Schema、SQLAlchemy 仓储、业务服务和智能体工具编排
- `frontend`: React + TypeScript + Vite 前端
- `docs`: 架构、API、数据集、训练、推理、复审、部署文档
- `tests/platform`: 平台核心闭环测试

## 后端分层

- `api/v1/endpoints`: HTTP API 层，只处理请求/响应和依赖注入
- `schemas`: 对外契约和内部领域对象
- `db/models.py`: 数据库表模型
- `db/repositories.py`: 数据库读写和领域操作
- `services`: 轻量策略服务，例如意图识别和推理路由
- `db/repositories.py`: 数据库版业务闭环和智能体工具调用记录

## 当前完成状态

- M1: SQLAlchemy/Alembic 数据库骨架已完成
- M2/M3: 项目和数据集 API 已迁移到数据库
- M4/M5: 训练方案、训练任务、模型注册和晋级已迁移到数据库
- M6/M7: 推理、阈值策略和复审闭环已迁移到数据库
- M8/M9: 经验记忆、记忆检索和事实报告已迁移到数据库
- M10: Agent Chat、智能体运行记录和工具调用日志已迁移到数据库

## 运行形态

第一阶段仍以 mock runtime 为主，避免服务器缺少 GPU、模型权重或外部大模型服务时无法启动。真实能力会通过以下接口逐步替换：

- 训练 worker 替换 dry-run
- 推理 runtime 替换 mock inference
- 向量库替换关键词记忆检索
- LLM 工具调用替换当前 mock 意图识别

这种方式可以保证平台 API、数据库和前端先稳定下来，再接真实模型。
