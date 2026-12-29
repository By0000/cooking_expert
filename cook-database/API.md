# API 文档入口

完整 HTTP 接入、请求字段、异步任务和错误处理见 [docs/API.md](docs/API.md)。

正式前端：`http://127.0.0.1:5174`；独立管理后端：`http://127.0.0.1:8004`。Vite `/api` 只代理 8004；8004 通过 `cook-data-core` 直接连接共享注册表，不转发 8003。

后端缺失能力和只读边界见 [docs/BACKEND-GAPS.md](docs/BACKEND-GAPS.md)。
