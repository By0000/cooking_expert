# 知识库模块开发进度

## 已完成

- 核对当前源码：资产注册表位于 `src/cooking/infra/registry`，菜谱服务位于 `src/cooking/recipes/service.py`，工艺校验位于 `src/cooking/process/validator.py`，前端入口位于 `frontend/src/main.jsx`。
- 新增 `KnowledgeBaseService`，从真实 SQLite 注册表和 JSON 资产聚合 raw、refined、process、device 四层记录，支持搜索、设备筛选、分页、版本详情和来源。
- 新增 `/api/kb/records`、详情、影响检查、编辑、归档、恢复和 `/api/kb/graphs/{recipe_id}` 接口。图谱管理接口只读取已有登记，不调用生成服务。
- 新增 `kb_archive`、`kb_events` 表。旧数据库启动时会自动执行 `CREATE TABLE IF NOT EXISTS` 迁移，保存人工修改版本和审计事件。
- 新增知识库管理页面和左侧导航入口，包含四类记录、回收站状态、JSON 详情、历史修订、节点编辑入口和图谱状态卡片。

## 验证

- `python -m compileall -q src/cooking/kb src/apps/api/main.py`：通过。
- `npm run build`（`frontend`）：通过。
- 隔离目录 `var/kb-smoke`：验证空库查询、真实 recipe 资产列表、详情、refined 归档及回收站过滤。
- ASGI 隔离请求 `GET /api/kb/records?layer=raw&page_size=1`：返回 200，分页结构和真实资产可读。

## 当前限制

- 原始菜谱的新增、原文异步编辑和整菜软删除继续复用既有 `/api/recipes` 接口；知识库页不重复实现编译入口。
- OpenFire 的可写字段取决于实际资产 schema；未知调用仍只读。
- 现有仓库测试环境的 `C:\Users\user\AppData\Local\Temp\pytest-of-user` 无读取权限，pytest fixture 无法创建临时目录；另有历史 `test_registry_schema.py` 与仓库已有扩展表断言冲突，未因本模块回退旧表。


## Round 2 completed

- The raw recipe tab now offers create, view, edit, whole-recipe soft delete, and restore. TXT, Markdown, and structured JSON files are passed to the existing RecipeService.
- Process details now expose a real SVG graph. Standard nodes come from root_function/children; device nodes come from BTBU calls or Midea cooking_workflow. Solid edges represent containment/sequence and dashed edges represent depends_on.
- Clicking a node opens an attribute editor. Successful saves append a revision and reload using the returned revision key. BTBU and Midea assets remain independent.
- Historical recipe revision lookup, standard-process archive protection, stable pagination, active-task protection, and multi-device isolation have regression coverage.

## Round 2 verification

- `tests/unit/test_kb_management.py`, `tests/unit/test_kb_round2.py`, and `tests/unit/test_registry_schema.py`: 6 passed (including Midea graph coverage).
- Pytest uses a fresh `var/kb-round2-test-<guid>` directory with `TEMP`, `TMP`, `TMPDIR`, and `--basetemp`; it no longer depends on the restricted system pytest directory.
- Full regression: 393 passed and 7 failed. The failures are existing repository conflicts: import boundary tests reject already-present agent/legacy paths, the destructive-route test rejects the explicitly required recoverable DELETE route, `secrets.toml.example` is absent from the dirty workspace, and the runtime dependency script fails. No KB-specific test failed.
- Browser automation was unavailable and the existing Edge window was not authorized, so screenshot evidence was not generated. `docs/codex-kb/SCREENSHOTS.md` records the exact capture steps.

## Remaining limits

- OpenFire write-back remains limited to verified runtime schemas; unknown fields stay read-only.
- The API now derives a stale source status for device assets whose process provenance no longer matches the current process. The complete legacy download/cache bypass audit remains pending.
