# Training Pipeline

当前训练链路支持 dry-run 与第一版真实缺陷分类训练：

1. 数据集创建与校验生成 DatasetProfile。
2. TrainingPlannerService 基于任务类型、数据规模、类别分布、资源配置、延迟模式和业务优先级生成 TrainingPlan。
3. TrainingRunRepository 创建 TrainingRun。
4. `dry_run=true` 时立即模拟训练并注册 candidate ModelVersion。
5. `dry_run=false` 且 `ENABLE_REAL_TRAINING=true` 时，缺陷分类任务使用 PyTorch/torchvision 在服务器本地训练并导出 `.pt` 模型。
6. 检测、分割、异常检测的真实训练会先生成框架训练命令，后续接入 YOLO、PatchCore 等专用 Trainer。

真实训练可选依赖：

```bash
python -m pip install -e ".[real-training]"
export ENABLE_REAL_TRAINING=true
bash run_platform_all.sh
```

设备选择：

```bash
# 默认 auto：优先 CUDA，遇到 CUDA/CUBLAS 显存分配失败会自动降级 CPU
export TRAINING_DEVICE=auto

# 显存紧张或 CUDA 被其他进程占用时，建议直接强制 CPU
export TRAINING_DEVICE=cpu
```

训练产物：

- 模型文件：`/home/cgz/HSJ/Agent/platform_runtime/training_runs/{training_run_id}/model.pt`
- 指标：`metrics.json`
- 模型清单：`manifest.json`
- 训练完成后自动注册为 candidate 模型版本。

API：

- `POST /api/v1/training/plans`
- `POST /api/v1/training/runs`
- `GET /api/v1/training/runs`
- `GET /api/v1/training/runs/{training_run_id}`
- `POST /api/v1/training/runs/{training_run_id}/cancel`
