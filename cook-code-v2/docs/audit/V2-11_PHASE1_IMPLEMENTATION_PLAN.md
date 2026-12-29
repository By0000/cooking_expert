# V2-11 第一阶段实施方案：菜谱管理与人工审核闭环

- 日期：2026-12-16
- 角色：DeepSeek（技术分析与实施方案设计，未修改项目源码、配置或运行数据）
- V2 代码根：`D:/work/cook-code-v2`（分析时提交 `5ac8c90`；工作区已有未提交改动：`README.md`、`config/graph.toml`、`config/llm.toml`、删除的 `secrets.toml.example`、`docs/audit/V2-10_DEEPSEEK_FINAL_REVIEW.md`、`docs/audit/V2_FUNCTIONAL_PARITY_AUDIT.md`、`frontend/check-interface.mjs`，Codex 不得回退或覆盖）
- 旧项目根：`D:/work/cooking-code`（只读）
- 范围：V2-11 第一阶段「菜谱管理 + 四层菜谱内容管理 + 人工审核闭环 + TXT/MD/批量导入 + 前端交互」
- 说明：本文所有行号均来自当前实际源码；未实际读取或无法确认的内容标记 `UNKNOWN`。运行库统计为对 `var/graph-demo/registry.sqlite3` 的只读查询。

---

## 0. 结论摘要与需先拍板事项

### 0.1 关键事实

1. **V2 的底层已经具备，主要是没有接线和持久化**：
   - Compiler 已能返回 `pending_review` 和 `failed`，并已实现 `resume_from_review()`（不重跑 LLM，只重新校验并 finalize），但 `CompileResult` 没有携带 `refined`，API 仍在 `review` / `failure` 返回后直接丢弃，既不落库也没有任何查询/修改/批准/恢复路由（`src/apps/api/main.py:158-167, 254-284`；`src/cooking/compiler/pipeline.py:31-41, 84-91, 120-136`）。
   - V2 的 `get_layers()` 已按 `raw / refined / canonical / process` 读取四层（`src/cooking/infra/asset_store.py:77-85`），但 `POST /api/recipes` 和异步任务保存时都没有把 `refined` 传给 `save_compile_result()`（`src/apps/api/main.py:165, 275`；`save_compile_result()` 本身已有 `refined` 参数：`asset_store.py:34-58`）。当前运行库 47 条 `valid` 菜谱中仅 2 条有 `refined` 内容。
   - 输入适配器已按后缀支持 `.json / .txt / .md`（`src/cooking/compiler/adapters/dispatcher.py:8-36`），`text_adapter` 也已存在（`adapters/text_adapter.py:10-27`）；但 API/前端只开放了前端单文件严格 JSON 导入，TXT/MD 文件导入和多文件批量导入没有暴露。
   - 旧 8003 的人工审核闭环是真实存在且前端已接通的：文件队列 + `GET/POST save/approve/resume-review` + 原生工作台审核编辑器（`20260707-cooking-v3/cooking/server.py:1061-1108`；`auto_recipe_service.py:159-186, 258-262`；`static/app.js:1105-1273`）。V2 目前完全缺失这一段。
2. **旧项目管理端有成熟的菜谱交互，但数据层是浏览器 localStorage 原型**：
   - 旧 `CulinaryMaster` 的菜谱库有搜索、分类、按图谱菜系标签筛选、新增、编辑、删除、详情、单文件/批量 JSON/TXT 导入、前端反馈（`CulinaryMaster/src/pages/Admin/RecipeLibrary/index.tsx:16-94`；`components/RecipeEntryPanel.tsx:38-148`；`services/recipeStore.ts:88-191`；`services/recipeFileImport.ts:161-169`）。
   - 这些增删改查没有写入旧 8003 的真实数据库；旧 8003 只提供 `workspace/recipes` 文件列表/读取/上传，没有菜谱编辑/删除/分类/标签管理接口（`server.py:933-956, 1011-1026`）。旧 8003 的标签写入只在 Neo4j Agent 工具中（`graph_engine.py:163-186`、`agent_core.py:204-223`），管理端没有标签编辑页面。
3. **运行库只读统计（当前副本）**：
   - `assets` 中 266 条菜谱最新 revision 状态：`valid` 47、`legacy` 219；其中 `source_variant` 1 条，主菜谱 265 条（与已有审计的 265 口径一致）。
   - 266 条菜谱中 `canonical` 非空 54 条（`valid` 47 + `legacy` 7，含 1 条 variant）；`refined` 非空 9 条（`valid` 2 + `legacy` 7）；`raw` 为 dict 255、str 10、null 1；`raw.category` 有值的共 45 条（家常菜 22、家庭厨房 9、智能餐厅 8、川菜 4、东北菜 1、粤菜 1），其余 210 条为空；当前每条菜谱只有 1 个 revision。
   - 这些统计说明：**legacy 数据必须原样保留；现有 primary 47 条 valid 中 45 条没有 Refined 层；不能通过重建/迁移脚本静默补写，只能通过后续显式编辑/重新编译生成新 revision。**
4. **关键约束（已被现有测试锁定）**：
   - `tests/boundary/test_no_destructive_routes.py:4-12` 断言 API 源码中不得出现 `@app.delete`、`@router.delete`、`add_api_route(`、`clear`（大小写不敏感）、`switch`（大小写不敏感）。因此菜谱删除必须采用**逻辑软删除**，路由用 `POST /api/recipes/{recipe_id}/soft-delete`，不得使用 `@app.delete`；新增 API 源码也要避免出现 `clear` / `switch` 字样（包括注释和变量名）。
   - `tests/unit/test_graph.py:106-148` 已锁定资产替换/删除时共享节点保持、资产层保留的图谱语义。本阶段不得触碰 GraphProjector / Neo4j 同步 / 设备执行逻辑。

### 0.2 推荐方案要点

- **只新增 SQLite 表**：`recipe_metadata`、`reviews`、`review_events`。不改现有 `assets / revisions / generations / graph_projections / edges` 语义，不改 `revisions.status` 的 `valid/legacy` 口径，不做物理删除。
- **四层边界**：
  - `Raw`：可编辑；编辑后用原 `recipe_id` 重新走完整编译，生成新的 recipe revision 和 process revision；旧 revision 全部保留。
  - `Refined`：可编辑；仅在已有 `refined` 且能取得 refine 阶段 provenance 时允许，编辑后只重跑 `structure → validate → finalize`（复用 `run_from_refined()`），不调用早期 LLM 阶段。
  - `Canonical Recipe IR`、`Standard Process V1.2`：本阶段**只读派生资产**，只能通过 Raw/Refined/审核恢复重建；不提供直接覆盖入口，不伪造 provenance。
  - 人工审核修改的是 `structured`（审核记录中的结构化结果），批准恢复时走 `resume_from_review()` 重新校验后重建 Canonical 与 Process。
- **分类与标签**：`recipe_metadata.category` 与 `recipe_metadata.tags_json` 作为管理元数据，独立于 Canonical IR 的编译器标签 `canonical.tags`；修改分类/标签不改变资产 hash/semantic fingerprint、不触发重新编译，也不静默改写历史层。
- **重复菜谱**：新建/导入默认 `conflict=reject`：同名且语义相同视为重复复用（HIT，不新增 revision）；同名但内容不同返回 `duplicate_conflict`，不覆盖已有资产；只有显式编辑已有菜谱（`target_recipe_id`）才允许追加 revision。
- **审核闭环**：SQLite 持久化审核任务（唯一 `review_id`，不再用 `dish_id` 当主键）+ 审核历史事件表；状态机 `pending_review → resolved → completed`，旁路 `rejected / resume_failed`；批准与恢复分开接口，前端“批准并继续”连续调用，恢复失败可重试，校验仍失败回到 `pending_review` 并刷新问题列表。
- **旧项目代码不直接复制**：旧项目用的是 localStorage、JSON 文件队列、DOM 拼接和 Neo4j 写入，与 V2 架构不兼容；复用其业务语义和交互结构，用 V2 的 React/FastAPI/SQLite/AssetStore 重建。

### 0.3 需 GPT 审查拍板的事项

| 编号 | 事项 | 本方案推荐 | 备选/影响 |
| --- | --- | --- | --- |
| D1 | 菜谱删除语义 | 逻辑软删除（metadata 标记），保留资产、revision、process、projection、edge；提供恢复接口 | 物理删除被架构原则和边界测试禁止 |
| D2 | 同名不同内容的新建/导入 | 返回 `duplicate_conflict`，不自动覆盖；前端提示并可跳转编辑原菜谱 | 若要“另存为新菜谱”，需扩展 `recipe_id` 唯一命名规则，本阶段不做 |
| D3 | 分类与标签的数据归属 | 元数据表独立存储；Canonical `tags` 只读展示，编辑元数据不触发编译 | 若要求直接编辑 Canonical 标签，需要额外派生重建语义，建议放到后续阶段 |
| D4 | 审核拒绝后的处理 | `rejected` 终态，不写入资产；需要重试时重新提交编译 | 若需“退回后直接恢复编辑”，需增加 reopen 接口 |
| D5 | 批准/恢复的调用方式 | 后端分 `/approve` 与 `/resume`；前端一个按钮顺序调用，恢复校验失败自动留在待审核 | 若合并成单接口，历史审计粒度变粗，但调用更少 |
| D6 | 是否本阶段修改旧 8003 文件审核队列数据 | 不读取、不迁移旧 `Auto_Recipe/data/review/*.json`（是否存在用户待审核数据未知） | 如需导入旧审核任务，另行提供一次性导入脚本方案 |
| D7 | 文件导入是否限制大小 | 前端单文件 2 MB 限制（沿用旧 CulinaryMaster）；后端记录 `source_name`，不做服务端多部分上传落盘 | 若需更大文件或拖拽直接上传，另行设计 multipart + 配额 |
| D8 | 软删除后是否允许查看/恢复 | 列表默认不显示，`include_deleted=true` 才显示；详情返回 `deleted=true`；提供 `/restore` | 若不需要回收站 UI，可只保留后端恢复接口 |

---

## 1. 旧项目现有功能清单

旧项目不是单一系统：`CulinaryMaster` 是现行管理端/用户端 React 前端（多数管理数据存在 localStorage），`20260707-cooking-v3` 是真实 FastAPI 8003 服务（Auto_Recipe 流水线、文件审核队列、Neo4j 图谱），`cooking-process` 是更早的三服务版本。本阶段只以其中真实存在且有源码/入口的能力为准。

| 功能 | 旧项目实现位置与函数 | 实际状态 | 说明 |
| --- | --- | --- | --- |
| 菜谱列表/卡片 | `CulinaryMaster/src/pages/Admin/RecipeLibrary/index.tsx:16-86` `RecipeLibrary`、`RecipeCard` | 前端原型（localStorage） | 卡片显示分类、食材数、步骤数、状态；`loadRecipes()` 从 localStorage 读取（`recipeStore.ts:88-108`） |
| 菜谱详情 | `RecipeLibrary/index.tsx:88-94` `RecipeDetail` | 前端原型 | 展示食材、基础步骤、已保存精细化步骤、图谱 SVG；数据来自 localStorage + 8003 SVG |
| 菜谱新增/编辑 | `components/RecipeEntryPanel.tsx:38-100, 102-148` `RecipeEntryPanel`、`RecipeEditor`、`submit`；`services/recipeStore.ts:168-191` `recipeFromForm` | 前端原型 | 表单字段：菜名、分类、食材（每行）、步骤（每行）；编辑复用同一表单，仅 localStorage，没有服务端持久化 |
| 菜谱删除 | `RecipeLibrary/index.tsx:61-70` `remove/confirmRemove`；`RecipeEntryPanel.tsx` 删除按钮 | 前端原型 | 仅从 localStorage 数组过滤；没有后端删除接口（旧 8003 `graph_engine.py:121` 的 `delete_dish` 是 Neo4j 图谱删除，非菜谱库 CRUD） |
| 菜谱分类 | `RecipeEntryPanel.tsx:144` 分类输入；`recipeStore.ts:168-191` `category`；`RecipeLibrary/index.tsx:34-46,74` | 前端原型 | 单字符串分类，按分类/菜系标签过滤；没有分类字典/分类管理接口 |
| 标签管理 | `Auto_Recipe/pipeline/runner.py:115-140` 产出 `tags`；`storage/assembler.py` 组装 final_json；`graph_engine.py:163-186` `read_tags/write_tags`；`agent_core.py:204-223` | 部分存在 | 编译器自动生成维度标签；管理端没有标签编辑 UI；只有旧 Agent 能向 Neo4j 写标签；`CulinaryMaster` 的菜系筛选是从图谱标签派生（`recipeStore.ts:75-86`） |
| 菜名搜索/条件筛选 | `RecipeLibrary/index.tsx:39-46` `filtered`；`recipeStore.ts:75-86` `recipeCuisineTags` | 前端原型 | 客户端按名称/分类字符串 + 菜系标签过滤；旧 8003 `/api/search` 是图谱检索不是菜谱库搜索 |
| 历史/已有菜谱管理 | `recipeStore.ts:41-57, 88-108`；旧 8003 `server.py:933-956` 列出/读取 workspace 文件 | 混合 | `CulinaryMaster` 预置样本与浏览器记录混在一起；8003 仅文件级列表/读取，没有 revision/版本链 |
| 四层内容（旧口径） | `recipeStore.ts:41-57`（standardized/refined 预置）；`RecipeLibrary/index.tsx:93`；`pipeline/runner.py:52-82` | 部分存在 | 旧项目有 raw 输入、standardized、refined、structured(final_json) 文件；没有 V2 的 `CanonicalRecipe` IR 和 `StandardProcessIR V1.2` 资产链；`Auto_Recipe/standard_process/` 仅有 `__pycache__`，源码缺失（实现状态 `UNKNOWN`）；旧前端 `PagesPipeline.tsx:59 buildStandardProcessFile` 是展示原型 |
| 审核状态 pending_review | `Auto_Recipe/review/queue.py:21-36` `send_to_review`；`pipeline/runner.py:115-133` `_validate_and_finalize` | 真实（文件落盘） | `error` 级别 issue 时写 `Auto_Recipe/data/review/{dish_id}_review.json`，含 `dish_id/status/recipe/structured/issues/resolution`；流水线停止 |
| 审核记录读取/列表 | `cooking/auto_recipe_service.py:94-152` `get_overview`；`159-166` `get_review_detail`；`server.py:1031-1068` | 真实 | overview 汇总 inputs/outputs/reviews/failures；review detail 读取文件；审核列表过滤掉 `resolved` |
| 审核内容查看/人工修改 | `auto_recipe_service.py:169-180` `update_review`；`server.py:1071-1083`；`static/app.js:1105-1138, 1206-1241` | 真实 | 原生工作台列出 issues + JSON textarea，编辑 `structured` 后保存；不校验结构合法性，只接受 JSON 对象 |
| 审核批准 | `auto_recipe_service.py:183-186` `approve_review`；`server.py:1086-1098`；`static/app.js:1243-1273` | 真实 | 将 status 置为 `resolved` 并保存 structured/note |
| 审核拒绝 | 旧源码未发现拒绝接口/按钮（`grep` 旧 8003 与 CulinaryMaster 无 reject 语义） | **旧项目不存在** | 不能声称旧项目有拒绝能力；V2 按本轮需求新增，语义需明确 |
| 恢复编译 | `pipeline/runner.py:143-154` `resume_from_review`；`auto_recipe_service.py:258-262` `resume_review`；`server.py:1101-1108` | 真实 | 仅读取 `status=resolved` 的文件，直接 `assemble_final_json` + `save_final_json`；不重新校验、不调用 LLM；按 `dish_id` 覆盖文件，没有历史版本/审核历史 |
| 审核历史记录 | 旧审核文件按 `dish_id` 单文件覆盖，仅保留最后 `resolution.note` | **旧项目不存在历史** | 无法回溯谁在何时改了什么；V2 需新增事件表 |
| 单文件上传导入 | `cooking/server.py:1011-1026` `api_upload_recipe`；`auto_recipe_service.py:235-255` `stage_uploaded_recipe`；`static/index.html:141`、`static/app.js:569-603` | 真实 | 8003 接受 `.txt/.md/.json`，保存到 `workspace/recipes` 与 `Auto_Recipe/data/input`，立即跑 `prepare_refined_recipe`（LLM 精细化），结果进 `Auto_Recipe/data/refined`；同名文件会被覆盖写入（`stage_uploaded_recipe:243-245`：`input_path = AUTO_INPUT_DIR / filename; write_bytes`） |
| 前端单文件导入 | `CulinaryMaster/src/services/recipeFileImport.ts:161-169` `readRecipeFile`；`RecipeEntryPanel.tsx:123-138` `importFile` | 前端原型 | 仅 `.json/.txt`，2 MB 上限；支持 JSON 简单包装格式（`parseJson:74-105`）和 TXT 分段格式（`parseText:107-158`）；不支持 `.md` |
| 多文件批量导入 | `RecipeEntryPanel.tsx:41-69` `handleBatchImport`；`RecipeLibrary/index.tsx:56-60` | 前端原型 | 顺序读取 `FileList`，失败的计数，成功写入 localStorage；没有逐文件错误详情；没有重复冲突处理（`makeRecipeId` 用时间戳，见 `recipeStore.ts:36-39`） |
| 导入结果反馈 | `RecipeLibrary/index.tsx:56-60` 批量数量提示；`static/app.js:569-603` 上传状态条 | 部分 | 旧 8003 返回 `status/refined_filename/failure`；旧前端只有成功/失败文案；没有逐文件列表状态 |
| 导入失败处理 | `pipeline/runner.py:31-49, 52-69` 调用 `send_to_failed_queue`；`review/failed_queue.py:16-33`；`auto_recipe_service.py:189-207` `_enrich_pipeline_result` | 真实（文件） | adapt/standardize/refine/structure/validate 异常落 `data/failed/{dish_id}_failed.json`；旧管线某阶段失败会终止并返回 stage/error；同名 dish_id 文件覆盖 |
| 旧前端页面交互 | `CulinaryMaster/src/pages/Admin/RecipeLibrary/index.tsx`；`20260707-cooking-v3/cooking/static/app.js` | 混合 | React 管理端（增删改查/搜索/导入/详情）与 8003 原生工作台（上传/审核/批准续跑）各自独立，没有统一入口 |

旧项目明确**不存在**的能力（不应列为恢复目标）：`CulinaryMaster` 管理端内的审核页面/拒绝操作；后端菜谱 CRUD API；资产级 revision 历史链；四层内容逐层编辑；统一的服务端标签管理；旧 8003 的审核历史记录。旧项目存在但属于其他阶段的能力（图谱分层 SVG、Agent 写图谱、工艺文件库生命周期、执行任务、视频库、知识导出、设备库管理）本轮不纳入 V2-11 Phase 1 实现。

---

## 2. V2 现有功能清单

### 2.1 已有底层能力（架构保护，不重写）

| 模块 | 文件 | 现状 |
| --- | --- | --- |
| Compiler 主干 | `src/cooking/compiler/pipeline.py:48-177`、`stages/*`、`refine/*`、`structure/*`、`validation/*` | 已实现六阶段编译、待审核/失败结果、`prepare_refined_recipe`、`run_from_refined`、`resume_from_review` |
| CDM 与生命周期 | `src/cooking/cdm/canonical.py`、`types.py`、`lifecycle.py` | 已实现 `CanonicalRecipe`、`RefinedRecipe`、`StandardizedRecipe`、`StructuredRecipe` 与互转；`legacy_recipe` 保留额外业务字段 |
| AssetStore / SQLite | `src/cooking/infra/asset_store.py`、`infra/registry/sqlite.py`、`schema.sql` | 已实现 content-addressed blobs、revision 追加、semantic fingerprint、gen_key、attempt 记录、版本列表、读取、process 复用；`save_compile_result` 已有 `refined` 参数 |
| 输入适配 | `src/cooking/compiler/adapters/dispatcher.py:8-36`、`text_adapter.py`、`structured_json_adapter.py` | 已支持 `.json/.txt/.md` 文件路由；`dispatch_raw` 支持 `structured_json/text/markdown` 且已有 `source_ref` 参数 |
| 标准工艺 | `src/cooking/process/service.py:42-88`、`builder.py`、`validator.py` | 已实现 `StandardProcessIR V1.2` 构建和校验；`build_process` 从 Canonical 确定性生成 |
| API 基础 | `src/apps/api/main.py` | 已有健康检查、配置、资产、Agent、设备、菜谱列表/创建/工艺/版本/执行/图谱路由、异步 job + SSE |
| 前端基座 | `frontend/src/main.jsx`、`components.jsx`、`presentation.js`、`style.css` | React + Vite 单页应用，现有首页 + 用户端 + 管理端页面；无路由库，hash 驱动 |
| 图谱 | `src/cooking/graph/service.py`、`projector.py`、`neo4j.py` | 已有本地投影与 Neo4j 写入参数；本阶段不接入、不改 Projector 标签 |

### 2.2 与本轮范围直接相关的已有实现

| 功能点 | V2 文件与函数/行号 | 当前实现状态 | 事实说明 |
| --- | --- | --- | --- |
| 菜谱列表 | `asset_store.py:87-102 list_recipes()`；`main.py:150-155 GET /api/recipes` | 部分实现 | 返回 `recipe_id/name/status/reason/url`；只按 `recipe_id+name` 做客户端/参数过滤；跳过 `source_variant`；没有分类/标签/删除状态过滤；API 不接收 query 参数 |
| 菜谱详情/四层读取 | `main.py:245-251`；`asset_store.py:77-85 get_layers()` | 部分实现 | 返回 `raw/refined/canonical/process`；legacy 可能为 null；API 不返回 metadata、各层可用性、版本摘要 |
| 新建菜谱 | `main.py:158-167 POST /api/recipes`；`254-284 _run_job`；`asset_store.py:34-58` | 部分实现 | 只保存 `status=ok` 结果；`pending_review` 直接返回不落库；`failed` 不落库；没有传 `refined`；无重复冲突保护（同名不同内容时 `put` 会追加新 revision） |
| 编辑 Raw / Refined | 无路由；`pipeline.py:111-117 run_from_refined()` 存在 | **未实现** | 没有 `recipe_id` 覆盖机制；改名会由 `standardizer.py:16-20, 46` 生成新的 `dish_id`，变成新资产而不是原菜谱新 revision；没有把编辑后的 refined 与 provenance 接上 |
| 删除 | 无路由 | **未实现** | 无软删除/恢复；且 API 层被边界测试禁止 `@app.delete` |
| 分类/标签/筛选 | 无 metadata 表/字段/路由；`canonical.tags` 只读存在于 CDM | **未实现** | 前端仅显示名称搜索；无编辑分类/标签入口；无按状态/分类/标签筛选 |
| 版本列表 | `asset_store.py:124-134 asset_versions()`；`main.py:190-197` | 已实现 | 列出 recipe/process/artifact 草稿版本；可复用；前端 `files` 页已有查询版本按钮 |
| 审核记录生成 | `compiler/review/queue.py:6-24 review_record()`；`compiler/pipeline.py:84-85, 133, 153` | 部分实现 | 纯函数生成待审核 payload，但无持久化；`resume_from_review()` 已要求 `status=resolved` 和 `provenance` |
| 审核恢复 | `compiler/pipeline.py:120-136 resume_from_review()`；`tests/compiler_legacy/test_pipeline_recovery.py:19-116` | 底层已实现、未接线 | 可重新校验人工编辑后的 structured，无 LLM 调用；校验仍失败回到 `pending_review`；成功返回完整 `CompileResult`（但成功结果仍未带 `refined` 字段） |
| 审核错误/问题展示 | `frontend/src/main.jsx:201` 只显示 `compileJob.status === 'pending_review'` 提示；`presentation.js:11` 有中文标签 | 部分实现 | 无审核列表/详情/编辑器/历史 |
| TXT/MD 适配 | `adapters/dispatcher.py:8-26`（文件路由 `.txt/.md`）、`29-36 dispatch_raw`；`adapters/text_adapter.py:10-27`；`stages/adapt.py:5-9` | 底层已实现、未暴露 | API 无上传/导入接口；`stages/adapt.py` 调 `dispatch_raw` 时没有把 `source_ref` 传下去（`dispatch_raw` 已支持 `source_ref`） |
| 前端文件导入 | `frontend/src/main.jsx:145-154 importRecipe()` | 部分实现 | 仅单文件 `.json`，严格校验 `{name, ingredients[], steps[]}` 后填入表单；不支持 `.txt/.md`、批量、逐文件反馈、重复提示 |
| Agent 编译保存 | `src/cooking/agent/service.py:214-226` | 部分实现 | 编译成功调用 `save_compile_result(result, raw_content=...)` 未传 `refined`，需兼容修正 |

---

## 3. 功能差距对照表

| 业务能力 | 旧项目 | V2 现状 | 差距/结论 | Phase 1 处理 |
| --- | --- | --- | --- | --- |
| 菜谱新增 | `CulinaryMaster` 表单 + localStorage；8003 文件上传 | `POST /api/recipes`、`POST /api/jobs` 可新建并保存 `ok` | 缺 pending/failed 持久化、refined 保存、重复冲突、导入入口 | 补齐持久化与导入；保留原路由 |
| 菜谱编辑（Raw） | 前端原型可编辑基础字段 | 无 | 名称变更会生成新 `dish_id`；没有 revision 追加路径 | 新增原 ID 重编译接口与任务 |
| 菜谱编辑（Refined） | 前端 localStorage 保存精细化步骤 | `run_from_refined` 底层存在 | 无 API、无 refined 持久化、无 provenance 衔接 | 新增 Refined 编辑接口，复用 `run_from_refined` |
| 菜谱删除 | 前端 localStorage 删除 | 无 | 无软删除，且禁止 HTTP DELETE 路由 | 新增 metadata 软删除 + 恢复；资产零改动 |
| 分类 | 单字符串分类 + 过滤 | 无编辑/过滤；仅 raw 里有旧 category | 缺分类元数据与筛选 | metadata 表 category + PATCH + 列表筛选 |
| 标签管理 | 编译器标签 + Agent 写 Neo4j 标签（无管理 UI） | `canonical.tags` 只读 | 缺用户分类标签管理与展示 | metadata 自定义标签 + 分开展示 Canonical 标签；不写 Neo4j |
| 菜名搜索/条件筛选 | 客户端名称/分类/菜系标签 | 后端仅名称/id 过滤，前端只名称过滤 | 缺 API query 参数、缺综合筛选/状态筛选 | 扩展 `GET /api/recipes` + 前端筛选条 |
| 列表与详情 | 卡片 + 详情（食材/步骤/精细化/图谱） | 列表卡片 + 详情只有食材/步骤（canonical 或 raw 回退） | 详情缺四层 tab、版本、元数据、编辑/删除/审核入口 | 新详情组件 + 四层展示 |
| 历史菜谱管理 | localStorage 列表/旧文件；无 revision | legacy 219 条可列出，但多数层为空 | 需保证 legacy 可查、可改元数据、编辑后保留旧 revision | legacy 不迁移；UI 标明历史层缺失；Raw 编辑触发新 revision |
| 四层读取（Raw/Refined/Canonical/Process） | 旧有 raw/standardized/refined/final_json 文件 | `get_layers` 已返回四层 | 保存路径丢 refined；legacy 层为 null；前端无完整四层展示 | 修 `CompileResult.refined` 持久化 + 详情 tabs |
| 四层编辑/派生保护 | 旧仅编辑基础/Raw；无 Canonical/Process 编辑 | 无 | 需明确可编辑层与派生关系，禁止静默改写历史层 | Raw/Refined 可编辑；Canonical/Process 只读；版本追加 |
| 审核队列落库 | 旧 8003 JSON 文件落盘 | 纯函数生成后丢弃 | 换客户端/重启即丢失 | 新增 `reviews/review_events` 表 + 服务 |
| 审核内容查看/人工修改 | 旧工作台 issues + JSON textarea | 无 | 缺列表/详情/保存接口和页面 | 新 API + 审核页 JSON 编辑器（保留旧成熟交互） |
| 批准/拒绝 | 旧只有批准（resolved），无拒绝 | 无 | 缺状态机和动作 | 新增 approve/reject；拒绝不写资产 |
| 恢复编译 | 旧 `resume_from_review` 读取文件直接组装 | V2 `resume_from_review` 已实现纯校验 finalize | 缺触发入口、结果保存、失败回退 | 新增 `/resume`，复用 Compiler 恢复函数；成功后保存 revision |
| 审核历史记录 | 旧按 dish_id 覆盖文件，无历史 | 无 | 无审计快照 | `review_events` 记录创建/编辑/批准/拒绝/失败/完成 |
| TXT 导入 | 8003 上传 `.txt` 立即 refine；CulinaryMaster 客户端解析 TXT | `text_adapter` + `dispatch_file` 存在 | API/前端未开放服务端编译入口，`source_ref` 丢失 | 新增导入流程复用现有 adapter，不新写解析器 |
| MD 导入 | 8003 上传 `.md`；CulinaryMaster 不支持 MD | `text_adapter`/`.md` 路由存在 | 同上 | 新增 `.md` 导入，统一走 `input_type=markdown` |
| 多文件批量导入 | CulinaryMaster 批量 `.json/.txt` | 无 | 缺批量任务编排/逐文件状态 | 前端顺序提交 job + 结果表 |
| 导入结果反馈 | 旧粗略成功/失败 | 无 | 缺逐文件 status/recipe_id/review_id/错误 | job 结果逐行展示 + 列表刷新 |
| 重复菜谱处理 | 旧同名文件覆盖；localStorage 允许重复 | `save_compile_result` 同名不同内容会追加 revision | 会静默覆盖原菜谱最新版本 | 新建/导入冲突拒绝；相同语义复用；显式编辑才追加 |
| 导入失败处理 | 旧阶段异常写 failed 文件 | job failed 返回 stage/failure；无持久化 | 缺逐文件失败反馈 | 逐文件失败展示；本阶段不迁移旧 failed 队列（如需持久化失败表另议） |
| 前端审核入口/页面 | 旧 8003 原生工作台有；CulinaryMaster 无 | 无 | 缺管理端审核页面 | 新增管理端“人工审核”页 |

---

## 4. 旧项目可复用代码清单

| 旧文件/函数/行号 | 可复用内容 | 复用方式 | V2 落点/注意 |
| --- | --- | --- | --- |
| `20260707-cooking-v3/Auto_Recipe/review/queue.py:17-46` `review_file_path/send_to_review/load_resolved_review` | 审核 payload 字段（`dish_id/status/recipe/structured/issues/resolution`）与“未 resolved 不得恢复”的约束 | **语义复用，不复制文件队列** | V2 用 `reviews/review_events` 表保存同名字段；`resume_from_review` 继续要求 `status=resolved` |
| `Auto_Recipe/pipeline/runner.py:115-140, 143-154` `_validate_and_finalize/resume_from_review` | 校验 error → 停流水线入审核；resolved 后只组装输出不重跑 LLM | **流程语义复用** | V2 `compiler/pipeline.py:120-136` 已实现同语义且增加 provenance 校验；直接调用，不复制旧函数 |
| `cooking/auto_recipe_service.py:159-186` `get_review_detail/update_review/approve_review` | 读取审核、保存 structured/note、批准语义 | **交互/接口语义参考** | V2 增加 review_id、状态机、校验与历史；保存不直接改资产 |
| `cooking/auto_recipe_service.py:235-255` `stage_uploaded_recipe` | 按 `.txt/.md/.json` 映射 input_type，上传后进入精细化 | **输入路由思路复用** | V2 已有 `dispatcher.py`；改用 `raw_content + input_type + source_ref`，不保存用户上传到工作区文件 |
| `20260707-cooking-v3/cooking/static/app.js:1105-1138, 1206-1273`；`index.html:94` | 审核列表/问题卡片/结构化 JSON 编辑/保存/批准续跑的前端交互模式 | **交互结构参考** | React 重写；不复制 DOM 拼接/全局变量；新增拒绝/历史/状态提示 |
| `CulinaryMaster/src/pages/Admin/RecipeLibrary/index.tsx:16-94` | 菜谱库列表、搜索/分类/标签筛选、卡片、详情、删除确认的交互结构 | **交互结构参考** | React 新组件；数据改走 V2 API，不用 localStorage；图谱面板本阶段不做 |
| `CulinaryMaster/src/components/RecipeEntryPanel.tsx:38-148` | 新增/编辑弹窗、表单字段、单文件导入填充、批量导入逐文件计数 | **交互参考** | 保留表单结构；新增 TXT/MD 直编与逐文件结果表；不复用客户端 TXT 解析器 |
| `CulinaryMaster/src/services/recipeFileImport.ts:74-169` | 旧 JSON 包装格式与 TXT 分段格式的解析规则 | **参考，不直接移植** | V2 已规定 `structured_json_adapter` 只认顶层字段；TXt/MD 走 LLM `text_adapter`；如需兼容旧包装可后续再评估，不在本阶段扩张解析器 |
| `CulinaryMaster/src/services/recipeStore.ts:88-191` | 前端状态操作/编辑时是否变更的判断思路 | **仅参考，不能复用实现** | localStorage 与 V2 服务端资产模型冲突；必须改用 AssetStore + revision |
| `20260707-cooking-v3/cooking/graph_engine.py:163-186` `read_tags/write_tags` | 旧标签维度模型 | **本阶段不接入写操作** | V2 元数据标签独立表，不写 Neo4j；避免影响图谱/投影 |
| `20260707-cooking-v3/cooking/server.py:1061-1108` | 审核四接口路径语义（GET review / save / approve / resume-review） | **API 语义参考** | V2 用 `/api/reviews/{review_id}/save|approve|reject|resume`；不沿用 `dish_id` 作为文件主键 |

**不可直接复用/禁止照搬的旧实现**：所有 `localStorage` 读写、旧 `workspace`/`Auto_Recipe` 文件落盘队列、旧 DOM `innerHTML` 拼接、旧 `graph_engine` Neo4j 删除/标签写入、旧前端 mock pipeline 数据、旧 `failed_queue` 文件覆盖逻辑（是否迁移见 D6/风险）。

---

## 5. 源码定位明细

> 状态口径：已实现 / 部分实现 / 未实现。路径中旧项目相对 `D:/work/cooking-code/`，V2 相对 `D:/work/cook-code-v2/`。

### 5.1 菜谱管理与元数据

| 功能 | 旧项目文件/函数/行号 | V2 文件/类函数/行号 | 当前状态 | 存在的问题 | 修改建议 | 依赖 |
| --- | --- | --- | --- | --- | --- | --- |
| 新建菜谱 | `CulinaryMaster/src/components/RecipeEntryPanel.tsx:38-100, 102-148`；`services/recipeStore.ts:168-191` | `src/apps/api/main.py:37-40, 158-167, 254-284`；`src/cooking/infra/asset_store.py:34-58` | 部分实现 | 仅 `ok` 保存；`pending_review` 无 review_id 持久化；`failed` 丢弃；保存未传 `refined`；无 `source_name`；同名不同内容会静默追加 revision | 在 API/worker 统一走持久化服务；传 `refined=result.refined`；`pending_review` 创建 review；增设 `conflict=reject`；保留原响应字段并追加 `review_id` | Compiler pipeline、ReviewService、AssetStore、schema |
| 编辑 Raw | `CulinaryMaster/src/components/RecipeEntryPanel.tsx:72-88, 123-138`；`services/recipeStore.ts:168-191` | 无路由；`src/cooking/compiler/pipeline.py:48-91`；`compiler/standardize/standardizer.py:16-20, 46`；`compiler/stages/adapt.py:5-9` | 未实现 | 没有编辑入口；`standardize` 总是根据菜名生成 `dish_id`，改名会新建资产；`compile_recipe` 无 `recipe_id` 覆盖；无法记录编辑差异 | `compile_recipe(..., recipe_id=None)` 经 standardize 强制使用目标 `recipe_id`；新增异步 `POST /api/recipes/{id}/raw`；成功后保存新 revision，失败不覆盖当前版本 | pipeline、standardizer、AssetStore、job/SSE |
| 编辑 Refined | `CulinaryMaster/src/services/recipeStore.ts:130-147`（仅 localStorage） | `src/cooking/compiler/pipeline.py:111-117 run_from_refined`；`asset_store.py:77-85` | 未实现（底层可用） | 没有 API；没有保存 `refined`；现有 45 条 valid 无 refined；`run_from_refined` 需要 provenance；人工修改后的 refined 无历史记录 | 读取当前 `layers.refined`，从 payload 保留 `_source_provenance` 或从 canonical.provenance 截取 `adapt/standardize/refine` 阶段作为 provenance；仅合并 `name/ingredients/steps`；调用 `run_from_refined`；保存新 revision；无 refined 时返回 409 提示先重编 Raw | Compiler `run_from_refined`、provenance、AssetStore、job |
| 删除菜谱 | `CulinaryMaster/src/pages/Admin/RecipeLibrary/index.tsx:61-70`（仅 localStorage）；旧图谱删除 `graph_engine.py:121` 不适用 | 无路由；`tests/boundary/test_no_destructive_routes.py:4-12` | 未实现 | 不能物理删除历史资产；API 层禁止 `@app.delete`；需要保留 legacy/历史版本 | 新增 `recipe_metadata.deleted_at/deleted_reason`；`POST /api/recipes/{id}/soft-delete` 仅更新 metadata；新增 `/restore`；列表默认过滤；不触碰 assets/revisions/edges/projection | schema、metadata service、边界测试 |
| 分类管理 | `RecipeEntryPanel.tsx:144`；`recipeStore.ts:168-191`；`RecipeLibrary/index.tsx:34-46, 74` | 无 metadata；`canonical.tags` 存在 `cdm/canonical.py:10-24` | 未实现 | 分类只有旧 raw 中的自然字段；没有独立分类字段/接口/筛选；旧 `raw.category` 覆盖不全（210 条空） | `recipe_metadata.category` 保存用户值；缺省时从 `raw.category` 推导，再回退 canonical `菜系` 标签；`PATCH /api/recipes/{id}` 编辑；列表返回有效 category | schema、AssetStore payload 读取 |
| 标签管理 | 旧 `Auto_Recipe` final_json tags；旧 Agent `agent_core.py:204-223` `write_tags`；`graph_engine.py:163-186` | `src/cooking/compiler/structure/tags.py`；`canonical.py:10-24`；无编辑路由 | 部分实现（只读派生） | V2 标签由编译器生成，不能直接编辑；没有用户标签字段；没有按标签筛选；Agent 写 Neo4j 能力不在本阶段 | metadata 增加 `tags_json`（字符串数组）作为管理标签；返回 `canonical_tags` 与 `tags` 两个字段，前端分开展示；筛选匹配两者；不修改 canonical/process | schema、structure/tags、metadata service |
| 搜索/筛选 | `RecipeLibrary/index.tsx:39-46`；`recipeStore.ts:75-86` | `asset_store.py:87-102 list_recipes`；`main.py:150-155` | 部分实现 | 列表仅按 id/name 文本；API 不接受 query；无分类/标签/状态/删除过滤；无分页 | `RecipeService.list_recipes` 复用 `AssetStore.list_recipes(query)` 后按 metadata/status 过滤；`GET /api/recipes` 增加 `q/category/tag/asset_state/include_deleted`；保持默认返回数组和既有字段 | AssetStore、metadata、presentation |
| 列表/详情展示 | `RecipeLibrary/index.tsx:82-94` | `main.py:245-251`；`asset_store.py:77-85`；`frontend/src/main.jsx:203` | 部分实现 | 详情只有原始 `layers`，legacy 的 null 层和 refined 缺失不明确；前端仅取 raw 映射出 canonical 显示，没有四层切换、版本、元数据、编辑/删除/审核入口 | 详情 API 增加 `metadata/layers_available/latest_revision/deleted`；前端新增详情组件四层 tab + 版本 + 操作栏；复用 `ProcessTree`/`Ingredients` | API detail、frontend recipes view |
| 历史/legacy 管理 | `recipeStore.ts:88-108`；旧 workspace 文件列表 `server.py:933-956` | `asset_store.py:87-102` 跳过 variant；运行库统计 legacy 219 | 部分实现 | legacy 可列出但多数层为空；编辑 legacy 需将其转为新 revision 而不能丢旧版本；不能批量重建 | 保留 legacy 列表展示与状态标签；`Raw` tab 展示原始 raw 并允许编辑；编辑成功后新 revision 覆盖 latest，旧 legacy revision 仍在版本列表 | compiler、AssetStore revision |

### 5.2 四层内容与版本管理

| 功能 | 旧项目 | V2 现有源码 | 状态 | 问题 | 建议 | 依赖 |
| --- | --- | --- | --- | --- | --- | --- |
| Raw 层读取/编辑 | `recipeStore.ts:41-57` 预置 raw/standardized；`RecipeEntryPanel` 表单 | `asset_store.py:77-85`；`main.py:245-251`；`pipeline.py:48-91` | 读取部分实现，编辑未实现 | `raw` 可能是 dict / str / null（运行库 255/10/1）；旧 raw 字段名有 `recipeIngredient/recipeInstructions` 等；编辑后标准 `dish_id` 会变 | 详情返回原样 raw；前端规范化显示；Raw 编辑支持结构化表单（dict）与文本（str -> `input_type=text`）；新增原 ID 重编译 | pipeline、standardizer、frontend |
| Refined 层读取/编辑 | `recipeStore.ts:130-147` 保存 refined steps；`RecipeLibrary/index.tsx:93` 展示 | `asset_store.py:77-85`；`pipeline.py:94-117`；`main.py:165,275` | 读取存在，保存缺失，编辑未实现 | `CompileResult` 无 `refined`；`save_compile_result` 调用没传；现库仅 9 条 refined；编辑需要 provenance | 给 `CompileResult` 加 `refined: dict|None`；成功路径 `_finalize_result` 赋值；`_run_job`/同步 API/Agent 传 `refined=result.refined`；新增 `/refined` 编辑任务；仅 `refined` 存在时允许 | pipeline、AssetStore、asset payload provenance |
| Canonical IR | 旧项目无 V2 Canonical IR（旧只有 standardized/final_json/结构化 graph） | `src/cooking/compiler/canonicalize.py:41-110`；`cdm/canonical.py:10-52`；`validation/validator.py` | 已实现（派生只读） | 本阶段没有直接编辑入口是正确的；需向前端完整展示 ingredients/tags/phases/abstracts/steps/diagnostics；不得绕过校验写回 | 在详情 API 返回 canonical；前端只读展示；如需修改走 Raw/Refined/审核；不新增 canonical 写入 API | canonicalize、validation、frontend |
| Standard Process V1.2 | 旧 `Auto_Recipe/standard_process/` 只有 `__pycache__` 源码缺失（`UNKNOWN`）；旧前端 `PagesPipeline.tsx:59 buildStandardProcessFile` 为展示原型 | `src/cooking/process/service.py:42-88`；`builder.py:29-90`；`validator.py`；`asset_store.py:51-57,104-122` | 已实现（派生只读） | V2 已有标准工艺构建/复用/版本；本阶段不应修改 Process 结构；草稿版本可由现有 `/api/recipes/{id}/assets` 或详情版本列表读取 | 详情 Process tab 展示 `root_function`；编辑后新 process revision 由 AssetStore 自动生成；不做直接编辑 | process service、AssetStore、frontend |
| 版本/派生保护 | 旧无 revision 链；旧 localStorage 编辑直接覆盖字段 | `asset_store.py:34-75`；`registry/sqlite.py:38-71`；`pipeline.py:120-136`；`schema.sql:12-27` | 已实现底座、缺业务入口与保护 | 当前 `save_compile_result` 新建同名不同内容会 append；Raw 改名会变新资产；编辑需明确新旧 revision 关系；审核批准保存可能冲突 | `save_compile_result` 增加 `conflict` 参数（默认 `append` 兼容既有调用，API 新建/导入用 `reject`）；Raw/Refined 编辑显式传 `target_recipe_id` 允许追加；版本列表展示旧/新 revision；不修改旧 revision 的 status | AssetStore、sqlite put、tests |

### 5.3 人工审核闭环

| 环节 | 旧项目 | V2 现有源码 | 状态 | 问题 | 建议 | 依赖 |
| --- | --- | --- | --- | --- | --- | --- |
| pending_review 产生与持久化 | `Auto_Recipe/pipeline/runner.py:115-140` → `review/queue.py:21-36` 落 JSON 文件 | `pipeline.py:84-85` 返回 `CompileResult("pending_review", ...)`；`main.py:158-167, 272-279` 直接返回结果 | 未实现（仅返回） | `review_record` 只在内存；进程退出即丢；旧 `review` 按 dish_id 覆盖，V2 需要唯一 review_id | 新建 `reviews` 行（recipe/structured/issues/provenance/raw/input_type/source_name/target_recipe_id），同次写 `review_events` 创建事件；无资产写入 | schema、ReviewService、API 持久化 helper |
| 审核列表/详情 | `auto_recipe_service.py:94-152, 159-166`；`server.py:1031-1068` | 无 | 未实现 | 无 `/api/reviews`；无状态筛选/问题摘要/详情 | 新增 `GET /api/reviews?status=...` 与 `GET /api/reviews/{review_id}`；返回状态、issues、recipe_id/name、target 信息、历史入口 | schema、ReviewService、frontend |
| 人工查看/修改 | `auto_recipe_service.py:169-180`；`static/app.js:1105-1138, 1206-1241` | `review_record` 含 `structured`；`pipeline.py:120-136` 可用 | 未实现 | 无保存接口/页面；旧页面用 JSON textarea；V2 未校验 JSON 对象 | 新增 `POST /api/reviews/{id}/save`，只允许 `pending_review`，校验 `structured` 为对象，保存快照并记 `edit_saved` 事件 | ReviewService、frontend |
| 批准 | `auto_recipe_service.py:183-186`；`static/app.js:1243-1256` | `resume_from_review` 需要 `status=resolved` | 未实现 | 无 approve 接口；批准与恢复职责需拆开 | 新增 `/approve`：`pending_review -> resolved`，保存 note/可选 structured，记事件；不写资产 | ReviewService、schema |
| 拒绝 | 旧项目不存在 | 无 | 未实现（新增需求） | 需要区分“拒绝/退回”与“批准”；拒绝不应修改已有资产 | 新增 `/reject`：`pending_review -> rejected`，记录 note/事件；不写资产；已编辑的 structured 快照留存审计 | ReviewService、schema |
| 恢复编译 | `pipeline/runner.py:143-154` 直接组装输出；`auto_recipe_service.py:258-262`；`server.py:1101-1108` | `pipeline.py:120-136` 已实现重新校验 + finalize；测试 `tests/compiler_legacy/test_pipeline_recovery.py` 覆盖 | 底层已实现、未接线 | 无持久化来源；恢复后未保存资产；无失败回退；成功结果缺 refined 字段 | `/resume` 读取 `resolved/resume_failed` 记录，组装 reviewed payload 调 `resume_from_review`；仍 error -> 更新 issues、回到 `pending_review`；ok -> 经 RecipeService 保存（目标 id、冲突策略）并置 `completed`；异常置 `resume_failed`；`completed` 幂等返回已有结果 | pipeline、ReviewService、RecipeService |
| 审核历史 | 旧无（覆盖文件） | 无 | 未实现 | 没有修改前/后快照和动作记录 | 新增 `review_events`：created/edit_saved/approved/rejected/resume_validation_failed/completed/resume_failed，记录 actor/at/note/structured 快照/详情; `GET /history` 返回时间线 | schema、ReviewService、frontend |

### 5.4 文件导入

| 环节 | 旧项目 | V2 现有源码 | 状态 | 问题 | 建议 | 依赖 |
| --- | --- | --- | --- | --- | --- | --- |
| TXT/MD 解析/适配 | `server.py:1011-1026`；`auto_recipe_service.py:235-255`；`CulinaryMaster/src/services/recipeFileImport.ts:107-158` | `adapters/dispatcher.py:8-26, 29-36`；`text_adapter.py:10-27`；`stages/adapt.py:5-9` | 底层实现，未接线 | API 没有上传接口；`adapt.py` 调用 `dispatch_raw` 时丢 `source_ref`，`adapt_text` 的 `hint_name` 为空；`RecipeInput` 只有 `raw_content/input_type/file_path` | 客户端读文件文本，传 `raw_content + input_type(text/markdown) + source_name`；`compile_recipe`/`prepare_refined_recipe` 增加 `source_ref` 参数并传递到 `adapt_text`；不要复用前端旧 TXT 解析器 | `adapt.py`、`pipeline.py`、API job |
| JSON 导入 | 旧 `recipeFileImport.ts:74-105` 支持嵌套包装；旧 8003 支持 `.json` | `structured_json_adapter.py:21-45`（仅顶层 name/ingredients/steps 别名） | 部分实现 | V2 只支持顶层简单 JSON；前端 `importRecipe` 用严格数组校验；需明确兼容边界；不要悄悄丢弃字段 | 保留 V2 适配器语义；前端 `.json` 按 V2 格式解析；错误逐文件反馈；若需旧包装格式另行扩展 adapter（本阶段不做） | structured_json_adapter、frontend api |
| 单文件上传/编译 | `server.py:1011-1026`；`static/app.js:569-603` | `main.py:287-317` job + SSE；`_run_job` | 部分实现 | 仅前端 JSON 填表单，不直接编译 TXT/MD；上传结果未落 review/失败反馈不完整 | 扩展 job 输入支持 `source_name`；统一持久化结果；前端单/批量上传复用 job | T01/T03/T07 |
| 批量导入 | `RecipeEntryPanel.tsx:41-69`；`RecipeLibrary/index.tsx:56-60` | 无 | 未实现 | 没有多文件循环、逐文件状态、失败汇总 | 前端按文件顺序提交 job（受 `_job_slots` 限制），逐行记录 `queued/running/ok/pending_review/duplicate_conflict/failed`，显示成功/失败计数并刷新列表 | job API、frontend compile page |
| 重复菜谱处理 | `stage_uploaded_recipe:243-245` 同名覆盖；`recipeStore.ts:36-39` 时间戳允许重复 | `asset_store.py:41-57` 同名不同内容会 `put` 新 revision；`standardizer.py:46` 由菜名生成 dish_id | 风险点 | 不处理会静默覆盖同名菜谱最新版本；无法区分新建还是编辑 | `save_compile_result(..., conflict="reject")`：同名+语义相同按 HIT 复用；同名+语义不同抛 `DuplicateRecipeConflict`；编辑路由才显式追加；前端给出已有菜谱链接 | AssetStore conflict、API、frontend |
| 导入失败处理 | 旧阶段异常写 failed 文件；旧前端仅文案 | `main.py:272-281` job failed 事件；`pipeline.py:88-91,157-158` failed 结果 | 部分实现 | 失败原因通过 job/HTTP 返回但不持久化；批量中单文件失败不能影响其他文件；旧 `failed_queue` 文件是否需迁移 `UNKNOWN` | 批量循环捕获每个 job 的失败；页面逐文件显示 stage/error_message（脱敏）；不因单文件失败阻断其余文件；本阶段不新增 failed 表 | pipeline、job、frontend |

### 5.5 前端交互

| 交互 | 旧项目 | V2 文件/行号 | 状态 | 问题 | 建议 | 依赖 |
| --- | --- | --- | --- | --- | --- | --- |
| 页面结构/导航 | `CulinaryMaster/src/areas/AdminArea.tsx`、`App.tsx`；8003 原生工作台 `index.html` tabs | `frontend/src/main.jsx:7-20` pages/adminPages；`188-213` 渲染 | 部分实现 | 管理端只有 recipes/files/devices/settings；无审核页；recipes page inline 逻辑很长 | 管理端 `adminPages` 增加 `reviews`；新建 `recipes.jsx` / `reviews.jsx` 视图，由 App 传状态和回调；保持现有 shell/样式体系 | main.jsx、CSS、api.js |
| 菜谱列表/搜索/筛选 | `RecipeLibrary:34-77` | `main.jsx:203` | 部分实现 | 前端只 `recipes.filter(row => recipeName(row).includes(search))`，不接受分类/状态/标签，不请求后端筛选；卡片未显示分类/层状态/更新时间 | 支持服务端 query 参数 + 前端筛选条（搜索框、分类下拉、状态、标签 chips、含已删除开关）；卡片显示名称、分类、标签、状态、revision；空状态中文提示 | GET /api/recipes |
| 菜谱详情四层 | `RecipeLibrary:88-94`、`RecipeDisplay` 等 | `main.jsx:46-51, 203`；`components.jsx:39-49` | 部分实现 | 只展示 ingredients/steps，且用 raw 硬映射 fallback；未展示 refined/canonical/process 独立层；无版本/审核记录入口 | 新详情组件：四层 tab（Raw/Refined/Canonical/标准工艺）+ 可用性/缺失说明 + 元数据编辑 + 版本列表 + 审核任务入口；Process 复用 `ProcessTree` | detail API、AssetStore |
| 菜谱编辑弹窗 | `RecipeEntryPanel.tsx:102-148` | 无（只有 compile 页表单） | 未实现 | 没有编辑入口；不能选择保存 Raw/Refined；没有加载现有层数据回填 | 新增/编辑共用表单或分 tab：Raw 表单/文本、Refined 表单（仅已有 refined 时）；编辑提交后调用异步 job 并显示进度/结果；pending_review 跳审核页 | raw/refined API、jobs |
| 审核界面 | `static/app.js:1105-1273`；`index.html:94` | 无 | 未实现 | 无审核列表/详情/编辑器/历史/批准拒绝按钮 | 新建审核页：状态筛选列表、issues 卡片、structured JSON 编辑器（保留旧成熟交互）、保存/批准并继续/拒绝/重试恢复、历史时间线；完成后跳转菜谱详情 | reviews API |
| 导入/批量/反馈 | `RecipeEntryPanel.tsx:41-69, 123-142`；`static/app.js:569-603` | `main.jsx:145-154, 201` | 部分实现 | 仅单 JSON 文件；无 TXT/MD、批量、逐文件结果、重复/失败处理 | compile 页保留结构化表单；新增“批量导入并编译”区（多选 `.json/.txt/.md`），逐文件进度/结果表；`.json` 可继续支持“导入到表单”预览编辑 | job API、import helper |
| 中文展示/校验 | `presentation.js`、`RecipeLibrary` 文案 | `presentation.js:6-63, 79-86` | 部分实现 | 新增状态（resolved/rejected/completed/resume_failed）没有中文映射；错误提示未覆盖审核冲突/重复/失效 | 更新 `words`/`label`/`chinese`/`requestError`，新增审核/导入错误文案；`check-interface.mjs` 的 SSR 可见文本必须全中文 | frontend presentation、check-interface |

---

## 6. V2 需要修改的文件清单

| 文件路径 | 修改点 | 约束/说明 |
| --- | --- | --- |
| `src/cooking/compiler/pipeline.py` | 在 `CompileResult` 增加 `refined: dict[str, Any] | None = None`；`compile_recipe`/`prepare_refined_recipe` 增加可选 `recipe_id` 与 `source_ref` 参数；`standardize(...)` 透传 `recipe_id`；`_finalize_result` 与成功/恢复路径设置 `refined=refined`；确保 `resume_from_review` 返回带 refined 的结果 | 默认参数保持既有行为；不改变既有 provenance stage 顺序/哈希；不改变失败/审核 payload 字段 |
| `src/cooking/compiler/standardize/standardizer.py` | `standardize(draft, max_retry=2, recipe_id: str | None = None)`；`dish_id = recipe_id or _slugify_name(name, draft.source_ref)` | 覆盖值必须贯穿 refine/structure/canonical 的 `dish_id` 前缀；默认不传时仍走 `_slugify_name` |
| `src/cooking/compiler/stages/adapt.py` | `adapt(..., source_ref: str = "")` 并把 `source_ref` 传给 `dispatch_raw(raw_content, input_type=input_type, source_ref=source_ref)` | 仅影响 raw_content 路径的 `hint_name`/来源提示；不影响文件路径 `dispatch_file` 既有逻辑 |
| `src/cooking/infra/asset_store.py` | `save_compile_result` 增加 `conflict: Literal["append", "reject"] = "append"`；`reject` 时先计算候选 recipe payload semantic fingerprint，若既有 recipe 存在且语义不同抛出带 `recipe_id/existing_revision` 的冲突异常；语义相同走既有 HIT/复用流程 | 现有调用方默认 `append`，不破坏 `test_asset_store.py` / `test_graph.py` / Agent 测试；不得改 `put` 的 revision 追加规则和旧资产数据 |
| `src/cooking/infra/registry/schema.sql` | 追加 `recipe_metadata`、`reviews`、`review_events` 三张表与索引（见第 9 节 DDL） | 只追加 `CREATE TABLE/INDEX IF NOT EXISTS`；不改现有表定义/约束；旧库自动获得新表 |
| `src/apps/api/main.py` | 扩展 `RecipeInput`（`source_name` 可选）；统一 compile 结果持久化 helper；扩展 `GET /api/recipes` query；扩展详情响应；新增 metadata PATCH、raw/refined 异步编辑 job、soft-delete/restore、reviews 全部接口与响应模型；修改 `_run_job` 支持 `target_recipe_id`/`edit_layer`/`source_name`；对 pending_review 返回 `review_id` | **不得出现** `@app.delete`、`@router.delete`、`add_api_route(`、源码任意位置的 `clear`/`switch`（边界测试大小写不敏感，包括注释、变量、字符串）；保留既有路由签名与兼容字段 |
| `src/cooking/agent/service.py` | `compile_recipe` 分支（214-226）保存时传 `refined=result.refined`；若编译返回 `pending_review`，调用共享持久化 helper 创建审核任务而不是丢弃（保持现有 `_execute` 返回结构） | 不新增 Agent 工具，不改 Agent 对话策略；保证现有 `tests/unit/test_agent_integration.py` 通过 |
| `frontend/src/main.jsx` | pages/adminPages 增加 `reviews`（中文标题“人工审核”）；接入 `api.js`、`recipes.jsx`、`reviews.jsx`；移除 inline 菜谱列表/详情与旧单 JSON import 逻辑；compile 页委托导入组件；保留现有 10 个页面及风格 | 不引入路由库/新前端框架；保持 hash 导航、现有 loading/error 机制、现有功能（process/graph/execution/agent/files/devices/settings）不被破坏 |
| `frontend/src/style.css` | 新增列表筛选条、详情 tabs、编辑弹窗、审核卡片/JSON 编辑器、历史时间线、批量导入结果表样式 | 沿用现有 CSS 变量/风格；不合并或删除现有类 |
| `frontend/src/presentation.js` | 增加 `resolved / rejected / completed / resume_failed / pending_review / duplicate_conflict / legacy` 等标签与错误文案 | 保持 `check-interface.mjs` SSR 文本全中文断言可通过 |
| `frontend/check-interface.mjs` | `pageNames` 增加 `reviews: '人工审核'`；为新组件增加 SSR 可见文本检查（样例 props） | 不削弱现有检查；不引入真实 LLM/服务依赖 |

## 7. 需要新增的文件清单

| 文件路径 | 职责 | 关键接口/约束 |
| --- | --- | --- |
| `src/cooking/recipes/__init__.py` | 包标记 | — |
| `src/cooking/recipes/service.py` | `RecipeService`：列表筛选/详情组装、metadata 读写、软删除/恢复、持久化编译结果（含冲突处理）、Raw/Refined 编辑的编译执行辅助 | 只调用 `AssetStore` / `SQLiteAssetRepository` 既有接口；不复制资产存储；不直接写 `revisions` SQL（除 metadata 表） |
| `src/cooking/reviews/__init__.py` | 包标记 | — |
| `src/cooking/reviews/service.py` | `ReviewService`：创建审核任务、列表/详情、保存 structured/note、批准、拒绝、恢复编译、历史查询、状态机校验 | 表读写限定 SQLite；调用 `cooking.compiler.pipeline.resume_from_review` 和 `RecipeService` 保存；不导入 FastAPI |
| `frontend/src/api.js` | 共享 `api(path, options)`、`postBody(data)`、`runJob(payload, handlers)`（POST `/api/jobs` + EventSource `/api/jobs/{id}/events`）、错误消息解析 | `runJob` 只在组件内创建 EventSource，完成/失败/卸载时关闭；不把 token/路径暴露到文本 |
| `frontend/src/recipes.jsx` | `RecipeLibrary`、`RecipeDetail`、`RecipeEditorModal`、`RecipeImportPanel` 及所需纯函数（raw 规范化、layers 可用性、逐文件状态） | 只经 `api.js` 调后端；不直接读写 localStorage；复用 `components.jsx` 的基础组件 |
| `frontend/src/reviews.jsx` | `ReviewQueue`：状态筛选列表、详情、issues、structured JSON 编辑器、保存/批准/拒绝/恢复、历史时间线 | JSON 解析错误在前端阻止提交；批准后顺序调用 approve → resume，展示阶段结果 |
| `tests/unit/test_recipe_management.py` | 新测试：metadata/筛选/软删除/冲突/版本追加/refined 保存 | 使用 `tmp_path` + 现有 fake LLM/compiler 测试夹具，不连真实 LLM/Neo4j/设备 |
| `tests/unit/test_review_workflow.py` | 新测试：pending 落库、保存、批准、拒绝、恢复成功/校验失败/异常后重试、历史、幂等 | 使用临时 SQLite 与 fake LLM，避免大规模测试 |

> 说明：本文档本身路径为 `docs/audit/V2-11_PHASE1_IMPLEMENTATION_PLAN.md`，不修改任何项目源码；上述新增/修改文件是供 GPT 批准后交给 Codex 的开发清单。

---

## 8. 前端改造方案

### 8.1 总体结构

保持 V2 现有 React + Vite 单页架构，不引入路由框架；沿用 `main.jsx` 的 `page` + `location.hash` 状态切换、`Card`/`Badge`/`Empty`/`Icon`/`ProcessTree`/`Ingredients` 视觉体系。

- `pages` 增加：`reviews: { title: '人工审核', icon: 'check', section: '管理功能', description: '处理校验未通过的人工审核任务，修改结构化内容并恢复生成标准工艺。' }`
- `adminPages = ['recipes', 'reviews', 'files', 'devices', 'settings']`
- `main.jsx` 保留全局状态（`recipes`、`selected`、`detail`、`loading`、`error`、`refresh`、`selectRecipe`、`go`），将以下视图拆到新文件：
  - `recipes` 页：`<RecipeLibrary .../>` + 选中时 `<RecipeDetail .../>`
  - `reviews` 页：`<ReviewQueue .../>`
  - `compile` 页：保留表单，导入部分交给 `RecipeImportPanel`（或同文件组件），并支持从表单以外直接编译 TXT/MD
- 现有 `files` 页的资产版本查询可保留；详情页新增的版本列表复用 `/api/recipes/{recipe_id}/assets`，不重复做新接口。
- 旧 `CulinaryMaster` 的图谱 SVG 面板、图片、localStorage 模拟分析效果**不在本阶段恢复**（属于后续图谱可视化/其他阶段）。

### 8.2 菜谱库页（recipes）

**页面结构**
1. 顶部操作区：`新增菜谱`（跳 compile 或打开新增表单）、`批量导入并编译`（多选文件）、`刷新`。
2. 筛选条：
   - 搜索框：菜名/recipe_id，输入防抖 250ms 触发 `GET /api/recipes?q=...`；
   - 分类下拉：从列表返回的 `categories` 或前端聚合（空值默认“全部类别”）；
   - 状态筛选：`全部 / 已复用(HIT) / 历史(legacy) / 需更新(STALE) / 未命中(MISS)`；
   - 标签筛选：展示 `tags`/`canonical_tags` 的去重标签按钮，点击传 `tag=`；
   - 复选：`显示已删除`（`include_deleted=true`）。
3. 列表卡片：名称、分类、标签 chips、状态 Badge、`revision`、食材/步骤数（若详情未取可不显示）、操作按钮（查看/编辑/删除；已删除显示恢复）。
4. 选中后加载 `GET /api/recipes/{recipe_id}`，展示详情面板（或进入详情视图）；加载失败显示中文错误和重试。
5. 空列表/无匹配：使用现有 `Empty` 组件给中文引导。

**交互细节**
- 删除：点击后显示确认弹窗（中文提示“此操作仅做逻辑删除，历史版本和资产仍保留，可在显示已删除中恢复”）；调用 `POST /api/recipes/{id}/soft-delete`；成功后刷新列表，若当前选中则返回列表。
- 新建：点击跳 compile 页；保持 V2 原有“录入菜谱 → 编译”流程。
- 筛选请求失败时保留当前列表并显示错误条，不清空用户输入。
- 状态 Badge 继续使用 `Badge`；新增中文状态映射在 `presentation.js`。

### 8.3 菜谱详情与编辑

**四层 Tab 结构**
- Tab 顺序：`原始菜谱 Raw` → `细化菜谱 Refined` → `标准菜谱 Canonical` → `标准工艺 V1.2`。
- 顶部信息：名称、recipe_id、状态、revision、分类、标签、更新时间；操作：`编辑 Raw`、`编辑 Refined`（仅 `refined` 可用时显示）、`去审核`（如有最新待审核任务）、`刷新`、`返回`。
- 每层展示规则：
  1. **Raw**：若 raw 为对象，按 `name/ingredients/steps`（兼容 `recipeIngredient/recipeInstructions`）展示食材表与步骤列表；若 raw 为字符串，用只读文本块展示；若 null，显示“历史资产未保存原始层”。允许点击“编辑 Raw”打开编辑器。
  2. **Refined**：展示 refined 的 `name/ingredients/steps` 与可选 `_refine_report` 清洗概要（不显示内部 `_source_provenance` 字段，服务端可裁剪返回）；若为 null 显示“该资产尚未保存 Refined 层（历史资产或尚未以当前版本重新编译）”；不允许编辑，按钮禁用并提示。
  3. **Canonical**：只读展示 `ingredients`、`tags`、`phases`、`abstracts`、`steps`、`diagnostics`；提供“查看 JSON”折叠；明确标注“派生资产，只读；修改请编辑 Raw/Refined 或走审核”。不提供保存按钮。
  4. **标准工艺**：有 process 时复用 `ProcessTree` 渲染 `root_function`；无 process 显示“暂未保存标准工艺”，保留现有“查询或更新工艺”按钮；显示“派生资产，只读”。
- **版本列表**：调用 `/api/recipes/{id}/assets`，表格显示类型/状态/revision/时间/下载按钮；复用现有下载逻辑。
- **编辑 Raw**：
  - 表单字段：菜名、分类（单独走 PATCH 或提交前 PATCH）、食材每行、步骤每行；若 raw 是原始文本/旧字段无法结构化，提供纯文本编辑模式（提交 `input_type=text` / 原 raw 文本）。
  - 提交：如改了分类先 `PATCH /api/recipes/{id}`；再 `POST /api/recipes/{id}/raw` 获取 job，通过 `runJob` 展示阶段进度（adapt/standardize/refine/structure/validate/finalize）。
  - 结果：`ok/HIT` → 刷新详情并提示“已保存为第 N 版”；`pending_review` → 提示“已进入人工审核”，提供“前往审核”按钮带 `review_id`；`failed` → 保留表单内容并显示 stage/error。
- **编辑 Refined**：
  - 表单字段：名称、食材每行、步骤每行；预填当前 refined；提交 `POST /api/recipes/{id}/refined`；只重跑结构化阶段，进度展示 structure/validate/finalize。
  - 无 refined 时按钮禁用并提示先编辑/重新编译 Raw。
- **重新整理（可选操作）**：对 legacy 或缺少层但有 raw 的菜谱，Raw 编辑器允许“按现有 Raw 重新编译”，实际上是 Raw 编辑提交原内容；不自动批量执行。

### 8.4 人工审核页（reviews）

**页面结构**
- 顶部状态筛选 tabs/下拉：`待审核 pending_review`（默认）、`已批准待恢复 resolved`、`恢复失败 resume_failed`、`已完成 completed`、`已拒绝 rejected`、`全部`。
- 列表：`review_id` 简称、菜谱名/recipe_id、状态 Badge、问题数量、创建/更新时间、目标类型（新建/编辑）。点击加载详情。
- 详情面板：
  - 头部：状态、名称、`recipe_id`、`target_recipe_id`（编辑原菜谱时提示“批准后将生成原菜谱的新版本”）、问题数、时间；
  - **问题区**：逐条展示 `issues` 的 `stage/severity/message`（沿用旧“问题卡片”交互）；问题为 error 时高亮；
  - **内容区**：Tabs 或折叠显示 `recipe`（Refined 摘要，只读）与 `structured` 可编辑 JSON textarea（保留旧 JSON 编辑交互；初始加载 `structured` 格式化 JSON）；
  - 操作按钮（按状态启用）：
    - `pending_review`：`保存修改`（save）、`批准并继续`（依次 approve → resume）、`拒绝`（弹窗填写原因，可空但建议必填）；
    - `resolved`：`恢复编译`（resume）；
    - `resume_failed`：`重试恢复编译`（resume）、`拒绝`；
    - `completed`：`查看菜谱`（跳 recipes 并选中 `recipe_id`）；
    - `rejected`：只读展示拒绝备注与历史。
  - **审核历史区**：时间线展示 `review_events` 的 action 中文、时间、note、以及可展开的 structured 快照（按需加载）。
- 交互反馈：
  - 保存修改成功后更新 textarea 与历史；
  - 批准并继续：approve 成功后自动调用 resume；若返回 `pending_review`（还有校验 error）则刷新 issues、回到待审核并提示“修改后仍有校验问题，请继续处理”；若 `completed` 显示成功并给“查看菜谱”；若恢复异常显示错误并允许重试；
  - 拒绝需二次确认，成功后从默认列表消失（可在全部/已拒绝查看），已有资产无任何变化；
  - JSON 解析失败在前端阻止请求并提示具体语法错误，不把非法 JSON 发到后端。

### 8.5 菜谱录入/导入页（compile）

- 保留现有结构化表单（菜名/食材/步骤），继续走 `POST /api/jobs` 并展示 SSE 进度。
- 现有“导入菜谱文件”按钮调整：
  - 支持 `.json` 单文件读入表单预览（兼容旧行为）；
  - 新增“批量导入并编译”区域：`<input type="file" accept=".json,.txt,.md" multiple>`；选择后展示待导入文件列表和“开始导入”按钮。
- 批量导入流程（前端顺序执行，避免打满 `_job_slots`）：
  1. 每个文件读取文本（`file.size > 2MB` 本地记为失败原因“文件超过 2MB”，不提交）；
  2. 按后缀决定：`.json` 解析为对象（失败则逐文件标记失败）并 `input_type=structured_json`；`.txt` → `text`；`.md` → `markdown`；传入 `source_name=file.name`；
  3. 调用 `POST /api/jobs` 获取 `job_id`，用 `runJob` 监听 SSE，更新该文件行 `等待中/处理中/成功/待审核/重复冲突/失败`；
  4. 结果处理：
     - `ok/HIT/MISS`：记录 `recipe_id`、revision，附“查看菜谱”按钮；
     - `pending_review`：记录 `review_id`，附“前往审核”按钮；
     - `duplicate_conflict`：显示“已存在同名菜谱（不同内容），未覆盖”，附“打开已有菜谱”按钮（前端基于错误/结果中的 `recipe_id`）；
     - `failed`：显示阶段和 `failure.error_message` 的中文提示（必要时脱敏），不中断后续文件；
  5. 全部结束展示汇总“成功 X，待审核 Y，重复冲突 Z，失败 W”，刷新菜谱列表。
- 导入类型标签使用中文：`JSON 结构化`、`文本菜谱`、`Markdown 菜谱`。
- 不把用户文件路径提交给服务端；不使用前端旧 TXT 解析器，TXT/MD 直接交给 V2 `text_adapter` + LLM。

### 8.6 样式与可用性

- 复用 V2 当前蓝白/暖色变量与 `.card`/`.button`/`.badge`/`.table-scroll`；新增 `.filter-bar`、`.layer-tabs`、`.editor-modal`、`.review-card`、`.review-json`、`.history-list`、`.import-table` 等类，集中加在 `frontend/src/style.css` 末尾。
- 移动端沿用现有 media query 思路，筛选条和 tab 允许换行。
- 所有 visible 文案为简体中文，避免 `check-interface.mjs` 的英文可见文本断言失败。
- 任务进度沿用现有 `EventSource` 订阅模式；组件卸载时关闭连接。

---

## 9. 后端 API 改造方案

### 9.1 统一编译结果持久化流程

新增/改造一个应用层 helper（放在 `RecipeService` 或 `apps/api/main.py` 内的公共函数，不放进 Compiler）：

```
persist_compile_result(store, result, *, raw_content, input_type, source_name, target_recipe_id, edit_layer, review_service) -> dict
  result.status == "ok":
      decision = store.save_compile_result(result, raw_content=raw_content, refined=result.refined, conflict=("append" if target_recipe_id else "reject"))
      return {status: decision.status, recipe_id, revision: decision.recipe.revision if ..., reason}
  result.status == "pending_review":
      review = review_service.create_from_compile(result, raw_content=..., input_type=..., source_name=..., target_recipe_id=..., edit_layer=...)
      return {status: "pending_review", stage: result.stage, review_id: review.review_id, review: result.review, issues: result.diagnostics}
  result.status == "failed":
      return {status: "failed", stage: result.stage, failure: result.failure}
```

冲突异常（`DuplicateRecipeConflict`）由 API 转为 `status: "duplicate_conflict"` 结果（同步接口返回 200 或 409？建议异步 job 以 `complete` 事件携带 `status=duplicate_conflict`，同步 `POST /api/recipes` 返回 409 JSON `detail` 含 `recipe_id/existing_revision`；前端均可处理；见 9.3）。

### 9.2 已有路由变更

| 方法/路径 | 请求 | 响应变化 | 说明 |
| --- | --- | --- | --- |
| `GET /api/recipes` | query: `q`、`category`、`tag`、`asset_state`、`include_deleted` | 仍返回数组；每项增加 `category/tags/canonical_tags/revision/updated_at/deleted/layers:{raw,refined,canonical,process}` | 默认不含 `deleted`；兼容旧字段 `recipe_id/name/status/reason/url`；`asset_state` 值 `HIT/legacy/STALE/MISS` |
| `GET /api/recipes/{recipe_id}` | 无 | 增加 `metadata:{category,tags}`、`latest_revision`、`available_layers`、`deleted`、`editable:{raw,refined}`；保留 `status/layers/reason` | 已删除菜谱详情仍可读，返回 `deleted:true`；不存在 404 |
| `POST /api/recipes` | `RecipeInput` 增加可选 `source_name`；`input_type` 支持 `structured_json/text/markdown` | `ok/HIT/MISS` 保持原字段并可加 `revision`；`pending_review` 增加 `review_id`；`failed` 保持 `stage/failure`；重复冲突 409 `{detail:{status:"duplicate_conflict", recipe_id, existing_revision}}` | 编译逻辑不变；`pending_review` 现在落库；保存传 `refined=result.refined` |
| `POST /api/jobs` | 同上，另支持内部扩展参数（由新编辑路由构造） | 返回 `job_id/status` 不变；job `complete.result` 增加 `review_id/revision/status=duplicate_conflict` 等；SSE events 保持 `progress/start/complete/error` | `_run_job` 改走统一持久化 helper；保留 `future_limits.recipe_timeout_seconds` 超时逻辑 |
| `GET /api/jobs/{job_id}`、`GET /api/jobs/{job_id}/events` | 无 | 不改变协议 | 前端 `runJob` 复用 |
| `GET /api/recipes/{id}/assets`、`/process`、`/execution`、`/graph` 等 | 无 | 保持原样 | 本阶段不改设备/图谱/执行逻辑 |

### 9.3 新增路由

| 方法/路径 | 请求体/参数 | 成功响应 | 主要错误/语义 |
| --- | --- | --- | --- |
| `PATCH /api/recipes/{recipe_id}` | `{category?: str, tags?: str[]}`（字段可选，至少一个；tags 去空、去重、限长） | `{recipe_id, category, tags, updated_at}` | 404 不存在；409 `recipe_deleted`（已删除不可编辑元数据）；不改资产版本/不再编译 |
| `POST /api/recipes/{recipe_id}/raw` | `{raw_content: any, input_type: "structured_json"|"text"|"markdown" = "structured_json", source_name?: str, note?: str}` | 202 `{job_id, recipe_id, job_type:"raw_edit"}` | 404 不存在；409 `recipe_deleted`；job 用 `compile_recipe(..., recipe_id=recipe_id, source_ref=source_name)`；ok 追加 revision；pending_review 创建 `target_recipe_id=recipe_id` 的审核任务 |
| `POST /api/recipes/{recipe_id}/refined` | `{refined: {name?: str, ingredients?: any[], steps?: str[]}, note?: str}` | 202 `{job_id, recipe_id, job_type:"refined_edit"}` | 404；409 `recipe_deleted` / `refined_missing`（当前无 refined）；409 `refined_provenance_missing`；仅合并允许字段，保留 `dish_id` 与 provenance；job 调用 `run_from_refined`，ok 保存新 revision（raw 保持原值、refined 为新值）；pending_review 创建审核任务 |
| `POST /api/recipes/{recipe_id}/soft-delete` | `{reason?: str}` | `{status:"deleted", recipe_id, deleted_at}` | 幂等；不删除任何资产/版本/边/投影；不调用 Neo4j 删除；409/404 按实际存在性 |
| `POST /api/recipes/{recipe_id}/restore` | 无 | `{status:"restored", recipe_id}` | 清除 `deleted_at`；未删除时幂等返回 |
| `GET /api/reviews` | query `status`（可选，默认 `pending_review`；支持 `all`）、`limit`（默认 100） | `{reviews:[{review_id, recipe_id, target_recipe_id, name, status, issue_count, created_at, updated_at, result_recipe_revision, last_error}], counts:{pending_review:...,...}}` | 无记录返回空数组；按 `updated_at desc` 排序；不返回大 JSON |
| `GET /api/reviews/{review_id}` | 无 | 兼容字段：`{review_id, dish_id, recipe_id, target_recipe_id, name, status, recipe, structured, issues, provenance, resolution:{note}, raw_content, input_type, source_name, last_error, result_recipe_revision, result_process_revision, created_at, updated_at}` | 404 不存在；`recipe` 为 refined payload；不暴露服务端路径/密钥 |
| `POST /api/reviews/{review_id}/save` | `{structured: dict, note?: str}` | 返回更新后的详情摘要/完整详情 | 404；409 仅 `pending_review` 可保存；结构化必须是 JSON 对象且可序列化；内容可暂时不通过校验，批准/恢复时统一校验；写 `edit_saved` 历史快照 |
| `POST /api/reviews/{review_id}/approve` | `{structured?: dict, note?: str}` | `{review_id, status:"resolved", ...摘要}` | 404；409 仅 `pending_review` 可批准；若带 structured 先保存（事件顺序：edit_saved -> approved）再置 resolved；**不写资产** |
| `POST /api/reviews/{review_id}/reject` | `{note?: str}` | `{review_id, status:"rejected", ...摘要}` | 404；409 仅 `pending_review`/`resume_failed` 可拒绝；写事件；不写资产；如需强制原因可由 GPT 决定（建议前端提示填写） |
| `POST /api/reviews/{review_id}/resume` | 无 | 成功 `{status:"ok", review_id, recipe_id, decision_status:"MISS"|"HIT", revision, process_revision, url:"/api/recipes/{id}"}`；校验仍失败 `{status:"pending_review", review_id, issues:[...]}`（不视为 HTTP 错误，返回 200 便于前端刷新） | 404；409 状态不是 `resolved`/`resume_failed`（`completed` 返回 200 幂等摘要）；重复冲突返回 409 `{detail:{status:"duplicate_conflict",recipe_id,existing_revision}}` 且 review 置 `resume_failed`/记录错误；系统异常 500，review `resume_failed` 可重试 |
| `GET /api/reviews/{review_id}/history` | 无 | `{review_id, events:[{event_id, at, action, actor, note, detail, snapshot?}]}` | 404；默认返回 note/action/摘要，`?include_snapshot=1` 时返回 structured 快照 |

> API 字符串/命名禁忌：不得在 `src/apps/api/*.py` 出现 `@app.delete`、`@app.delete` 变体、`@router.delete`、`add_api_route(`、`clear`、`switch`（含注释、字段名、函数名大小写；`test_no_destructive_routes.py` 用 `source.lower()` 检查）。描述性文案尽量使用“删除/重置/切换”以外的英文标识，例如 `soft_delete`、`restore`、`reset` 可以，但不得包含 `clear`/`switch` 子串。

### 9.4 状态码与错误消息

- 统一 FastAPI `HTTPException(status_code, detail)`；前端 `requestError` 扩展处理 404（菜谱/审核任务不存在）、409（已删除/状态不允许/重复冲突/Refined 缺失）、422（字段格式）、500（编译或恢复异常）。
- 错误 detail 不返回 traceback/密钥/服务端绝对路径；审核 `last_error` 存脱敏后的错误消息（可复用 `pipeline._redact` 思路或只存 `type: message` 且过滤路径/密钥）。
- 409 重复冲突响应结构固定为 `{"detail": {"status": "duplicate_conflict", "recipe_id": "...", "existing_revision": 1, "message": "已存在同名但内容不同的菜谱，未覆盖"}}`；异步 job 的 `complete.result` 用同等字段（`status/recipe_id/existing_revision/message`）。

---

## 10. 数据存储及版本管理方案

### 10.1 新增 SQLite 表（追加到 `schema.sql`）

```sql
CREATE TABLE IF NOT EXISTS recipe_metadata (
  recipe_id TEXT PRIMARY KEY,
  category TEXT NOT NULL DEFAULT '',
  tags_json TEXT NOT NULL DEFAULT '[]',
  deleted_at TEXT,
  deleted_reason TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_recipe_metadata_deleted ON recipe_metadata(deleted_at);

CREATE TABLE IF NOT EXISTS reviews (
  review_id TEXT PRIMARY KEY,
  recipe_id TEXT NOT NULL,
  target_recipe_id TEXT,
  name TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL CHECK (status IN ('pending_review','resolved','completed','rejected','resume_failed')),
  input_type TEXT NOT NULL DEFAULT '',
  source_name TEXT NOT NULL DEFAULT '',
  edit_layer TEXT NOT NULL DEFAULT '',
  raw_content_json TEXT,
  refined_json TEXT NOT NULL,
  structured_json TEXT NOT NULL,
  issues_json TEXT NOT NULL DEFAULT '[]',
  provenance_json TEXT NOT NULL,
  resolution_note TEXT NOT NULL DEFAULT '',
  last_error TEXT NOT NULL DEFAULT '',
  result_recipe_revision INTEGER,
  result_process_revision INTEGER,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_reviews_status ON reviews(status, updated_at);
CREATE INDEX IF NOT EXISTS ix_reviews_recipe ON reviews(recipe_id, status);

CREATE TABLE IF NOT EXISTS review_events (
  event_id INTEGER PRIMARY KEY AUTOINCREMENT,
  review_id TEXT NOT NULL REFERENCES reviews(review_id),
  at TEXT NOT NULL,
  actor TEXT NOT NULL DEFAULT 'local',
  action TEXT NOT NULL CHECK (action IN (
    'created','edit_saved','approved','rejected',
    'resume_validation_failed','completed','resume_failed'
  )),
  note TEXT NOT NULL DEFAULT '',
  snapshot_json TEXT,
  detail_json TEXT
);
CREATE INDEX IF NOT EXISTS ix_review_events_review ON review_events(review_id, event_id);
```

- 不新增 `recipe_id` 主键变更；不修改 `assets/revisions/...` 既有表结构。
- `recipe_metadata` 行按需创建（首次 PATCH 或删除/恢复时 `INSERT ... ON CONFLICT DO UPDATE`）；不批量插入 266 行，避免触碰 legacy 数据。
- `reviews` 的 `review_id` 用 `uuid4().hex`（可加 `rv_` 前缀）；`recipe_id` 保存编译产生的 dish_id（编辑时等于目标 recipe_id）；`target_recipe_id` 表示“编辑已有菜谱”，为 NULL 表示新建/导入。
- `raw_content_json = json.dumps(raw_content, ensure_ascii=False, default=str)`；若原文为长文本也无损保存，审核恢复保存资产时反序列化回原值。
- `review_events.actor` 默认 `"local"`（本机单用户）；不新增用户系统。

### 10.2 四层与版本规则

| 操作 | Raw | Refined | Canonical | Process | 资产行为 |
| --- | --- | --- | --- | --- | --- |
| 新建/导入编译成功 | 新 raw 写入新 revision | `result.refined` 写入同 revision | 新 canonical 写入同 revision | AssetStore 新建 process revision + edge | 新建 `recipe:{id}`（MISS）或语义相同 HIT；同名不同内容 `conflict=reject` |
| 编辑 Raw | 新 raw | 重算新 refined | 重算新 canonical | 重算新 process | 同一 `recipe_id` 追加 recipe revision 和 process revision；旧 revision/旧 process/旧 edge 保留 |
| 编辑 Refined | 保留当前 raw | 人工修改后新 refined | 由 `run_from_refined` 重算 canonical | 重算 process | 同一 `recipe_id` 追加 revision；不调用 adapt/standardize/refine LLM |
| 审核通过恢复 | 审核创建时保存的 raw | 审核 `recipe`（refined） | `resume_from_review` 从结构化重建 | 重建 process | 新建任务写入新 recipe/process revision；编辑任务追加同一 id revision；若新任务冲突按规则处理 |
| 元数据 PATCH | 不变 | 不变 | 不变 | 不变 | 只更新 `recipe_metadata` |
| 软删除/恢复 | 不变 | 不变 | 不变 | 不变 | 只更新 `recipe_metadata.deleted_at`；资产/版本/图谱投影不动 |
| Legacy 历史 | 原样 | 原样 | 原样（多为 null） | 原样（多无） | 不批量改；编辑 Raw 后生成新 valid revision，旧 legacy revision 保留可查 |

### 10.3 Provenance 与 hash 保护

- `CompileResult` 增加 `refined` 不改变已有 provenance 阶段和哈希计算；只是在最终成功结果中把已计算的 `refined` 返回出来以便持久化。
- `save_compile_result` 继续使用现有 `Provenance(self.compiler_version, ...)` 和 `content_hash`；`refined` 传入后写入 recipe payload 的 `refined` 字段，使 `semantic_fingerprint` 如实反映当前层内容（`_semantic_for` 已包含 raw/refined/canonical 内容）。
- Refined 编辑：从存储的 `refined._source_provenance`（若有）或 `canonical.provenance.stages` 截取 `adapt/standardize/refine` 阶段组成 `Provenance`，传入 `run_from_refined(refined, provenance=...)`；后续只追加 `structure/validate/finalize` 阶段，不伪造新源。
- 审核恢复：`resume_from_review` 继续要求 `status=resolved` 和 provenance；审核历史保存在 `review_events`，**不写入 Compiler provenance 的假 stage**；原始 source_hash 保持一致（对应测试 `test_pipeline_recovery.py:83-103` 的约束）。
- 版本查询：不变更 `revisions` 的 `content_hash/gen_key/status/hit_eligible` 语义；旧 revision 不修改，`get_layers` 仍取 latest（按 `revision DESC`）。仅通过现有 `AssetStore.put` 追加新 revision。
- 删除不调用 `GraphProjector`/`project_recipe(delete=True)`/Neo4j，不删除 `graph_projections` 与 `edges`；图谱仍可按当前资产查询，是否从列表过滤只由 metadata 决定。

### 10.4 元数据默认值推导

- `category`：若 `recipe_metadata` 行存在则使用其值（包括用户显式设为空字符串？为区分“未设置”和“清空”，建议行存在即以其值为准，空串显示“未分类”）；无行时按以下顺序回退：`recipe.payload.raw.category`（字符串非空）→ `canonical.tags` 中 `dimension == '菜系'` 的首个值 → `''`。
- `tags`（metadata）：`recipe_metadata.tags_json` 解码后的字符串数组；无行时 `[]`。
- `canonical_tags`：`recipe.payload.canonical.tags` 原样（字典列表，可能为空）；legacy 无 canonical 时回退空数组。
- 列表返回 `layers` 布尔值通过轻量读取/存在性判断生成（不强制加载全部 blob）；详情直接返回 `get_layers` 原值。

---

## 11. 人工审核恢复方案（详细流程）

### 11.1 状态机

```
                    +--------------------+
 create pending --->|  pending_review    |
                    +--------------------+
                       |       |       |
             save/edit |       |       | reject (note)
                (loop) |       |       v
                       |       |   +----------+
                       |       |   | rejected | (终态，资产不变)
                       |       |   +----------+
                       |       v
                       |  approve (structured/note)
                       |       |
                       |       v
                       |  +----------+
                       +->| resolved |
                          +----------+
                           |       |
            resume ok      |       | resume validation error
                           v       v
                    +-----------+  +------------------+
                    | completed |  | pending_review   | (更新 issues，需重新批准)
                    +-----------+  +------------------+
                           ^
                           | resume 成功重试
                    +---------------+
                    | resume_failed | (系统异常/保存冲突，可 resume 重试或 reject)
                    +---------------+
```

### 11.2 关键步骤（与接口、表对应）

1. **产生待审核**：`compile_recipe` 返回 `status=pending_review`，其 `review` 字段已含 `dish_id/recipe(refined)/structured/issues/provenance/resolution`（`pipeline.py:84-85`）。持久化 helper 调用 `ReviewService.create_from_compile()`：
   - `recipe_id = result.review["dish_id"]`（若目标编辑应等于 `target_recipe_id`；若不一致，保存 `target_recipe_id` 并在恢复时拒绝或修正，建议在编译时通过 `recipe_id` 覆盖保证一致）；
   - 写 `reviews` 行（`pending_review`）+ `review_events(action='created')`；
   - 返回 `review_id`；**不写任何资产**，因此编辑场景下用户原有菜谱仍保持旧 revision 可用。
2. **查看/修改**：`GET /api/reviews/{id}` 返回 `recipe/structured/issues/provenance/raw`；保存 `structured` 仅更新 `structured_json`、`resolution_note` 并追加 `edit_saved` 事件（`snapshot_json` 保存当前 structured，`detail_json` 可记录修改前后 hash）。保存时不强制校验结构完整性，允许人类分步编辑；但必须是 JSON 对象，保证后续可反序列化。
3. **批准**：`/approve` 只做状态迁移和快照：若请求带 `structured` 先按保存逻辑落盘并记录 `edit_saved`；更新 `resolution_note`、`status='resolved'`；插入 `approved` 事件（snapshot 当前 structured）。批准后仍不写资产，等待恢复步骤。
4. **恢复编译**：`/resume` 仅允许 `resolved`/`resume_failed`：
   - 组装：
     ```
     reviewed = {
       "dish_id": row.recipe_id,
       "status": "resolved",
       "recipe": json.loads(row.refined_json),
       "structured": json.loads(row.structured_json),
       "issues": json.loads(row.issues_json),
       "provenance": json.loads(row.provenance_json),
     }
     ```
   - 调用 `resume_from_review(reviewed)`（不调用 LLM，不重跑 adapt/standardize/refine/structure）。
   - 若返回 `status == "pending_review"`：这是人工修改后仍有校验 error，**不是系统故障**；更新 `issues_json`（来自 `result.review["issues"]`），状态回到 `pending_review`，`last_error` 清空（或记录摘要），追加 `resume_validation_failed` 事件；返回 200 `{status:"pending_review", issues:[...]}`；不写资产，不覆盖原 issues 历史（事件保存本次问题）。
   - 若返回 `status == "failed"`（恢复阶段异常）：状态 `resume_failed`，写 `last_error`，追加 `resume_failed` 事件；返回 500 或 200 错误对象由前端展示；可重试。
   - 若返回 `status == "ok"`：
     - `result.refined` 已由 T01 填入；
     - 调用 `RecipeService.save_compiled_result(result, raw_content=json.loads(row.raw_content_json), refined=result.refined, target_recipe_id=row.target_recipe_id, conflict=("append" if row.target_recipe_id else "reject"))`；
     - 若目标为新菜谱（`target_recipe_id is None`）且保存时发现同名不同内容冲突：捕获 `DuplicateRecipeConflict`，状态 `resume_failed`（`last_error` 写冲突说明），记录 `resume_failed` 事件，返回 409 冲突详情；人工可选择拒绝或后续另案；
     - 保存成功：状态 `completed`，写 `result_recipe_revision`（取 decision.recipe.revision；若 decision 为 HIT 无新 revision，取已有 latest revision）、`result_process_revision`、`last_error=''`；追加 `completed` 事件（detail 含 decision status、revision、url）；返回成功结果（前端可跳 `recipe_id`）。
   - `status == "completed"` 再次 `/resume`：幂等返回 `{status:"ok"/"completed", review_id, recipe_id, revision, ...}`，不追加 revision、不新增事件（或仅记录重复请求？建议不新增业务事件）。
5. **拒绝**：`/reject` 仅允许 `pending_review` 或 `resume_failed`；更新 `status='rejected'`、`resolution_note`、追加 `rejected` 事件；不写资产、不删除已有 revision。拒绝后默认列表不显示，可在“全部/已拒绝”查看历史。
6. **历史**：`GET /api/reviews/{id}/history` 按 `event_id` 正序返回 `created/edit_saved/approved/rejected/resume_validation_failed/completed/resume_failed`；时间线可展开 `snapshot_json`（structured 内容）查看每次修改后内容；`detail_json` 放 issue 数、验证错误摘要、decision 状态、revision、错误类型等。
7. **重启恢复**：审核任务全部在 SQLite，不依赖内存 `_jobs`；服务重启后待审核列表、已修改内容、状态仍存在；`_jobs` 本身仍为内存任务（既有实现），编译进行中重启会丢失该次 job，但已返回的 pending_review 已落库，不会丢审核任务。

### 11.3 审核与四层/版本的一致性

- 审核通过后的保存必须复用 `AssetStore.save_compile_result()`，不得手工拼接资产 JSON 直接写 components；保证 `provenance/generation/gen_key/edge` 一致。
- 对编辑已有菜谱的审核任务，`target_recipe_id` 必须等于原 `recipe_id`；批准/恢复前校验 `row.recipe_id == target_recipe_id`，不一致返回 409 `review_target_mismatch`，避免审核结果写到错误菜谱。
- 如果目标菜谱在审核期间被软删除，恢复保存前检查 metadata.deleted_at：建议返回 409 `recipe_deleted`，保持 review 为 `resolved`/`resume_failed`，待恢复菜谱后再继续（不自动恢复菜谱，不把资产写到隐藏菜谱上）。
- 审核任务可保留多份同 `recipe_id` 的历史任务（每次提交唯一 `review_id`），不按 `dish_id` 覆盖旧记录；这修复了旧项目文件按 dish_id 覆盖导致的审核历史丢失问题。

---

## 12. Codex 分步开发任务清单

> 执行顺序建议：`T01 → T02 → (T03 || T04) → (T05 || T06 || T07) → T08`。每个任务完成即运行该任务指定的小范围测试，不执行全量大测试，不连接真实 LLM/Neo4j/设备。Codex 不得修改旧项目 `D:/work/cooking-code`，不得覆盖工作区已有未提交改动。

### T01 — Compiler/AssetStore 最小扩展（refined 输出、recipe_id 覆盖、source_ref、冲突策略）

- **目标**：让编译结果能安全持久化 Refined、编辑保持原 recipe_id、导入来源提示可传递、新建同名冲突可控。
- **涉及文件**：`src/cooking/compiler/pipeline.py`、`src/cooking/compiler/standardize/standardizer.py`、`src/cooking/compiler/stages/adapt.py`、`src/cooking/infra/asset_store.py`、`src/cooking/agent/service.py`、`tests/unit/test_asset_store.py`（仅新增测试或独立测试文件）。
- **修改内容**：
  1. `CompileResult` 增加 `refined: dict[str, Any] | None = None`；成功路径 `_finalize_result` 与 `compile_recipe`、`run_from_refined`、`resume_from_review` 返回均带 `refined`；`pending_review` 的 `review.recipe` 仍保持原结构。
  2. `compile_recipe`、`prepare_refined_recipe` 增加可选 `recipe_id: str | None = None`、`source_ref: str = ""`；`standardize` 增加 `recipe_id` 参数并在输出 `dish_id` 时优先使用；`adapt` 增加 `source_ref` 并传给 `dispatch_raw`。
  3. `AssetStore.save_compile_result` 增加 `conflict: Literal["append","reject"] = "append"`；`reject` 时若已有 recipe 且候选 semantic 与现有不同，抛出 `DuplicateRecipeConflict`（新异常含 `recipe_id/existing_revision`）；语义相同继续走既有 HIT/复用逻辑；默认 `append` 保持原行为。
  4. `AgentService` 第 224 行调用补充 `refined=result.refined`；若编译返回 pending_review，调用后续（T03 后）共享持久化 helper 或至少不丢 refined（T01 先保证传参；审核落库在 T03/T04 接入）。
- **不允许破坏**：现有 compiler 阶段顺序、provenance 哈希与阶段断言（`test_pipeline_recovery.py`、`test_pipeline_*`、`test_golden_integrity.py` 等）；默认参数下任何既有调用行为；`save_compile_result` 默认 append 语义；不修改 `GraphProjector`、`process/*`、设备模块。
- **依赖**：无（T03/T04/T05 依赖本任务）。

### T02 — SQLite 新表、RecipeService（元数据/列表详情/软删除/冲突保存）

- **目标**：建立菜谱管理应用层与新增表，复用 AssetStore 完成读写、筛选、软删除与恢复。
- **涉及文件**：`src/cooking/infra/registry/schema.sql`（追加 DDL）、新增 `src/cooking/recipes/__init__.py`、`src/cooking/recipes/service.py`。
- **修改内容**：
  1. 按第 10.1 节追加三张表；不修改既有表。
  2. `RecipeService` 持有 `AssetStore`，实现：
     - `list_recipes(q="", category="", tag="", asset_state="", include_deleted=False)`：基于现有 `store.list_recipes(query)` 结果，补充 metadata、默认 category/tags、revision、updated_at、deleted、layers 可用性，支持上述过滤；默认排除已删除；保持返回字段兼容。
     - `get_recipe(recipe_id)`：调用 `store.get_layers`，补充 metadata、`available_layers`、`latest_revision`、`deleted`、`editable`；不存在抛 KeyError/自定义 NotFound。
     - `update_metadata(recipe_id, category=None, tags=None)`：按需 upsert `recipe_metadata`；校验 tags 字符串列表、去空去重、长度限制；不修改资产。
     - `soft_delete(recipe_id, reason="")` / `restore(recipe_id)`：upsert metadata 的 `deleted_at`；幂等；不删除资产。
     - `save_compiled_result(result, raw_content, refined, target_recipe_id=None, conflict=...)`：调用 `store.save_compile_result`；对目标 recipe_id 一致性做检查；返回统一的 `{status, recipe_id, revision, reason}`。
     - `compile_for_raw_edit(recipe_id, raw_content, input_type, source_ref)` / `compile_for_refined_edit(recipe_id, refined_updates)` 的纯服务辅助（取出当前 raw/refined/provenance，调用 compiler，返回 CompileResult/抛业务异常；不直接创建线程）。
  3. 提供 raw 规范化/refined 合并的小函数（服务层或 API 层）：Raw 编辑时按输入类型处理；Refined 仅合并 `name/ingredients/steps`，保留 `dish_id`、其他扩展字段与 provenance；provenance 截取逻辑处理合法/缺失情况。
- **不允许破坏**：不修改 `AssetStore.put` 既有 revision 行为；不批量写旧资产 metadata；不删除/改写 legacy；不触碰 `graph_projections`/`edges`；不改变 `list_recipes` 跳过 source_variant 的规则。
- **依赖**：T01。

### T03 — 菜谱与导入 API 接线（扩展既有路由 + 新编辑/删除/恢复路由 + job）

- **目标**：把 T01/T02 接入 FastAPI，完成菜谱 CRUD（新建/编辑 Raw/Refined/软删除/恢复）、列表筛选、TXT/MD/JSON 导入、冲突反馈与 pending_review 落库。
- **涉及文件**：`src/apps/api/main.py`、`src/cooking/recipes/service.py`（补充 helper）、`src/cooking/agent/service.py`（若统一持久化）。
- **修改内容**：
  1. 扩展 `RecipeInput` 增加 `source_name: str = ""`；`_run_job` 支持内部 `job_type`（`create/raw_edit/refined_edit`）、`target_recipe_id`、`edit_layer`、`source_name`；统一在 job 完成/失败时保存结果或创建 review。
  2. 实现 9.2/9.3 中菜谱相关路由：`GET /api/recipes` 参数与字段扩展、`GET /api/recipes/{id}` 扩展、`POST /api/recipes` 持久化/冲突/`review_id`、`PATCH /api/recipes/{id}`、`POST /api/recipes/{id}/raw`、`POST /api/recipes/{id}/refined`、`POST /api/recipes/{id}/soft-delete`、`POST /api/recipes/{id}/restore`。
  3. pending_review 时通过 `ReviewService` 创建审核任务（T04 的 service；若 T04 未并行完成，先定义接口并按 T04 实现）；`failed` 保持原返回结构并确保不写资产。
  4. `source_name` 传到 compile `source_ref`；`.txt/.md` 支持由前端直接传入 `raw_content + input_type`，不新增服务端上传落盘；JSON 保持 `structured_json`。
  5. 落实 API 源码禁忌词约束（无 `@app.delete`/`clear`/`switch` 等）。
- **不允许破坏**：既有路由路径、方法、响应核心字段（`/api/recipes/{id}/process|execution|assets|graph`、`/api/jobs`、Agent 等）；不修改设备/图谱执行；不修改 `tests/boundary/test_no_destructive_routes.py`；不引入新 Web 框架/依赖。
- **依赖**：T01、T02；审核持久化部分依赖 T04（可并行先写路由接口再联调）。

### T04 — ReviewService 与审核 API（持久化、状态机、恢复编译、历史）

- **目标**：建立完整人工审核闭环，支持查看、修改、批准、拒绝、恢复编译、历史，并真正保存为新 revision。
- **涉及文件**：新增 `src/cooking/reviews/__init__.py`、`src/cooking/reviews/service.py`；`src/apps/api/main.py`；`src/cooking/recipes/service.py`（保存复用）。
- **修改内容**：
  1. 实现 `ReviewService`（使用同一 SQLite repository connection）：
     - `create_from_compile(result, raw_content, input_type, source_name, target_recipe_id, edit_layer)` 写 `reviews` + `review_events(created)`；
     - `list_reviews(status="pending_review", limit=100)`、`get_review(review_id)`、`get_history(review_id, include_snapshot=False)`；
     - `save_review(review_id, structured, note)`、`approve_review(...)`、`reject_review(...)`；
     - `resume_review(review_id)`：按第 11 节组装 reviewed → `resume_from_review` → `RecipeService.save_compiled_result` → 状态/事件更新；处理校验失败回 `pending_review`、异常/冲突置 `resume_failed`、`completed` 幂等；遵守 `target_recipe_id` 匹配与已删除菜谱拦截。
  2. API 新增 9.3 中 7 个 `/api/reviews` 路由与响应模型；对异常做中文 detail 映射；敏感信息脱敏。
  3. 审核保存/批准/恢复均使用参数化 SQL 与事务（`with connection:`）；review_id/recipe_id 校验路径安全，不接受文件路径。
- **不允许破坏**：不修改 `pipeline.resume_from_review` 既有语义与测试；不绕过 AssetStore 手写资产；不修改旧 revision status；不在审核流程调用 LLM/Neo4j/设备；不把 `review_id` 与 `dish_id` 混作主键。
- **依赖**：T01、T02；T03 协作导入 `ReviewService.create_from_compile`。

### T05 — 前端共享 API/任务工具 + 菜谱库与详情/编辑页面

- **目标**：恢复旧管理端菜谱库成熟交互，使用 V2 真实 API 与四层数据。
- **涉及文件**：新增 `frontend/src/api.js`、`frontend/src/recipes.jsx`；修改 `frontend/src/main.jsx`、`frontend/src/presentation.js`、`frontend/src/style.css`。
- **修改内容**：
  1. `api.js` 封装 `api/postBody/runJob`（POST `/api/jobs` + EventSource，处理 complete/failed/超时/卸载关闭；错误结构兼容字符串 detail 与对象 detail）。
  2. `recipes.jsx` 实现：
     - `RecipeLibrary`：条件筛选请求、状态/分类/标签/已删除过滤、卡片、删除确认/恢复、刷新；
     - `RecipeDetail`：四层 Tab、Raw 规范化展示、Refined 缺失说明、Canonical/Process 只读展示、版本列表、元数据编辑（分类/标签）、编辑 Raw/Refined 入口、待审核提示/跳转；
     - `RecipeEditorModal`：表单校验、Raw/文本模式、Refined 模式、异步 job 状态/结果处理；
     - 逐文件导入结果组件可复用（与 T07 协作）。
  3. `main.jsx` 接入新组件并保留其他页面；`presentation.js` 补中文标签与错误映射；`style.css` 新增样式。
- **不允许破坏**：不删除或改变现有非菜谱页面行为；不引入新前端依赖/路由框架；不读取或写入 localStorage；页面 SSR 可见文本全中文；不改后端契约。
- **依赖**：T02/T03（API 可用）。

### T06 — 前端人工审核页面

- **目标**：恢复并增强旧工作台的审核交互（列表/详情/问题/JSON 修改/批准/拒绝/恢复/历史）。
- **涉及文件**：新增 `frontend/src/reviews.jsx`；修改 `frontend/src/main.jsx`、`frontend/src/presentation.js`、`frontend/src/style.css`。
- **修改内容**：
  1. 管理端导航加入 `reviews` 页（中文标题“人工审核”）；支持从菜谱详情/导入结果带 `review_id` 跳转（通过 App 状态或 hash query 解析，保持简单）。
  2. `ReviewQueue` 实现列表筛选、详情摘要、issues 卡片、structured JSON 编辑器（本地语法校验、格式化）、保存、批准并继续（approve→resume 顺序，处理 pending_review 校验失败/冲突/系统失败/完成）、拒绝确认、resume 重试、历史时间线折叠快照、完成后跳菜谱详情。
  3. 状态按钮禁用逻辑与加载中状态，避免重复提交；错误信息中文可读。
- **不允许破坏**：不复制旧 DOM/全局变量写法；不弱化后端状态机；不直接写资产或调用内部调试接口；保持其他页面。
- **依赖**：T04、T05（`api.js` 与 App 导航）。

### T07 — 前端录入/导入增强（TXT/MD/JSON、批量、反馈、重复/失败处理）

- **目标**：在 V2 compile 页恢复旧项目 TXT/MD 上传与批量导入体验，并给出清晰逐文件结果。
- **涉及文件**：`frontend/src/main.jsx`（compile 页）、`frontend/src/recipes.jsx` 或新增导入子组件函数、`frontend/src/api.js`、`frontend/src/style.css`、`frontend/src/presentation.js`。
- **修改内容**：
  1. 保留结构化表单提交；JSON 单文件导入表单预览保留（严格校验 `{name, ingredients:[], steps:[]}`）。
  2. 新增批量导入区：接受 `.json,.txt,.md` 多选；2MB 限制；逐文件状态表；顺序调用 `runJob`；按后缀映射 input_type；传 `source_name`；结果行展示 recipe_id/review_id/duplicate_conflict/failure 原因与跳转按钮；结束后汇总并刷新列表。
  3. 处理 `POST /api/recipes` 同步重复冲突/审核返回的兼容展示（若仍使用同步提交）。
  4. 所有状态/错误/按钮中文；无新依赖。
- **不允许破坏**：不重写 V2 表单校验逻辑以外的现有 compile 功能；不把 TXT/MD 解析搬回前端；不屏蔽失败继续后续文件；不修改后端或旧项目。
- **依赖**：T03、T05。

### T08 — 定向回归、边界检查与交付自检

- **目标**：验证新功能闭环且未破坏既有架构契约，整理交付说明，不进行大规模或真实外部服务测试。
- **涉及文件**：`tests/unit/test_recipe_management.py`、`tests/unit/test_review_workflow.py`（新增）、`frontend/check-interface.mjs`（更新）、必要时只读检查现有测试配置。
- **修改内容/执行**：
  1. 新增定向单测（临时目录 SQLite + fake LLM/现有 fixtures）：CRUD/筛选/软删除不丢资产/冲突/版本追加/refined 持久化；审核 pending 落库→编辑→批准→恢复成功/校验失败回退/拒绝/系统异常重试/历史/幂等。
  2. 运行定向测试（不跑大语料/全量 replay）：新测试 + `tests/boundary/test_no_destructive_routes.py` + `tests/unit/test_asset_store.py` + `tests/compiler_legacy/test_pipeline_recovery.py` + 受影响的现有单元测试；前端 `node frontend/check-interface.mjs` 的离线 SSR 部分（若本地服务未启动按其既有逻辑跳过 HTTP 检查）。
  3. 检查 API 源码禁忌词、git diff 未触碰旧项目/配置文件/运行库，交付改动文件清单与测试结果。
- **不允许破坏**：不修改测试断言来放宽要求（尤其禁止放宽 `test_no_destructive_routes.py`）；不启动真实 LLM/Neo4j/设备；不改写运行库 `var/graph-demo` 数据（测试只用 tmp 路径）。
- **依赖**：T01–T07。

---

## 13. 每项任务验收条件

| 任务 | 验收条件 | 测试要求 |
| --- | --- | --- |
| T01 | 默认参数下既有 compile 测试行为不变；成功 `CompileResult.refined` 非空且保存到 recipe payload 的 `refined`；`compile_recipe(recipe_id=...)` 输出各层 `dish_id/abstract_id/recipe_id` 一致；Raw 文本 `source_ref` 能进入 `RecipeDraft.hint_name`；`conflict="reject"` 同名同语义走复用，同名不同语义抛 `DuplicateRecipeConflict` 且不新增 revision | 现有 `test_asset_store.py`、`test_graph.py`、`test_pipeline_recovery.py`、`test_pipeline_branches.py` 通过；新增/补充单测覆盖 `refined`、`recipe_id` 覆盖、`source_ref`、冲突拒绝/语义 HIT |
| T02 | 新表在旧库上 `CREATE IF NOT EXISTS` 成功且不改旧表；列表默认返回 265 主菜谱（不自动排除 legacy，但排除 deleted）且字段兼容；筛选 category/tag/asset_state/include_deleted 生效；PATCH 元数据只改 metadata，不新增 revision；soft-delete 后默认列表隐藏、直接详情 `deleted=true`、资产/revisions/edges/projection 数量不变；restore 恢复 | 新增 `test_recipe_management.py` 覆盖列表/筛选/metadata/软删除恢复/revision 不变/冲突保存；不得修改运行库 |
| T03 | 同步创建/异步 job 在 `ok` 时保存含 refined；`pending_review` 后数据库有 review 行且返回 `review_id`；`failed` 不写资产；Raw 编辑保留原 `recipe_id` 并追加 revision；Refined 编辑只产生结构化阶段结果并追加 revision；无 refined 返回 409 且无新 revision；TXT/MD/JSON 导入通过 job 成功；重复冲突返回 `duplicate_conflict` 且原菜谱 revision 不变；`GET /api/recipes`/详情新字段正确 | 单测或 API-level 测试（TestClient + fake compile，不启动真实服务/LLM）；`test_no_destructive_routes.py` 通过 |
| T04 | 审核状态机按第 11 节转换；`save` 只改 pending；`approve` 只到 resolved 不写资产；`reject` 不写资产；`resume` 成功生成新 recipe/process revision 并 `completed`；校验失败回到 `pending_review` 且 issues 更新、无新资产；异常/冲突 `resume_failed` 后可重试；`completed` 重试幂等不产生多余 revision；历史事件完整；`target_recipe_id` 不一致/目标已删除被拦截 | 新增 `test_review_workflow.py` 覆盖上述路径（fake LLM + tmp DB）；现有 `test_pipeline_recovery.py` 通过 |
| T05 | 菜谱页可搜索/分类/标签/状态/已删除筛选，结果与 API 一致；详情四层 tab 正确区分可用/缺失（包括 legacy null 层）；Raw 编辑、Refined 编辑仅在有层时可用；元数据编辑与删除/恢复正常；版本列表可查旧/新 revision；无 localStorage 读写；SSR 文本全中文 | `node frontend/check-interface.mjs` SSR 通过；人工代码走查/构建不报错；无需真实浏览器大测试 |
| T06 | 管理端出现“人工审核”页；列表按状态筛选；详情显示问题、structured 编辑器可保存；批准并继续能完成 approve→resume 并处理成功/校验失败/冲突/异常；拒绝需确认且成功后状态变化；历史时间线可展开快照；完成后可跳菜谱详情；编辑 JSON 非法时前端不发请求 | SSR/构建检查；接口桩手测或组件 SSR 检查；无真实 LLM 调用 |
| T07 | compile 页支持 `.json/.txt/.md` 批量导入；逐文件状态/结果/错误可见；单文件失败不阻断后续；重复冲突展示链接且不覆盖；pending_review 可跳审核；导入后刷新列表；超过 2MB 文件本地失败提示；TXT/MD 输入类型正确传给后端 | SSR/构建检查；API 契约核验；不依赖真实模型服务（可用失败/模拟结果走查） |
| T08 | 新增定向测试通过；边界测试通过；现有受影响测试通过；`git diff --name-only` 仅包含计划范围内文件（加上用户已有未提交文件不被动过）；未改动旧项目与运行数据；交付自检说明含命令与结果 | 命令：`pytest tests/boundary/test_no_destructive_routes.py tests/unit/test_asset_store.py tests/compiler_legacy/test_pipeline_recovery.py tests/unit/test_recipe_management.py tests/unit/test_review_workflow.py`（路径名以实际新增为准）；`node frontend/check-interface.mjs`（按环境跳过 HTTP） |

---

## 14. 可能影响现有数据或功能的风险

| 风险 | 触发点 | 影响 | 缓解/约束 |
| --- | --- | --- | --- |
| 静默覆盖同名菜谱 | `save_compile_result` 默认 append；导入/新建同名不同内容会新增 revision 而非新资产 | 原菜谱最新内容被替换 | API 新建/导入使用 `conflict="reject"`；只在显式编辑原 recipe_id 时 append；前端展示 `duplicate_conflict` 与已有菜谱链接 |
| 改名产生新资产 | `standardizer` 用菜名生成 `dish_id`；编辑 Raw 改名若未覆盖 recipe_id | 用户以为编辑原菜谱，实际生成新资产，旧菜谱没变 | T01 增加 `recipe_id` 覆盖并贯穿所有层；测试校验 `dish_id/abstract_id/recipe_id` 一致 |
| Refined 编辑 provenance 缺失/被伪造 | 现有 45 条 valid 无 refined；`run_from_refined` 强依赖 provenance | 编辑报错或产生虚假来源 | 无 refined 返回 409；从 refined._source_provenance 或 canonical.provenance 截取 adapt/standardize/refine；不新造 stage；测试 provenance 一致性 |
| 历史资产/legacy 丢失 | 若实现物理删除/批量迁移/重建 | 旧 219 条 legacy 或旧 revision 不可查 | 只追加表；软删除仅 metadata；不批量改 assets/revisions；不删 blobs/edges/projections；runbook 建议后备份 `var/graph-demo` |
| 旧运行库被测试污染 | 测试直接连 `var/graph-demo/registry.sqlite3` | 真实数据被改写/测试残留 | 所有新测试使用 `tmp_path` SQLite 与临时 blobs；禁止连接默认 `var/graph-demo`；T08 检查运行库文件未被修改 |
| 边界测试失败 | 新增 API 出现 `@app.delete` 或源码含 `clear`/`switch` 字样 | 现有架构守护测试失败，CI 阻断 | 使用 `POST .../soft-delete`；新增 API 代码/注释/变量避免相关子串；T08 运行边界测试 |
| 审核恢复状态不一致 | approve 与 resume 之间崩溃、重复点击、并发恢复同一 review | 重复 revision 或状态卡住 | approve 只改状态和事件；resume 校验状态并加事务/幂等；completed 重试返回已有结果；保存失败记录 `resume_failed` 可重试；建议对 resume 同一 review 做连接内状态检查（SQLite 本地单进程足够） |
| 审核目标冲突/已删除 | 审核期间同名菜谱被创建，或目标菜谱被软删除 | 批准结果写错资产/写到隐藏菜谱 | 保存时按 target 判断；新任务冲突 409 并 `resume_failed`；已删除目标返回 409 并保持可恢复状态；`row.recipe_id == target_recipe_id` 校验 |
| 审核历史过大 | 每次编辑保存完整 structured 快照 | SQLite 增长/详情接口变慢 | 列表不返回 snapshot；history 默认不返回 snapshot（仅 `include_snapshot=1`）；后续可加保留策略，本阶段记录量很小 |
| 大文件/异常编码导入 | 前端读取任意文本、上传路径、非 UTF-8 | 页面卡顿/内存占用/解析错误 | 沿用旧 2MB 前端限制；仅接受 `.json/.txt/.md`；服务端编译失败逐文件返回；不向服务端提交本地 `file_path`；不保存上传原始字节到资产库 |
| LLM 成本/超时 | 批量导入顺序触发多次 LLM；Raw/Refined 编辑触发编译 | 任务慢/费用/超时 | 复用现有并发信号量（`_job_slots`）与 `recipe_timeout_seconds`；前端顺序提交并显示进度；失败/超时不阻塞后续；不进行自动批量重编译 legacy |
| 旧项目 localStorage 数据 | 旧管理端菜谱只存在浏览器，未导出的用户数据可能仍有价值（UNKNOWN） | 换到 V2 后用户看不到旧浏览器里的草稿 | 本阶段不自动读取/迁移旧 localStorage；用户需以导入/重新录入方式迁移；如需迁移需另案（D6） |
| 旧审核文件数据 | 旧 `Auto_Recipe/data/review/*.json` 可能存在待审核任务（是否有真实用户数据 UNKNOWN） | 旧待审核内容不会出现在 V2 | 本阶段不自动导入；如 GPT 要求可后续提供一次性只读导入脚本 |
| 旧 `failed` 文件数据 | 旧 failed JSON 未纳入 V2 | 旧失败任务无法在 V2 查看 | 本阶段仅返回/展示新编译失败原因；是否持久化 failed 表列为后续可选，不增加 Phase 1 范围 |
| 旧 `standard_process` 源码缺失 | `Auto_Recipe/standard_process` 只有 pycache | 无法以旧源码验证标准工艺生成 | 以 V2 现有 `process` 模块为准；旧文件不恢复 |
| 工作区已有未提交改动被覆盖 | Codex 操作 `README.md`、config、`frontend/check-interface.mjs` 等 | 用户已有修改丢失 | 开工前保存 diff；不得回退/覆盖已有改动；`check-interface.mjs` 只做增量追加并保留原有内容 |
| 前端 SSR 文案检查失败 | 新增英文状态/错误直接可见 | `check-interface.mjs` 可见文本含英文断言失败 | 所有状态经 `presentation.js` 中文映射；新增组件用样例 props 加入 SSR 检查；避免直接输出 error.code 等英文字样 |
| 图谱/设备回归 | 误改 GraphProjector、Neo4j 删除、设备执行 | 现有 47 HIT/执行测试破坏或设备行为改变 | 本阶段零改动 `graph/*`、`devices/*`、`process/*`、`execution` 路由；不调用 `project_recipe(delete=True)`；不写 Neo4j |

---

## 15. UNKNOWN 清单

1. 旧 `Auto_Recipe/standard_process` 目录只有 `__pycache__`，旧源码是否存在、具体接口无法从当前源码确认，本方案不依赖旧实现。
2. 旧浏览器 localStorage 中是否有用户真实菜谱/工艺数据、是否需要迁移，无法从源码确认；本阶段不假设、不自动清理/导入。
3. 旧 `Auto_Recipe/data/review` 与 `failed` 目录中现存文件是否被外部脚本/用户流程引用、是否包含需保留的真实审核任务，`UNKNOWN`；本阶段只将其视为旧数据，不修改不删除。
4. 旧 `CulinaryMaster` 的菜系标签依赖图谱 mock/真实 8003 返回的具体数据，当前无法在不启动旧服务的情况下验证其完整筛选行为；本阶段按 V2 metadata/`canonical.tags` 重新定义。
5. 旧项目 `.tsx` 页面在实际浏览器中的交互细节（快捷键、滚动、弹层行为）未启动浏览器验证；本方案依据源码结构与文案，不声称逐像素复刻。
6. 运行库统计来自当前只读副本；后续若有运行时修改，数量可能变化，实现不得硬编码数量（代码中也不硬编码 265/47/219）。

---

**阶段边界**：本文件仅为 V2-11 Phase 1 技术分析与实施方案；不修改任何项目源码、配置、数据库或旧项目文件，不启动 V2-11 实际开发。等待 GPT 审查并批准后再进入 Codex 分步开发。
