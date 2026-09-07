# 智能体集成

外部平台以 `{BACKEND_BASE_URL}` 替换实际服务地址，并由部署环境提供 `${AGENT_PLATFORM_TOKEN}`。

| 用途 | 接口 |
| --- | --- |
| 智能体登记信息 | `GET /api/v1/agents/management-export` |
| 运行状态 | `GET /api/v1/agents/settings/status` |
| 工具注册表 | `GET /api/v1/agents/tools` |
| 任务执行 | `POST /api/v1/agents/tasks` |
| 编排执行 | `POST /api/v1/agents/orchestrations` |
| 运行 Trace | `GET /api/v1/agents/runs/{agent_run_id}/trace` |

```json
{
  "project_id": "proj_xxx",
  "task_type": "training_plan",
  "title": "生成小模型训练方案",
  "user_requirement": "根据当前数据集和 24GB 显存生成训练方案",
  "context": {},
  "provider_config_id": null,
  "allow_rule_fallback": false
}
```

支持 `training_plan`、`big_model_plan`、`task_report`、`vision_expert_review`、`plan_schedule`。工具注册表描述输入输出 Schema、风险、项目上下文、人工确认和长任务属性；调用方应通过注册表发现工具，不依赖硬编码路径。

Trace 包含请求、意图、计划、工具参数和结果、最终结果、错误与时间，不包含密钥或模型隐藏推理过程。生产接入应增加 RBAC、项目隔离、密钥加密、上传扫描、资源锁和成本/延迟观测。
