# 复审与记忆闭环

复审闭环已经使用数据库仓储承载，核心链路如下：

1. 推理任务生成 `InferenceResult`。
2. 路由策略判断样本需要人工确认时，创建 `ReviewTask`。
3. 专家提交 `ReviewDecision` 后，`ReviewTask` 变为 `resolved`。
4. 对应 `InferenceResult` 会写入最终类别、最终判定，并标记为主动学习候选。
5. 如果专家修改标签或填写备注，系统会沉淀一条 `MemoryItem`。
6. 全链路写入 `AuditLog`，方便后续审计和回放。

## 相关 API

- `GET /api/v1/review/tasks`
- `GET /api/v1/review/tasks/{review_task_id}`
- `POST /api/v1/review/tasks/{review_task_id}/decision`
- `GET /api/v1/memory`
- `POST /api/v1/memory`
- `POST /api/v1/memory/search`

## 当前策略

记忆检索先使用关键词重叠和专家确认加权的 mock scoring，接口结构已经为后续向量库留好位置：`embedding_ref`、`defect_type`、`tags` 和 `expert_verified` 都会写入数据库。

后续可替换为真实向量检索，建议优先接入 Milvus、Qdrant 或 pgvector，并保持当前 API 响应格式不变。
