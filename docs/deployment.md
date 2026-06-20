# 部署

服务器固定路径：

```bash
cd /home/cgz/HSJ/Agent/agent-service-toolkit-main
```

## 后端

```bash
cd /home/cgz/HSJ/Agent/agent-service-toolkit-main
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
export DATABASE_URL=sqlite:////home/cgz/HSJ/Agent/agent-service-toolkit-main/data/platform_runtime/platform.db
bash run_platform_backend.sh
```

也可以直接使用脚本：

```bash
bash run_platform_backend.sh
```

## 前端

```bash
cd /home/cgz/HSJ/Agent/agent-service-toolkit-main/frontend
npm install
npm run dev -- --host 0.0.0.0 --port 5173
```

也可以直接使用脚本：

```bash
bash run_platform_frontend.sh
```

## Docker Compose

```bash
cd /home/cgz/HSJ/Agent/agent-service-toolkit-main
docker compose up --build
```

## 访问地址

- 后端 API: `http://服务器IP:8080/api/v1`
- OpenAPI 文档: `http://服务器IP:8080/docs`
- 前端页面: `http://服务器IP:5173`

新平台默认使用 FastAPI + React。
