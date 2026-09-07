# Frontend

最小 React + TypeScript + Vite 前端骨架，用于串通通用缺陷检测智能体平台主流程。

```bash
cd frontend
npm install
npm run dev
```

## API 网关

复制 `.env.example` 为 `.env`，在 `VITE_API_GATEWAY` 中填写后端网关地址。开发服务器会将所有 `/api` 请求转发到该地址：

```env
VITE_API_GATEWAY=http://192.168.4.51:8080
```

默认值为 `http://127.0.0.1:8080`。修改 `.env` 后需要重启 `npm run dev`。

如果前端以静态文件独立部署、无法使用 Vite 代理，则在构建前额外配置 `VITE_API_BASE`，例如 `http://192.168.4.51:8080`。
