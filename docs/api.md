# API

基础前缀：`/api/v1`

## 健康检查

- `GET /health`

## 项目与数据集

- `POST /projects`、`GET /projects`、`GET /projects/{project_id}`
- `POST /datasets`、`GET /datasets`、`GET /datasets/{dataset_version_id}`
- `POST /datasets/{dataset_version_id}/validate`、`GET /datasets/{dataset_version_id}/profile`

数据集使用 `source_uri`，支持目录和 zip。体检会返回图片数、类别分布、标签风险和基础质量信息。

## 训练与模型

- `POST /training/plans`、`POST /training/big-model-plan`
- `POST /training/runs`、`GET /training/runs`、`GET /training/runs/{training_run_id}`
- `POST /training/runs/{training_run_id}/cancel`、`DELETE /training/runs/{training_run_id}`
- `POST /models/import`、`GET /models`、`GET /models/{model_version_id}`
- `POST /models/{model_version_id}/promote`、`POST /models/{model_version_id}/archive`

## 推理、复审、记忆与报告

- `POST /inference/thresholds`、`GET /inference/thresholds`
- `POST /inference/jobs`、`GET /inference/jobs`、`GET /inference/jobs/{inference_job_id}`
- `GET /inference/jobs/{inference_job_id}/results`、`POST /inference/jobs/{inference_job_id}/export`
- `GET /review/tasks`、`GET /review/tasks/{review_task_id}`、`POST /review/tasks/{review_task_id}/decision`
- `GET /memory`、`POST /memory`、`POST /memory/search`
- `POST /reports`、`GET /reports`、`GET /reports/{report_job_id}`、`GET /reports/{report_job_id}/download`

## 智能体与审计

- `POST /agents/chat`
- `GET|POST /agents/llm-configs`、`PUT|DELETE /agents/llm-configs/{config_id}`、`POST /agents/llm-configs/{config_id}/test`
- `POST|GET /agents/tasks`、`GET /agents/tasks/{task_id}`
- `GET /agents/tools`、`GET /agents/tools/{tool_name}`
- `GET /agents/orchestrators`、`GET /agents/orchestrators/{orchestrator_key}`
- `POST|GET /agents/orchestrations`、`GET /agents/orchestrations/{orchestration_run_id}`
- `POST /agents/orchestrations/approvals/{approval_request_id}`
- `GET /agents/runs`、`GET /agents/runs/{agent_run_id}`、`GET /agents/runs/{agent_run_id}/trace`
- `GET /agents/management-export`、`GET /audit/logs`

请求与响应模型以 FastAPI `/docs` 为准。智能体工具、任务、编排和 Trace 的接入方式见 `integration.md`。
