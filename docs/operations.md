# 本地运行与运维

## 环境划分

本地与服务器使用不同环境文件，避免路径和端口混用。

```powershell
Copy-Item .env.local.example .env.local
.\run_platform_backend.ps1 -Environment local
```

服务器或 Docker 运行前复制 `.env.server.example` 为 `.env.server`。本地运行数据写入 `./runtime/local`，服务器运行数据写入 `./runtime/server`。

```bash
python -m pip install -e ".[dev]"
cp .env.example .env
bash run_platform_backend.sh
bash run_platform_frontend.sh -- --port 5173
```

后端默认监听 8080，前端默认监听 5173；也可执行 `bash run_platform_all.sh`。运行数据默认写入项目上级目录 `platform_runtime`，不应提交到 Git。

关键配置：

```env
DATA_DIR=../platform_runtime
DATABASE_URL=sqlite:///../platform_runtime/platform.db
ENABLE_REAL_TRAINING=false
ENABLE_REAL_INFERENCE=false
ENABLE_REAL_LLM=false
LLM_ENCRYPTION_KEY=
ENABLE_MODEL_ASSET_EXECUTION=false
```

## DeepSeek 与外部模型 API

先为当前环境生成一次加密主密钥，并将输出写入 `.env.local` 或服务器的密钥管理系统。这个值不能提交到 Git，且不能随意更换；更换后，已保存的 API Key 将无法解密。

```powershell
& .\.venv\Scripts\python.exe -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

```env
ENABLE_REAL_LLM=true
LLM_ENCRYPTION_KEY=粘贴上一步生成的值
```

重启后端后，在“智能体 → API 池与额度”添加 DeepSeek 配置：供应商选择 `DeepSeek`，模型默认 `deepseek-chat`，Base URL 为 `https://api.deepseek.com`。输入的 API Key 只会发送到后端一次，以 Fernet 认证加密后保存；列表和接口不会返回明文。

已有的旧 API 配置会标记为“需要重新录入密钥”。这是预期行为：系统不会在升级时读取或迁移旧明文密钥。

启动脚本会执行 `alembic upgrade head`。容器运行：`docker compose up --build`。

当前最低数据集格式是分类目录或 zip：`dataset/类别名/图片.jpg`。体检会统计图片数、类别分布、重复文件和损坏文件。

默认训练与推理为 mock/dry-run。启用真实分类训练前安装 `.[real-training]` 并设定 `ENABLE_REAL_TRAINING=true`；`TRAINING_DEVICE=auto` 优先 CUDA，异常时降级 CPU。

日常校验：`pytest tests/platform` 与 `npm --prefix frontend run build`。`.codex-pytest-tmp*`、`.pytest_cache`、`.tmp`、`frontend/dist`、运行数据和 `.env` 均为本地生成物，不应提交。
