# 工作记录：统一后端 API 框架

日期：2026-10-27
状态：5001 菜谱精细化服务已迁移至 FastAPI；8003 工艺/图谱服务原已使用 FastAPI。

## 修改内容

- 将 `cooking-process/backend/services/recipe/app.py` 从 Flask 应用迁移为 FastAPI，保留 `GET /api/health`、`POST /api/process`、原请求字段和 SSE 的 `start/progress/complete/error` 事件格式。
- 增加 Pydantic 请求模型、CORS 中间件、FastAPI `/docs` 与 `/openapi.json` 文档。
- 替换 recipe 服务 Flask 依赖为 FastAPI/Uvicorn；更新 `start_api.py` 和工作区 `start.py`，均使用 Uvicorn 启动 `app:app`。
- 更新菜谱服务运行说明和 CulinaryMaster 内部 API 文档，明确 FastAPI 实现位置。
- 新增离线接口测试，覆盖健康检查、菜名校验和 SSE 事件契约。

## 验证

- `python -m py_compile app.py start_api.py test_app.py` 通过。
- recipe 服务离线测试 3 项通过；测试替换模型调用，不需要真实 API Key 或外部 LLM。
- `CulinaryMaster` 的 `npm run test:internal-api` 契约检查 5 项通过。
- 未启动常驻服务，未做真实 LLM 或 Neo4j 联调。
