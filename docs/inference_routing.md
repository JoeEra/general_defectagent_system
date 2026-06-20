# Inference Routing

当前实现数据库版 mock batch inference 和规则路由：

- 高置信、低风险：`accept`
- 中置信：`call_big_model`
- 低置信或记忆冲突：`create_review_task`
- 高 OOD 或高风险：`create_alert`

支持 `speed_first`、`balanced`、`quality_first` 三种模式。触发复审或告警时自动创建 ReviewTask。

M6 当前 API：

- `POST /api/v1/inference/thresholds`
- `GET /api/v1/inference/thresholds`
- `POST /api/v1/inference/jobs`
- `GET /api/v1/inference/jobs`
- `GET /api/v1/inference/jobs/{inference_job_id}`
- `GET /api/v1/inference/jobs/{inference_job_id}/results`
- `GET /api/v1/inference/jobs/{inference_job_id}/export`

推理默认使用 mock runtime。每张图单独生成 InferenceResult，单图异常不会阻断整个任务。
