# API

基础前缀：`/api/v1`

## 健康检查

- `GET /health`

## 项目与数据集

- `POST /projects`
- `GET /projects`
- `GET /projects/{project_id}`
- `POST /datasets`
- `GET /datasets`
- `GET /datasets/{dataset_version_id}`
- `POST /datasets/{dataset_version_id}/validate`
- `GET /datasets/{dataset_version_id}/profile`

数据集当前使用 `source_uri`，支持目录分类格式 `class_name/image.jpg` 和 zip 压缩包。体检会统计图片数量、类别分布、缺失标签和基础风险。

## 训练与模型

- `POST /training/plans`
- `POST /training/big-model-plan`
- `POST /training/runs`
- `GET /training/runs`
- `GET /training/runs/{training_run_id}`
- `POST /training/runs/{training_run_id}/cancel`
- `DELETE /training/runs/{training_run_id}`
- `POST /models/import`
- `GET /models`
- `GET /models/{model_version_id}`
- `POST /models/{model_version_id}/promote`
- `POST /models/{model_version_id}/archive`

训练任务支持 dry-run 和后台真实训练。缺陷分类可接入 PyTorch/torchvision，运行中可终止；完成、失败或取消的训练记录可删除。大模型微调方案会结合显卡资源生成下载、QLoRA 微调和评估建议。

## 推理与复审

- `POST /inference/thresholds`
- `GET /inference/thresholds`
- `POST /inference/jobs`
- `GET /inference/jobs`
- `GET /inference/jobs/{inference_job_id}`
- `GET /inference/jobs/{inference_job_id}/results`
- `POST /inference/jobs/{inference_job_id}/export`
- `GET /review/tasks`
- `GET /review/tasks/{review_task_id}`
- `POST /review/tasks/{review_task_id}/decision`

推理当前是 mock runtime，会为每张图片生成标准化 `InferenceResult`，并通过阈值、风险分和记忆冲突分决定是否进入复审。

## 记忆与报告

- `GET /memory`
- `POST /memory`
- `POST /memory/search`
- `POST /reports`
- `GET /reports`
- `GET /reports/{report_job_id}`
- `GET /reports/{report_job_id}/download`

记忆和报告接口已切到数据库仓储。报告会从推理结果、复审任务和经验记忆中汇总事实数据，并生成 JSON 或 HTML 产物路径。

## 智能体与审计

- `POST /agents/chat`
- `GET /agents/llm-configs`
- `POST /agents/llm-configs`
- `PUT /agents/llm-configs/{config_id}`
- `DELETE /agents/llm-configs/{config_id}`
- `POST /agents/llm-configs/{config_id}/test`
- `POST /agents/tasks`
- `GET /agents/tasks`
- `GET /agents/tasks/{task_id}`
- `GET /agents/management-export`
- `GET /agents/orchestrators`
- `GET /agents/orchestrators/{orchestrator_key}`
- `POST /agents/orchestrations`
- `GET /agents/orchestrations`
- `GET /agents/orchestrations/{orchestration_run_id}`
- `POST /agents/orchestrations/approvals/{approval_request_id}`
- `GET /agents/tools`
- `GET /agents/tools/{tool_name}`
- `GET /agents/runs`
- `GET /agents/runs/{agent_run_id}`
- `GET /agents/runs/{agent_run_id}/trace`
- `GET /audit/logs`

智能体聊天已接入数据库版 `AgentRepository`。模型 API 配置支持 DeepSeek、Qwen、GPT/OpenAI 和 OpenAI-compatible 服务，列表会展示额度估算；任务编排支持任务报告、方案安排、视觉专家评审、训练方案和大模型微调方案。未开启真实 LLM 或 API 不可用时会回退本地规则。

`/agents/tools` 提供标准化 Agent Tool Registry，返回每个工具的名称、输入输出 schema、风险等级、是否需要人工确认、是否启动长任务和对应内部 API。`/agents/runs` 可按 `project_id` 查询智能体运行历史，`/agents/runs/{agent_run_id}/trace` 提供智能体运行 trace，便于回看意图、计划、工具调用参数、工具结果和最终响应。

`/agents/management-export` 面向外部智能体管理平台，按登记格式导出系统必备智能体名称、版本、类型、描述、Prompt 维护方式、主调用 Endpoint、认证方式和建议初始状态。敏感字段只返回 `${AGENT_PLATFORM_TOKEN}` 等占位符，不返回真实密钥。
