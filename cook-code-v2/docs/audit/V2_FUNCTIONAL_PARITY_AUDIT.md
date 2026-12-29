# V2 新旧项目功能完整性审查报告（V2 FUNCTIONAL PARITY AUDIT）

- 审查日期：2026-12-16
- 角色：独立技术审查（只读调查，供 GPT 架构决策；未修改任何代码、配置、数据或 Git）
- 旧项目（只读基准）：`D:/work/cooking-code`
- 新项目（V2 当前代码）：`D:/work/cook-code-v2`
- 本报告所有结论均基于**源码、路由、调用链、数据表/产物、运行状态**；未以 README 宣传口径判定功能完成。无法确认的事项集中列在第 16 节，标记 `UNKNOWN`。

---

## 0. 审查结论摘要

### 0.1 总体判断

- 旧项目并非单一系统，而是三层叠加：**现行主前端 `CulinaryMaster`（React）+ 8003 工艺/图谱/Agent 服务 + 5001 菜谱精细化服务**，另有 8003 自带原生工作台（`cooking/static`）和早期三服务版本 `cooking-process`（5001/5002/5003 + 独立前端）。
- 旧项目真正落到后端/图数据库的能力集中在：**8003 的 Neo4j 图谱读写/分层 SVG/动态钻取/知识导出、六阶段 Auto_Recipe 流水线与审核队列、双设备预览（机械臂/微蒸烤）、WebSocket 图谱编辑型 Agent、5001 SSE 菜谱精细化**。大量管理端页面（菜谱/视频/工艺/设备/执行任务）实际数据保存在**浏览器 localStorage**，属“可操作原型/本地模拟”，不是服务端持久化。
- V2 并不是旧前端的移植，而是**新底座重建**：SQLite 资产库（revision/blobs/血缘/gen_key）、统一 Compiler 流水线（含旧 5001 的精细化任务）、Standard Process IR（旧系统只有未接入主链路的原型）、本地离线图谱投影、双设备适配器、真实 LLM Agent（7 工具）、异步任务 + SSE。**底座与核心链路是真实可用的，不是 MOCK。**
- 但 V2 在“**平台化业务功能**”上明显收窄：旧系统已有的**分层图谱可视化/钻取、图谱检索与编辑、知识导出、审核队列闭环、工艺文件库生命周期、执行中心任务/日志、设备库管理、菜谱 CRUD 与导入、视频库界面**等，在 V2 要么完全缺失，要么只剩底层能力未暴露。
- 当前 V2 数据基线：列表 265 条菜谱 = **47 HIT / 218 legacy**；`graph_projections` 48 条全部 `neo4j_import_status = pending`。legacy 菜谱在工艺/图谱/执行接口上不可用，用户直观感受是“功能大量点不动”。

### 0.2 功能数量与状态分类（核心口径）

按“旧项目现行主链路（CulinaryMaster + 5001 + 8003）中真实存在/有入口的业务功能”统计，共 **32 项**（逐项见第 4 节）：

| 状态 | 定义 | 数量 | 占比 |
| --- | --- | ---: | ---: |
| **A 完整继承** | 旧项目主要能力与用户操作在 V2 均可完成 | 1 | 3.1% |
| **B 部分继承** | V2 有对应功能，但缺操作/逻辑/数据能力 | 10 | 31.3% |
| **C 只有底层实现** | 后端模块存在，但接口/UI 未接通，用户不可用 | 2 | 6.3% |
| **D 未继承** | 旧有实际功能，V2 无对应实现 | 12 | 37.5% |
| **E 新架构替代** | 旧功能已被 V2 新架构重新实现，业务目标仍可达（实现方式不同） | 7 | 21.9% |
| **合计** | | **32** | **100%** |

> 说明：D 类中 1 项为旧项目自身也未实现的占位入口（视频解析转菜谱），不构成真实能力损失；有效 D 类差距为 11 项。
> 另发现旧仓库内**历史三服务子系统 3 项**（5002 DAG、5003 指令 DSL、独立早期前端），当前主链路无引用，建议淘汰，未计入上表，见 2.5 / 14 节。

### 0.3 最重要的十项功能差距

1. **菜谱库管理闭环缺失**：旧管理端有列表/分类/菜系筛选/新增/编辑/删除/详情/跳转流程；V2 只有列表+详情+录入页，无编辑、删除、筛选、分页、标签管理。
2. **审核队列断头**：旧 8003 有审核文件持久化 + GET/save/approve/resume-review 四接口，原生工作台已接入编辑/批准/续跑；V2 `pending_review` 结果不落库、无接口、无页面，换客户端即丢。
3. **分层图谱可视化与交互缺失**：旧有 L0-L4 分层 SVG、滚轮缩放/拖拽/放大浮层/下载、节点逐层展开；V2 流程查询只展示前 40 个节点的表格。
4. **图谱检索与知识查询能力退化**：旧有 `/api/dishes`、`/chain`、`/search`、`/similar`、`/trace`、`/compare`、`/api/query`（Cypher）、`/api/stats`；V2 仅 `/api/graph/find`（label+name，且前端无入口）。
5. **图谱编辑型 Agent 能力缺失**：旧 Agent 有 20+ 工具，可按 L0-L4 读写标签/阶段/抽象步骤/步骤、增删菜品、切换 Neo4j；V2 Agent 只有 7 个资产只读/生成工具，无任何图谱写能力。
6. **Neo4j 同步未真正接线**：旧 `import-graph` 真实写入 Neo4j 并渲染 SVG/生成工艺 md；V2 有 `Neo4jGraphStore` 与 `sink` 参数，但 API 路由从不传入，48 条投影全部 pending，健康检查却显示 `neo4j: REAL / sync configured`。
7. **工艺文件库生命周期缺失**：旧工艺文件库支持列表/搜索/机械臂与微蒸烤双视图/下载/删除/`generated→published→archived` 状态流/进入执行中心；V2 仅按菜谱看标准工艺树 + 版本记录 + 下载，无设备工艺文件库、无发布归档删除。
8. **执行中心只剩“生成/展示”**：旧有本地执行任务全流程（准备→加载工艺→警告确认门禁→创建任务→开始→自动推进→取消→步骤表→日志→历史快照）；V2 仅生成/复用执行资产并展示步骤，无任务、无日志、无确认门禁。
9. **菜谱处理输入与结果对比能力收窄**：旧支持表单、JSON/TXT/MD 单文件与批量导入、精细化前后对比、精细化结果独立保存；V2 前端仅表单 + 严格结构 JSON 单文件，无 TXT/MD/批量，无对比视图。
10. **知识库导出整体缺失**：旧可按单菜/全部生成 HTML 知识导出并在线打开；V2 完全没有对应接口与页面。
11. **管理端其他资源库能力缺失**：旧有视频库（预览/关联/模拟分析）与设备库（增删改查/在线登记/能力校验/模拟运行状态）；V2 设备页仅为 2 个内置适配器的只读展示，视频库完全不存在。

### 0.4 最值得优先恢复的五项功能

1. **菜谱库治理与菜谱管理 CRUD**（legacy 隔离/HIT 默认展示 + 编辑生成新版本 + 软删除 + 分类/标签/状态筛选 + TXT/MD/批量导入）。
2. **审核队列闭环**（pending_review 落库 + 列表/详情/修改/批准/续跑；这是“AI 整理不可用”的安全阀，旧系统做得完整，V2 完全缺失）。
3. **图谱分层可视化 + 本地图谱查询页面**（阶段→抽象步骤→步骤→动作/时间/依赖的分层展示、缩放、节点钻取；同时把 `/api/graph/find` 前端化）。
4. **工艺文件库 + 执行中心本地任务闭环**（执行资产发布/归档；任务创建、人工确认、本地模拟执行、日志与历史快照）。
5. **图谱数据与 Agent 能力补齐**（Neo4j 同步真实状态化或明确降级；按需恢复图谱检索/对比/知识导出；Agent 扩展到资产编辑与审核衔接，而不是直接写 Neo4j）。

### 0.5 不需要重新开发的 V2 模块

`src/cooking/compiler/*`（含 `refine/*` 四个精细化任务与 stages）、`src/cooking/cdm/*`、`src/cooking/process/*`、`src/cooking/infra/asset_store.py`、`src/cooking/infra/registry/sqlite.py`、`src/cooking/llm/*`、`src/cooking/devices/btbu.py`、`midea.py`、`src/cooking/graph/projector.py`、`src/cooking/graph/service.py`、`src/apps/api/main.py` 既有路由、`src/cooking/agent/service.py` 基础循环、前端 10 页框架与组件。这些是 V2 已建成的真实底座，后续只需扩展/接线，不应推倒重来。

---

## 1. 审查范围和方法

### 1.1 范围

- 旧项目：`D:/work/cooking-code` 下 `CulinaryMaster/`、`20260707-cooking-v3/`（`cooking/`、`Auto_Recipe/`、`function/`）、`cooking-process/`、`data/`、`菜谱执行函数整理/`、根目录 `API说明.md`、`系统功能文档.md`、README。
- 新项目：`D:/work/cook-code-v2` 下 `src/`、`frontend/src/`、`config/`、`scripts/`、`docs/audit/V2-10_*`、`var/graph-demo/registry.sqlite3`（只读 SQLite 查询）、`frontend/dist`。

### 1.2 方法

1. 读取前端入口/区域组件/页面/服务层/Store，追踪“页面 → service → HTTP → 后端路由 → 业务函数 → 存储”全链路。
2. 用 `grep` 提取路由装饰器、注册工具、存储写入点、调用引用，区分“代码存在”与“被真实调用”。
3. 只读扫描 SQLite 注册表统计资产/状态/血缘/投影数量；只读检查 `frontend/dist` 与 `secrets.toml` 同目录配置语法（未打印密钥）。
4. 对照旧文档（`系统功能文档.md`、`API说明.md`、V2-10 迁移/审查报告）与代码事实，文档与代码冲突时以代码为准。
5. 未安装依赖、未修改环境、未启动/停止服务、未发起 LLM/Neo4j/设备调用、未做大规模测试；仅追加本报告文件。

### 1.3 路径与状态约定

- 证据中“旧：”路径相对 `D:/work/cooking-code/`，“V2：”路径相对 `D:/work/cook-code-v2/`。
- 状态严格使用 A/B/C/D/E 五类；`C` 只用于“确有底层代码但 HTTP/前端均未接线”；`UNKNOWN` 表示无法从当前环境确认。

### 1.4 审查限制

- 未在真实浏览器中逐页点击；前端行为由源码与 SSR/contract 脚本（`frontend/check-interface.mjs`）判定。标记为 `UNKNOWN` 的交互细节见第 16 节。
- 旧系统依赖的浏览器 localStorage 历史数据、旧 Neo4j 数据库实例当前不可见/未启动，无法核验其中是否有用户数据。

---

## 2. 旧项目完整业务功能地图

### 2.1 系统组成（代码事实）

| 子系统 | 入口 | 技术栈/端口 | 实际角色 |
| --- | --- | --- | --- |
| `CulinaryMaster` | `CulinaryMaster/src/main.tsx` → `App.tsx` | React+TS+Vite（5173）；Vite 插件 `vite-local-services.cjs` 可一键启动 5001/8003/Neo4j | **现行主前端**：首页 + 用户端 5 页 + 管理端 4 库 |
| 菜谱精细化服务 | `cooking-process/backend/services/recipe/app.py` | FastAPI :5001（Vite 代理 `/api/r2c` → `/api`） | `GET /api/health`、`POST /api/process`（SSE）真实 LLM 精细化 |
| 工艺/图谱服务 | `20260707-cooking-v3/cooking/server.py` | FastAPI :8003（含 WebSocket `/ws`） | Auto_Recipe 流水线、审核队列、双设备预览、Neo4j 图谱 API、知识导出、Agent |
| 8003 原生工作台 | `cooking/static/index.html` + `app.js`（约 1,886 行） | 由 8003 `GET /` 提供 | 4 个 tab：智能体对话 / 启动流水线（含人工审核、机械臂函数构建展示）/ 图谱 / 分层图谱 + 工作面板 |
| Auto_Recipe 流水线 | `20260707-cooking-v3/Auto_Recipe/` | 库函数 + 8003 调度 | adapt→standardize→refine→structure→validate→assemble 六阶段（文档口径） |
| 设备函数与映射 | `20260707-cooking-v3/function/`、`Auto_Recipe/storage/{robot_function_mapper,midea_function_mapper,graph_importer}.py` | Python；被 mapper 导入 `btbu_robot_device` | 机械臂 `device.*()` 序列（含投料提前量折算 15s/3s）、美的微蒸烤 workflow、Neo4j 导入 |
| 早期三服务子系统 | `cooking-process/backend/services/{recipe,dag,instruct}` + `cooking-process/frontend/` | Flask :5001/:5002/:5003 + React（3000） | 早期“菜谱细化→DAG→DSL 指令”流水线；**当前 CulinaryMaster/8003 不引用 dag/instruct**，属历史版本 |
| 数据/产物 | `data/`、`Auto_Recipe/data/`、`菜谱执行函数整理/`、`cooking/workspace/` | 文件系统 | 210 份 cooking JSON、64 个产物、审核/标准工艺/设备样例、1.8G 原始语料 |

### 2.2 CulinaryMaster 页面与交互地图

**入口结构**：`App.tsx` 只挂载 `MainLayout + Home`、`UserArea`、`AdminArea`；`areas/UserArea.tsx` 切换 5 页，`areas/AdminArea.tsx` 切换 4 库；`navigation/contract.ts` 限制跨端跳转（`guardNavigation`）。导航键见 `src/types/routing.ts`。

| 页面/区域 | 用户能做什么 | 数据/后端真实调用 | 是否真实业务 |
| --- | --- | --- | --- |
| 首页 `pages/Home/index.tsx` + `useHomeData.ts` + `components/Home/*` | 查看 4 个资源统计卡、服务状态、任务/最近动态、双区入口（用户功能/管理功能），一键启动/停止本地服务 | 统计/任务/设备在线数来自 localStorage stores；服务状态来自 Vite 插件 `/__local-services/*` 与 8003 `/api/health/dependencies` | 混合：启动器真实；统计/动态基于本地数据/模拟事件 |
| 首页→一键启动 | 启动/停止 5001、8003、Neo4j（服务 or `neo4j.bat console`） | `vite-local-services.cjs`：spawn uvicorn `app:app`/`server:app`、健康轮询、Neo4j 服务/本地路径回退 | 真实（开发环境专用） |
| 用户端 · 视频转菜谱 `pages/User/VideoToRecipe/index.tsx` → `Replication`（`pages/PagesPipeline.tsx`） | 选择参考视频/样本、播放视频、查看简单菜谱、发起菜谱精细化、SSE 进度、原/精细化结果对比、保存精细化结果、进入流程图 | 视频来自 `videoStore`（localStorage）；精细化调 `recipeRefinementService.refineRecipe` → `/api/r2c/process`（5001 SSE）；保存 `recipeStore.saveRefinedRecipe`（localStorage） | 精细化真实；视频/保存本地 |
| 用户端 · 菜谱转流程图 `pages/User/RecipeToGraph/index.tsx` | 选菜谱/新建或批量导入、提交工艺流水线、查看结构化结果/进度、导入 Neo4j、读取分层 SVG、放大浮层缩放平移下载、下一步 | `cookingProcessApi` → 8003 `/api/auto-recipe/run`、`/api/auto-recipe/import-graph`、`/api/graph/layered/{dish_id}`、`/api/auto-recipe/outputs/{file}`；菜谱存 localStorage | 真实（依赖 8003 + Neo4j 做导入/SVG） |
| 用户端 · 菜谱转工艺 `pages/User/RecipeToProcess/index.tsx` + `services/processPipelineService.ts` | 选菜谱和设备（机械臂/微蒸烤分流）、生成工艺文件、查看候选动作/工作流/警告、保存工艺文件（localStorage）、下载、进入执行中心 | `runAutoRecipe` → 8003 `/api/auto-recipe/run`；`getDevicePreview` → `/api/auto-recipe/device-preview`；`importAutoRecipeGraph` → `/api/auto-recipe/import-graph`；保存 `processStore` | 真实生成；工艺文件库本地保存 |
| 用户端 · 智能问答 `pages/CookingQA.tsx` | 基于预置 4 个案例（宫保鸡丁/西红柿炒鸡蛋/酸辣土豆肉丝/青椒炒肉丝）的快捷问题与关键词规则回答、展示依据 | 仅读 `src/mock/pipeline.ts` 内 mock 数据；`answerQuestion` 关键词匹配 | **演示/规则**，不调 Agent/LLM |
| 用户端 · 执行中心 `pages/ProcessExecutionV2.tsx` + `services/executionTaskStore.ts` | 准备菜谱/设备/工艺、加载已有工艺、无匹配时本地生成工艺（四阶段模拟）、警告勾选确认、创建任务、开始/自动推进/取消、步骤表、文件视图、任务详情、日志、历史任务重开 | 全部基于 localStorage（recipes/devices/processes/tasks）+ `simulation/*` 事件与 `nextStepAt` 定时器；**无后端调用**；界面固定标注“本地任务·无真实设备通信” | 本地模拟任务 |
| 管理端 · 菜谱库 `pages/Admin/RecipeLibrary/index.tsx` | 列表、按名称/分类/图谱菜系标签搜索、新增、编辑、删除、JSON/TXT 导入、查看详情、查看流程图谱（调 8003 SVG）、跳用户端 | CRUD/导入/搜索基于 `recipeStore` localStorage（`recipeGraphResolver` 合并图谱标签）；SVG 调 8003 `getLayeredGraphSvg` | CRUD 原型（本地）；图谱真实 |
| 管理端 · 视频库 `pages/Admin/VideoLibrary/index.tsx` | 列表/搜索、上传本地视频并预览、关联菜谱、删除、刷新后重新上传恢复预览、动作分析进度/置信度展示 | 全部 `videoStore` localStorage + `simulation/videoSimulation`；无后端解析接口 | 本地原型/模拟，**无真实视频算法** |
| 管理端 · 工艺文件库 `pages/Admin/ProcessLibrary/index.tsx` | 列表/搜索、状态展示与迁移（已生成→已发布→已归档）、详情（步骤/候选动作）、机械臂视图、微蒸烤视图、动态图谱展开（L0-L4 点击展开/收起）、下载、删除、进入执行中心、待审核/失败信息展示 | 工艺文件来自 `processStore` localStorage（预置+外部流水线生成）；动态图谱调 8003 `/api/graph/dishes`、`/api/graph/expand/{node_id}`（Neo4j）；下载为文本 Blob | 管理原型本地；动态图谱真实；**在线审核接口未接入** |
| 管理端 · 设备库 `pages/Admin/DeviceLibrary/index.tsx` | 列表/搜索/新增/编辑/删除、状态登记（在线/离线/忙碌/维护）、类型与能力字段、运行状态/温度模拟 | `deviceStore` localStorage + `simulation/deviceTelemetry`；设备能力常量 `BtbuCookingDeviceAPI` / `MideaSteamRoastAPI` | 本地原型+模拟遥测 |
| 配置/依赖探测 | 首页状态条调用 8003 `/api/health/dependencies` 探测 5001/Neo4j；8003 有 `/api/config`、`/api/neo4j/status\|check\|switch`（无设置页，原生工作台/面板使用） | server.py | 真实 |

**旧项目存在但当前前端未接线/未实现的部分（代码事实）**：

- `pages/Pages.tsx`、`pages/PagesReal.tsx`、`pages/IntelligentProcessing.tsx` 未被 `App.tsx`/`UserArea`/`AdminArea` 引用（仅 `PagesPipeline.tsx` 被 `VideoToRecipe` 与 `ProcessLibrary` 引用），属历史页面。
- `CulinaryMaster` 没有接入 8003 的 `/ws` Agent、审核四接口；`CookingQA` 仍是规则问答（见 `系统功能文档.md` 14.1 自述）。
- `services/cookingProcessApi.ts` 的 `parseVideoToRecipe` 固定抛错“视频解析接口尚未由后端实现”；旧项目无 `/api/video/parse` 实现。
- 真实设备下发/遥测/急停：旧文档与执行中心均标注“未实现/本地任务”；`function/` 是函数模型/离线设备脚本，不是真实设备通信服务。

### 2.3 8003 后端 API 地图（`20260707-cooking-v3/cooking/server.py`，约 40 个入口）

| 组 | 路由 | 业务实现 | 调用方 |
| --- | --- | --- | --- |
| Agent | `WS /ws` | `agent_core.AgentLoop` + `ToolRegistry`（20+ 工具）+ `prompt_engine`；会话 `_sessions` 内存字典；支持交互式表单、工具卡、Neo4j 切换 | 8003 原生工作台 chat tab |
| 图谱只读 | `GET /api/stats`、`GET /api/dishes`、`GET /api/dishes/{id}`、`/chain`、`GET /api/search`、`/similar`、`/trace`、`POST /api/compare`、`POST /api/query` | `graph_engine.Neo4jStore`（Cypher 查询/统计/对比/溯源） | 8003 原生工作台 graph tab、旧 API 文档对接 |
| 图谱分层与钻取 | `GET /api/graph/layered`、`/api/graph/layered/{dish_id}`、`GET /api/graph/dishes`、`GET /api/graph/expand/{node_id}` | Neo4j 读取 + `_render_layered_graph_svg` 生成 L0-L4 SVG；节点标签判断下一层展开 | CulinaryMaster RecipeToGraph/RecipeLibrary/ProcessLibrary；原生 layered tab |
| 流水线 | `POST /api/auto-recipe/run`、`GET /api/auto-recipe/overview`、`GET /api/auto-recipe/outputs/{filename}`、`GET /api/auto-recipe/artifacts/{filename}` | `auto_recipe_service` 调度 `Auto_Recipe/pipeline/runner`；输入 source=content/file/refined；输出 `data/output/*.json|.svg|.md`、failed/review 队列文件 | CulinaryMaster RecipeToGraph/Process；原生 automation tab |
| 审核队列 | `GET /api/auto-recipe/reviews/{dish_id}`、`POST .../save`、`POST .../approve`、`POST /api/auto-recipe/resume-review` | `auto_recipe_service.get_review_detail/update_review/approve_review/resume_review`，读写 `data/review/{dish_id}_review.json`，续跑 `runner.resume_from_review` | **原生工作台 automation tab 已接入**（编辑 structured / 保存 / 审核通过并继续）；CulinaryMaster 未接入 |
| 设备预览 | `POST /api/auto-recipe/robot-preview`、`POST /api/auto-recipe/device-preview`（`robot`/`steam_roast`） | `robot_function_mapper`（`device.*()` 序列 + 提前量折算）、`midea_function_mapper`（workflow JSON+文本）；只生成候选，不下发 | CulinaryMaster RecipeToProcess；原生 automation tab（机械臂函数构建/展示） |
| 图谱导入 | `POST /api/auto-recipe/import-graph` | `storage/graph_importer.import_final_json_file` 写 Neo4j + 生成 SVG/process.md 产物；Neo4j 不可用返回 500 | CulinaryMaster RecipeToGraph/RecipeToProcess；原生 automation tab |
| 菜谱上传/工作区 | `POST /api/recipes/upload`（multipart）、`GET /api/recipes`、`GET /api/recipes/{filename}` | 上传 `.txt/.md/.json` 到 `cooking/workspace/recipes/` 并立即调 `runner.prepare_refined_recipe` 产出 refined；列/读工作区 | 原生 graph tab/接口 |
| 知识库 | `GET /api/knowledge/exports`、`GET /api/knowledge/dishes`、`POST /api/knowledge/export`、`GET /knowledge/exports/{filename}` | 从 Neo4j 收集菜品导出独立 HTML；单菜/全部 | 原生 graph tab |
| 配置与运维 | `GET /api/config`、`GET /api/neo4j/status`、`POST /api/neo4j/check`、`POST /api/neo4j/switch`、`GET /api/health`、`/api/health/live`、`GET /api/health/dependencies` | 配置脱敏返回、连接测试/切换并写回本机密钥；依赖探测 5001/Neo4j | 原生工作台面板、CulinaryMaster 首页状态 |

**真实业务产物（旧仓库磁盘）**：`Auto_Recipe/data/output` 64 个文件；`input` 5；`standard_process` 3；`review` 4；`data/cooking_data` 210 份 cooking JSON；`cooking/workspace/recipes` 15 份；`菜谱执行函数整理` 13 个文件（30 道机械臂/17 道美的函数执行产物与脚本）；`cooking-process/data/raw/recipe_corpus_finetune.json` 约 1.8 GB 无 Recipe ID 语料。

### 2.4 `cooking-process` 早期三服务子系统（历史）

- 后端：`services/recipe/app.py`（5001 现役）、`services/dag/app.py`（5002：`/api/parse-recipe`、`/api/classify-recipe`、`/api/analyze-nutrition`、`/api/stats`、`/api/dag-image/<filename>`、`/api/health`）、`services/instruct`（5003：指令 DSL 生成/调度）。
- 前端：`cooking-process/frontend/src/App.tsx` 路由 9 页（AuthPage、Dashboard、Workbench、DagBuilder、Lab、PipelineMonitor、Logs、Settings、Help），`services/api.ts` 通过 `/api/r2c`、`/api/c2d`、`/api/d2i` 调 5001/5002/5003。
- 现状：当前 `CulinaryMaster` 和 8003 主链路均未调用 5002/5003 或该前端；已被 8003 Auto_Recipe + V2 ProcessIR 路线覆盖。建议保留参考，不恢复运行。

### 2.5 旧项目功能项清单（主链路 32 项口径）

见第 4 节逐项表（F01–F32），旧实现列即完整功能清单；另列历史子系统 H01–H03。

---

## 3. V2 当前实际业务功能地图

### 3.1 后端 API（`src/apps/api/main.py`，21 个 API 路由 + 首页 + `/assets` 静态）

| 路由 | 真实实现/调用链 | 实际可用性 |
| --- | --- | --- |
| `GET /api/health`、`/api/config/status`、`/api/agent/health`、`/api/agent/tools`、`/api/devices` | 读 `load_all()` + `AgentService.health()`（依赖 secrets）+ 内置两设备常量 | 可用；修复 secrets 后实测 200、`llm: REAL`、`mode: llm` |
| `GET /api/recipes` | `AssetStore.list_recipes()`：查 assets 表 + 实时 `check()`；跳过 `source_variant` | 返回 265 条（47 HIT / 218 legacy），无分页/筛选 |
| `GET /api/recipes/{id}` | `_refs()` + `store.get_layers()` + `check()` | HIT 返回 raw/refined/canonical/process 四层；legacy 无 canonical/process |
| `POST /api/recipes` | 同步 `compile_recipe()`，`ok` 才 `save_compile_result()`（生成 recipe asset + process asset + 边） | 可用；`pending_review` 只返回不落库 |
| `POST /api/jobs`、`GET /api/jobs/{id}`、`GET /api/jobs/{id}/events` | 线程执行编译 + 内存任务表 + SSE 事件流；信号量限制并发 | 可用；任务仅存内存，重启清空 |
| `GET/POST /api/recipes/{id}/process` | GET 读标准工艺；POST `ensure_process()`（STALE 自动重建，legacy 不重建） | 仅 HIT 可用 |
| `GET /api/recipes/{id}/assets` | `asset_versions()`：recipe/process/artifact 按 natural key 查版本 | 可用，返回含历史版本下载 URL |
| `POST /api/recipes/{id}/execution` | `devices.service.build_execution()` → btbu/midea adapter 生成 artifact 资产 + `process_to_artifact` 边；同 gen_key 复用 HIT | 仅 HIT 且 canonical profile 支持时可用；`dispatched:false` |
| `GET /api/recipes/{id}/graph`、`POST .../graph/project` | `query_recipe()` 或 `project_recipe()` 生成/读取本地投影；**未传 sink** | HIT 可用；legacy 返回空 `status: legacy` |
| `GET /api/graph/find` | `find_recipes(label,name)`，label ∈ Ingredient/Action/Tool/StandardFunction，遍历投影匹配 | 后端可用，前端无入口 |
| `GET /api/assets/{kind}/{id}` | 读 recipe/process/artifact 任意 revision 的 envelope payload | 可用于下载当前/历史资产；legacy 归档未在 UI 暴露 |
| `POST /api/agent/chat`、`POST /api/agent/jobs` + SSE | `AgentService.chat()`：llm 模式进 `_conversation()`（LLM 工具循环，最多 10 次）；无模型时规则 `_intent()`；异步 job 复用 SSE | 修复密钥后可用；无会话历史持久化 |
| 其他 | `src/apps/ops/main.py` CLI：`process build/validate/inspect`、`graph project/query/find/delete --sync`（支持 `Neo4jGraphStore` sink，但仅 CLI，非 Web/API） | 运维命令行可用（需正确参数） |

### 3.2 前端 10 页（`frontend/src/main.jsx`、`components.jsx`、`presentation.js`）

| 页面 | 实际功能 | 调用的真实接口 | 缺口/边界 |
| --- | --- | --- | --- |
| 首页 `home` | 双入口卡片（用户/管理）、4 统计卡、服务状态（本地服务/问答模式/图谱配置/真实设备未连接）、工作流程介绍 | `/api/health`、`/api/config/status`、`/api/devices`、`/api/recipes` | 无启动器、无最近任务/动态、任务计数仅本次会话内存 |
| 菜谱录入 `compile` | 菜名/食材/步骤表单 + 单 JSON 导入 → `POST /api/jobs` → SSE 进度 → 成功跳到菜谱 | `/api/jobs`、SSE、`GET /api/recipes/{id}` | 无 TXT/MD/批量；导入要求 `{name, ingredients:[str], steps:[str]}`；`pending_review` 只提示，无后续处理 |
| 流程查询 `graph` | 选择当前菜谱后展示本地投影节点/关系计数 + 前 40 个节点表格 | `GET /api/recipes/{id}/graph`（选中菜谱时自动拉取） | 无分层 SVG、无缩放、无节点展开/点击、无按食材/动作搜索页 |
| 工艺查询 `process` | 树形展示标准工艺 `root_function`；查询/更新工艺；下载标准工艺 JSON | `GET /api/recipes/{id}`、`POST .../process`、`GET .../process` | 无“查询或更新”之外的版本/发布/归档；legacy 只显示提示 |
| 智能问答 `agent` | 对话、选中菜谱附加上下文（拼入 `当前菜谱：dish_...`）、工具进度折叠、结果卡片（菜谱列表/工艺树/设备/执行/资产） | `/api/agent/jobs` + SSE、`/api/agent/health` | 无会话记忆、无图谱编辑/Neo4j/审核；上下文只靠正则 `dish_*` |
| 执行中心 `execution` | 选菜谱+设备 → 生成/复用执行资产 → 展示人工确认提示、警告、调用步骤或 work flow、下载结果 | `POST /api/recipes/{id}/execution`、`GET .../assets` 等 | 无任务创建/开始/取消/日志/历史；无警告勾选门禁；不是“执行中心”全貌 |
| 菜谱库 `recipes` | 搜索（按名称/ID 包含）+ 卡片列表 + 详情（食材表/步骤，基于 canonical；缺失时 raw 回退） | `GET /api/recipes`、`GET /api/recipes/{id}` | 无编辑/删除/新增入口（新增在录入页）、无分类/状态筛选、无分页、无 raw/refined/process 分层切换 |
| 工艺文件库 `files` | 选菜谱显示标准工艺树、下载工艺文件；查询并下载资产版本 | `GET /api/recipes/{id}/process`、`GET .../assets`、`GET /api/assets/...` | 只有标准工艺，不是设备工艺文件库；无发布/归档/删除/搜索 |
| 设备库 `devices` | 2 个内置设备卡片（BTBU/美的）+ 适配能力文案 + 跳转执行中心 | `GET /api/devices` | 无增删改查/状态登记/在线状态/遥测 |
| 系统配置 `settings` | 只读状态：模型模式、Neo4j 配置、本地存储说明、依赖提示 | `/api/config/status` | 只读；无 Neo4j 连接测试/切换；无保存配置能力 |

### 3.3 V2 已有但用户不可直接使用的底层能力（“完成但未暴露”）

| 底层能力 | 代码位置 | 未暴露原因 |
| --- | --- | --- |
| Raw/Refined/Canonical/Process 四层结构 | `AssetStore.get_layers()`、`GET /api/recipes/{id}` 返回 `layers` | 前端只展示 canonical + process；raw 仅作 canonical 缺失兜底，refined 未展示/无对比 |
| TXT/Markdown 输入适配与 `file_path` | `compiler/adapters/text_adapter.py`、`dispatcher.py`、`RecipeInput.file_path` | 前端只做 JSON 解析后按 `structured_json` 提交；无 multipart 上传接口 |
| 同步编译 `POST /api/recipes` | `main.py:158` | 前端只走 `/api/jobs`；同步接口对长任务易超时，不建议主用 |
| 审核续跑 `resume_from_review` | `compiler/pipeline.py`、`review/queue.py`、`review/failed_queue.py` | 无审核表、无 API、无 UI；`pending_review` 直接丢在响应中 |
| 本地图谱投影 + `query_graph`/`get_assets` 工具 | `graph/service.py`、`agent/service.py` 工具 | `/api/graph/find` 无前端；投影细节在 UI 只显示前 40 节点 |
| Neo4j sink | `graph/service.py::project_recipe(sink=...)`、`graph/neo4j.py::Neo4jGraphStore.from_config()`、`apps/ops/main.py graph --sync` | API 路由 `graph()`/`graph_project()` 从不传 sink；仅运维 CLI 可调，48 条投影均 pending |
| 标准工艺预览文本 | `process/preview.py::render_preview()`、`apps/ops/main.py inspect` | 仅 CLI 输出，前端用树形组件替代 |
| 资产历史版本下载 | `GET /api/assets/{kind}/{id}?revision=`、`asset_versions()` | 前端仅“按当前菜谱查版本”；legacy 归档资产大多无自然入口 |
| 设备适配器（含 BTBU 提前量折算） | `devices/btbu.py`（15s/3s 折算）、`devices/midea.py`、`devices/service.py` | 已有 API，但无独立预览/工艺文件库/任务流；只有执行中心直接生成 |
| Ops CLI | `python -m apps.ops.main` | 命令行，不在 Web 暴露 |

### 3.4 V2 当前运行数据快照（只读扫描 2026-12-16）

| 项 | 数值 |
| --- | ---: |
| assets / revisions | 1618 / 1618 |
| recipe 资产 | 266（列表可见 265：47 HIT + 218 legacy；另 1 个冲突副本） |
| process 资产 | 47（均有效） |
| artifact 资产 | 1305（含迁移归档 1257 个 legacy，`hit_eligible=0`；当前有效执行资产约 47 个） |
| edges | 95（`recipe_to_process` 47 + `process_to_artifact` 48） |
| generations | 1364（254 个 legacy 归档无 generation 行） |
| graph_projections | 48（全部 `pending`） |
| video_recipe_link | 0 行（表存在未使用） |
| 有效设备执行资产 | 约 47 个（BTBU/美的分布，含历史 1 个/设备；详见 V2-10 迁移报告） |

> 已知数据血缘隐患（V2-10 独立审查已列出，本报告不重复展开）：冬笋冲突副本隔离、执行资产边来源、legacy generation 缺失等；本次只读扫描看到当前边已降为 95 条，但 `generations` 仍少于 revisions。

---

## 4. 新旧项目逐项功能对照表（核心 32 项）

> 状态：A 完整继承 / B 部分继承 / C 只有底层实现 / D 未继承 / E 新架构替代。证据中的“旧/V2”路径分别相对各自仓库根。

| # | 业务功能 | 旧项目实现（入口/调用/存储） | V2 实现（入口/调用/存储） | 状态 | 证据与差距说明 |
| --- | --- | --- | --- | --- | --- |
| F01 | 首页双区入口与工作台框架 | `CulinaryMaster/src/App.tsx` + `areas/{User,Admin}Area.tsx` + `pages/Home/index.tsx`：首页/用户5页/管理4库；`navigation/contract.ts` | `frontend/src/main.jsx`：`pages` 10 页、`userPages`/`adminPages` 分区、首页双入口 | **A** | 两端主导航和分区入口在 V2 均可完成；V2 用 hash 路由+同一侧栏取代旧三区组件树，业务上不等同权限隔离（旧也自述“界面分区不是权限分区”） |
| F02 | 本地服务一键启动/停止（5001、8003、Neo4j） | `CulinaryMaster/vite-local-services.cjs`：spawn `app:app`/`server:app`、`/__local-services/start\|stop\|status`、Neo4j 服务/`neo4j.bat` | 无；V2 需手动 `python -m apps.api.main`，无 5001/8003 双服务 | **D** | V2 为单后端架构，不需要双服务启动；但“服务状态/依赖探测”能力仍缺（见 F03）。旧启动器仅开发环境 |
| F03 | 健康检查与依赖探测 | 8003 `GET /api/health`、`/api/health/live`、`/api/health/dependencies`；`server.py` 中探测 5001/Neo4j | `GET /api/health`、`/api/config/status`、`/api/agent/health`、`/api/devices` | **B** | V2 无依赖探测（Neo4j 是否可连、LLM 真实连通），图谱状态仅按配置 URI 显示 `REAL/configured`（且实际 48 条 pending、7687 未监听） |
| F04 | 资源统计与工作台概览 | `pages/Home/useHomeData.ts`：菜谱/视频/工艺文件/设备/任务统计、设备在线数、运行中任务数（localStorage/模拟事件） | `main.jsx` 首页 4 卡：已保存菜谱、有效资产、设备适配数、本次已结束任务 | **B** | V2 统计更真实（资产数来自 API），但缺任务/设备在线/历史累计概览 |
| F05 | 最近动态与最近任务日志 | `components/Home/TaskLogCard.tsx`、`useHomeData.ts` `recentTasks`、`services/simulation/*` 事件总线 | 无 | **D** | V2 任务仅在内存 `_jobs`，无动态/历史任务展示 |
| F06 | 菜谱表单录入 | `RecipeEntryPanel.tsx` + `recipeStore.ts`（保存 localStorage，供后续流程使用） | `main.jsx#compile()`：表单 → `POST /api/jobs` → `compile_recipe` → `save_compile_result`（SQLite 资产） | **E** | 旧为本地保存，V2 新架构真实编译+持久化；V2 还带进度/结果状态 |
| F07 | 菜谱文件导入（JSON/TXT/MD，单/批量） | `RecipeEntryPanel.tsx`：批量多选 `.json,.txt`、`services/recipeFileImport.ts`、`recipeStore` 解析分段；8003 `POST /api/recipes/upload` multipart 立即 refined | `main.jsx#importRecipe()`：仅单 `.json`，要求 `name:string, ingredients:string[], steps:string[]`；无 TXT/MD、无批量、无 multipart 上传接口（API `RecipeInput.file_path` 仅服务端路径） | **B** | V2 编译器具备 `text_adapter`/`structured_json_adapter` 与 jobs，但前端未开放 TXT/MD/批量导入 |
| F08 | 菜谱精细化（形状/温度/时间/用量补全、SSE、对比保存） | 5001 `cooking-process/backend/services/recipe/app.py` `POST /api/process`（SSE start/progress/complete/error），前端 `PagesPipeline.tsx` + `recipeRefinementService.ts` + `ResultComparison.tsx`，保存 `recipeStore.saveRefinedRecipe` | `src/cooking/compiler/pipeline.py`（adapt→standardize→refine→structure→validate）；`compiler/refine/{classifier,shape_task,temperature_task,time_task,ingredient_task}.py`；`POST /api/jobs` SSE + 落库 | **E** | 旧 5001 独立服务被 V2 Compiler 内嵌 refine 阶段替代，业务目标（补全）保留；缺口：无原/精细化结果对比视图与独立“精细化草稿”保存（V2 直接整条编译） |
| F09 | 视频库与参考视频管理（上传预览/关联菜谱/搜索删除/模拟动作分析） | `Admin/VideoLibrary/index.tsx` + `services/videoStore.ts`（localStorage）+ `simulation/videoSimulation.ts`（模拟动作置信度）；种子视频来自 4 个 mock 案例 | 无视频页面/接口/表（仅有空表 `video_recipe_link`） | **D** | 旧视频库本身无真实解析，只有预览/关联/模拟分析；V2 完全移除，属体验与入口缺失（是否保留见 13/14 节） |
| F10 | 视频解析转菜谱（`POST /api/video/parse`） | `CulinaryMaster/src/services/cookingProcessApi.ts` `parseVideoToRecipe` 直接抛错“尚未由后端实现”；无服务端实现 | 无 | **D** | **旧项目本身未实现**，不构成真实能力损失；建议淘汰（见 14 节） |
| F11 | 菜谱→流程流水线运行（六阶段处理与状态分流） | 8003 `POST /api/auto-recipe/run` → `auto_recipe_service.run_pipeline_request` → `Auto_Recipe/pipeline/runner`；`pipeline/stages.py`（adapt/standardize/refine/structure/validate + assemble）；返回 ok/pending_review/failed/refined + 文件产物 | `compile_recipe()` 五阶段 + `save_compile_result()` 持久化 canonical/process/边；异步 `/api/jobs` SSE | **E** | V2 用资产库替代文件产物，状态语义保留（ok/pending_review/failed）；V2 输出为资产层而非独立 `data/output` 文件（产物管理见 F12） |
| F12 | 流水线输入队列与产物管理（overview/inputs/outputs/artifacts） | 8003 `GET /api/auto-recipe/overview`（refined inputs、outputs 摘要、reviews、failures、llm 通道）、`GET /outputs/{filename}`、`GET /artifacts/{filename}`（svg/md） | `GET /api/recipes/{id}/assets` 按菜谱查版本；`GET /api/assets/{kind}/{id}?revision=`；`GET /api/jobs/{id}`/SSE；无全局队列/产物文件名/SVG/md 产物 | **B** | V2 结果可查/可下载版本，但缺“审核/失败队列总览、输入队列、graph.svg/process.md 产物列表”；旧文件产物由 V2-10 归档为 legacy artifact，多数无 UI 入口 |
| F13 | 图谱分层 SVG 可视化（L0-L4、缩放/拖拽/浮层/下载） | 8003 `GET /api/graph/layered[/{dish_id}]`（Neo4j + `_render_layered_graph_svg`）；`components/Processing/GraphViewer.tsx`（滚轮缩放、拖拽、放大、下载）；用于 RecipeToGraph/RecipeLibrary | `frontend/src/components.jsx#GraphResult`：统计节点/关系 + 表格前 40 项；无 SVG/缩放/分层 | **D** | 旧图谱读取自 Neo4j；V2 仅本地投影表格，图谱可视化为 0 |
| F14 | 图谱动态钻取（dishes→expand L0-L4，点击展开/收起） | 8003 `GET /api/graph/dishes`、`GET /api/graph/expand/{node_id}`；`Admin/ProcessLibrary/index.tsx` 动态图谱（展开/收起/过滤）；`services/graphDisplay.ts` | 无节点展开 API/UI；`GET /api/graph/find` 只是按 label+name 返回菜谱 ID，不是图谱展开 | **D** | 旧动态图谱以 Neo4j 节点 ID 为键；V2 投影结构为 `(label, key)`，需重建展开接口与前端交互 |
| F15 | Neo4j 图谱导入与同步 | `POST /api/auto-recipe/import-graph` → `storage/graph_importer.import_final_json_file` 写 Neo4j 并生成 SVG/process.md；失败返回 400/404/500 | `graph/service.py::project_recipe(sink=...)` + `graph/neo4j.py::Neo4jGraphStore` 已实现；但 `apps/api/main.py` 的 graph 路由不传 sink；48 条投影全 pending；仅 `ops main graph --sync` 可调 CLI | **C** | 底层代码真实存在（C 的典型），但用户/HTTP 无法触发同步；健康页显示同步已配置与事实不符 |
| F16 | 图谱检索与知识查询（stats/dishes/chain/search/similar/trace/compare/Cypher） | 8003 `GET /api/stats`、`/api/dishes`、`/api/dishes/{id}`、`/chain`、`/api/search`、`/similar`、`/trace`、`POST /api/compare`、`POST /api/query`（直接 Cypher）；`graph_engine.Neo4jStore` 对应方法 | 仅 `GET /api/graph/find?label=&name=`（`find_recipes` 遍历当前投影） | **D** | V2 无 chain/similar/trace/compare/Cypher/统计接口；`/api/graph/find` 前端也无入口（Agent `query_graph` 会用） |
| F17 | 知识库 HTML 导出与在线打开 | 8003 `POST /api/knowledge/export`（单菜/全部）、`GET /api/knowledge/exports`、`GET /api/knowledge/dishes`、`GET /knowledge/exports/{filename}`；`_render_export_html/_write_knowledge_export`；原生 graph tab | 无 | **D** | V2 无任何导出接口/页面 |
| F18 | 图谱数据编辑（通过 Agent 工具维护 L0-L4） | `agent_core.py` 注册 `create_dish`、`delete_dish`、`read/write_tags`、`read/write_phases`、`read/write_abstracts`、`read/write_steps`、`query_neo4j`、`get_graph_stats`、`check_neo4j_connection`、`request_*_form`、`switch_neo4j_database` 等；写 Neo4j；原生 chat 交互表单确认 | Agent 7 工具：`list_recipes`、`compile_recipe`、`get_process`、`list_devices`、`build_execution`、`query_graph`、`get_assets`（全部基于资产库；无图谱写/审核/Neo4j 操作） | **D** | 旧能力是直接改 Neo4j 图；V2 无任何图谱/菜谱资产编辑型 Agent 工具（应重建为改资产 revision 后重投影，见 13 节） |
| F19 | 机械臂候选动作生成（`device.*()` + 投料提前量折算） | 8003 `POST /api/auto-recipe/robot-preview` → `auto_recipe_service.build_device_preview("robot")` → `storage/robot_function_mapper`（引用 `function/btbu_robot_device.py`）；输出 calls/warnings/text | `devices/btbu.py::translate`（含 15s/3s 提前量折算、`lead_time_changes`、warnings/unsupported）经 `POST /api/recipes/{id}/execution` 生成 artifact 资产 | **E** | V2 以标准工艺为输入的适配器替代“读取 graph JSON 文件”的旧 mapper，并持久化可复用资产；旧 `robot-preview` 文件入口无对应“按文件名预览”，但执行中心已显示 calls/warnings |
| F20 | 微蒸烤设备工作流生成 | 8003 `POST /api/auto-recipe/device-preview`（`device_type=steam_roast`）→ `storage/midea_function_mapper.build_midea_workflow`；输出 workflow_steps/warnings/text | `devices/midea.py::translate` + `devices/service.py::build_execution`；`POST .../execution`（`device_id=midea_steam_roast`）返回 workflow 步骤并落 artifact | **E** | V2 真实适配与落库；旧为文件级预览；旧 `/api/auto-recipe/device-preview` 的“按产物文件名预览”在 V2 无对应接口，但按菜谱/设备生成的能力存在 |
| F21 | 设备工艺文件库管理（列表/搜索/双视图/下载/删除/发布归档/跳执行） | `Admin/ProcessLibrary/index.tsx` + `services/processStore.ts`（localStorage）：文件列表/搜索、状态 `draft/review/failed/generated/published/archived`、`updateProcessStatus`（generated→published→archived）、机器人/美的视图、动态图谱、下载 Blob、删除、进入执行中心 | `frontend` 的“工艺文件库”=`files` 页：当前菜谱标准工艺树 + 资产版本查询/下载；无设备工艺文件列表、无状态流、无删除/搜索、无独立工艺文件库 | **B** | V2 有真实资产持久化（旧仅本地），但“库管理”能力大部分缺失；旧 `ProcessLibrary` 的状态迁移不涉及后端，V2 可设计为资产生命周期字段 |
| F22 | 执行中心本地任务全流程（警告确认/创建/开始/自动推进/取消/步骤/详情/日志/历史） | `pages/ProcessExecutionV2.tsx` + `services/executionTaskStore.ts`（localStorage）+ `simulation/*`：`createExecutionTask`/`startExecutionTask`/`advanceExecutionTask`/`cancelExecutionTask`；任务快照、步骤表、文件视图、日志、历史任务重开；`deviceDispatchIssue`/能力校验/同设备互斥 | `main.jsx` 执行中心：`POST /api/recipes/{id}/execution` → 展示 `requires_review`/warnings/步骤/调用/下载；无任务表/状态机/开始/取消/日志/历史；`result.dispatched=false` | **D** | 旧为本地模拟（无真机），但形成完整可操作闭环；V2 只有“生成/复用工艺”动作，且 `requires_review` 仅展示，未作为创建任务前门禁（因为无任务）。属主要流程断点 |
| F23 | 设备库管理（增删改查/搜索/状态登记/能力校验/类型推断/模拟运行态） | `Admin/DeviceLibrary/index.tsx` + `services/deviceStore.ts`（localStorage，2 条种子：`device-arm-a`、`device-oven-a`）+ `simulation/deviceTelemetry`（温度/运行状态模拟）；`DEVICE_TYPE_LABELS`、`ROBOT_API_CAPABILITY`/`MIDEA_API_CAPABILITY` | `main.jsx` 设备页：只读展示 `GET /api/devices` 返回的 2 个内置设备/适配能力；`config/devices.toml` 被 `load_all()` 读入但无消费者，设备写死在 `agent/service.py::DEVICES` | **D**（页面展示保留但无管理能力） | 旧设备库为本地原型/模拟遥测，V2 无任何登记/增删改/在线状态；`devices.toml` 是死配置 |
| F24 | 双设备适配器能力（BTBU/美的） | 旧能力主要分布在 8003 mapper（见 F19/F20）+ 前端设备能力常量/`deviceDispatchIssue` 校验；真实下发未实现 | `devices/btbu.py`、`devices/midea.py`、`devices/service.py` 真实代码 + artifact 落库；能力校验/警告/unsupported 返回 | **E** | V2 用新架构重写并落地，业务目标“菜谱→双设备执行工艺”可达；缺“设备在线/能力配置”前端与库管理（F23） |
| F25 | 菜谱库管理（列表/搜索/分类菜系筛选/新增编辑删除/状态/详情） | `Admin/RecipeLibrary/index.tsx` + `recipeStore.ts`（localStorage）：列表、名称/分类/图谱菜系标签搜索、新增/编辑/删除、状态（草稿/处理中/就绪/异常）、详情、从库跳转流程/工艺/执行；`recipeGraphResolver.ts` 合并图谱标签 | `main.jsx` 菜谱库：搜索名称/ID 包含、卡片列表、详情（食材/步骤）；新增只在录入页；无编辑/删除/分类/状态/标签/分页；`/api/recipes` 默认 265 条混排 HIT/legacy | **B** | V2 数据持久化更真实，但管理操作显著退化；legacy 混排导致体验“不可用”；分类/菜系标签旧来自本地字段+图谱标签，V2 canonical 有 `tags` 结构但无筛选/展示 |
| F26 | 菜谱详情分层查看与结果对比（Raw/Refined/Canonical/Step/对比） | `components/Processing/RecipeDisplay.tsx`（食材/步骤/可折叠）、`ResultComparison.tsx`（原始 vs 精细化并排/切换）；`RecipeToRecipe` 显示 refinedSteps/Ingredients | `main.jsx` 详情仅渲染 `layers.canonical`（或 raw 兜底为 canonical）的食材表与步骤；`layers.raw/refined/process` 不展示，无对比视图 | **B** | 后端四层完整可读，前端只消费 canonical；旧对比交互可直接复用 |
| F27 | 人工审核队列（pending_review 持久化/查看/修改/批准/续跑） | 8003 `GET/POST` 四接口（见 2.3）+ `auto_recipe_service.get_review_detail/update_review/approve_review/resume_review`；审核文件 `Auto_Recipe/data/review/`（4 个历史文件）；**原生工作台 automation tab** 有审核卡片、JSON 编辑器、保存/审核通过/续跑；CulinaryMaster 未接入 | V2 `compiler/pipeline.py::resume_from_review` 存在；`review/queue.py`/`failed_queue.py` 仅构造 payload；`main.py` 仅在 `/api/recipes`、`/api/jobs` 返回 `result.review`，**不落库**，无审核列表/处理/续跑 API/UI | **D** | 最关键的“AI 结果兜底”断点；旧 API 完整可用但主前端未接，V2 仅剩库函数。迁移报告也把旧 review 作为 legacy 归档，无活动队列 |
| F28 | 用户端智能问答（预置案例规则问答、快捷问题、依据） | `pages/CookingQA.tsx`：仅 `mock/pipeline.ts` 4 个案例 + `answerQuestion` 关键词规则；无后端/LLM | `frontend` 智能问答页 + `POST /api/agent/jobs` + `AgentService.chat()`：llm 模式真实 LLM 工具循环（7 工具，最多 10 次调用）、SSE 工具进度、结果卡片；无模型时可规则降级 | **E** | V2 用真实 Agent 替代旧 mock 规则；旧“依据展示”在 V2 以 tool trace/结果卡呈现，缺会话历史（见 F29） |
| F29 | 智能体对话工作台（WS、图谱/文件工具、交互式表单、Neo4j 运维、会话） | `cooking/static/app.js` + `server.py /ws` + `agent_core.AgentLoop`（约 951 行）+ `prompt_engine.py`：`_sessions` 内存会话；20+ 工具（读工作区 recipes/文件、图谱 L0-L4 CRUD、Cypher、切换数据库、动态表单 `request_neo4j_switch_form`/`request_user_form`、`update_status_panel`）；原生 chat tab 渲染工具卡/动态表单/状态面板 | `AgentService`（`agent/service.py`）：`/api/agent/chat` 与 `/api/agent/jobs`（SSE）；llm 模式 `_conversation()` 工具循环（7 资产工具，最多 10 次、600s 时限）；无模型时 `_intent()` 规则；无跨轮会话状态、无交互式表单、无图谱写/Neo4j 工具 | **B** | V2 对话入口与真实 LLM 调用保留，但工具面从“图谱编辑+运维”缩到“资产查询/生成”，会话仅单轮；旧 tool cards/表单/状态面板可借鉴 |
| F30 | Neo4j 连接检查/切换/状态与启动 | 8003 `POST /api/neo4j/check`、`POST /api/neo4j/switch`（校验后保存本机密钥）、`GET /api/neo4j/status`；原生工作台面板；`vite-local-services.cjs` 启动 Neo4j 服务/路径 | `config/graph.toml` + `Neo4jGraphStore.from_config()` + `ops main graph --sync`；`GET /api/health`/`/api/config/status` 仅返回 `configured`（按 uri 是否填写）；无 check/switch HTTP、无启动器、无真实连接探测 | **C** | 底层存储类与配置存在；HTTP/UI 无连接测试与切换；当前 7687 未监听且 48 条 pending，健康页却报 `REAL/configured` |
| F31 | 配置摘要与设置/状态查看 | 8003 `GET /api/config`（脱敏 api_key/password）、`/api/neo4j/status`；原生工作台状态面板 | `frontend` `settings` 页 + `GET /api/config/status`（llm 模式、neo4j configured、asset_store 路径）；`GET /api/agent/health`、`/api/devices` | **B** | V2 有只读设置页，但无可通过 UI 改配置/测试连通性的操作；配置项实际在后端 toml（重启生效） |
| F32 | 用户端/管理端分区与上下文携带 | `navigation/contract.ts` `guardNavigation`（禁止用户↔管理跨端直跳）、`areaNav.ts` `createHomeNav`；页面传 `recipeId/deviceId/processId` 上下文 | `main.jsx` `userPages`/`adminPages` 导航分组；选中菜谱 (`selected`) 全局共享，页面跳转可保留当前菜谱；无导航守卫，Any hash 可进任意页 | **B** | 分区入口与“选中菜谱”上下文在，但无跨端守卫/无设备、工艺上下文携带；V2 设计为单一工作台，是否恢复硬守卫需产品决定 |

### 4.1 历史子系统（不计入 32 项核心口径）

| # | 功能 | 旧实现 | V2 | 状态 | 说明 |
| --- | --- | --- | --- | --- | --- |
| H01 | DAG 生成与可视化（5002） | `cooking-process/backend/services/dag/app.py`（parse/classify/nutrition/stats/dag-image）+ `cooking-process/frontend` | 无 | D（历史） | 现行 8003/CulinaryMaster 不引用；建议淘汰 |
| H02 | 指令 DSL 生成与资源调度（5003） | `cooking-process/backend/services/instruct/` | 无 | D（历史） | 与 V2 Standard Process/设备适配器路线重叠；建议淘汰 |
| H03 | 早期三服务前端（登录/Dashboard/实验台/管线监控/日志/设置/Help） | `cooking-process/frontend/src/App.tsx` 9 页，代理 5001/5002/5003 | 无 | D（历史） | 非现役主前端；保留代码参考，不恢复 |

---

## 5. 前端页面和交互差异

### 5.1 页面映射

| 旧 CulinaryMaster（10 页） | V2（10 页） | 对应关系 | 差异要点 |
| --- | --- | --- | --- |
| 首页 `pages/Home` | 首页 `home` | 部分继承 B | 旧有一键启停/最近任务/任务动态/在线设备；V2 只读状态 + 4 统计卡，无启停/动态 |
| 视频转菜谱 `User/VideoToRecipe` | 菜谱录入 `compile`（部分） | 部分替代 | 旧前端有视频选择/播放/精细化 SSE/结果对比；V2 变为纯表单/JSON 编译，无视频、无对比；5001 SSE 进度保留为 jobs SSE |
| 菜谱转流程图 `User/RecipeToGraph` | 流程查询 `graph` + 菜谱录入部分 | 退化 | 旧能生成流水线、导入 Neo4j、看 L0-L4 SVG、缩放下载；V2 仅看当前投影前 40 节点表格 |
| 菜谱转工艺 `User/RecipeToProcess` | 执行中心 `execution`（部分） | 替代/退化 | 旧选设备生成候选并保存工艺文件库；V2 直接生成执行资产，无“工艺文件库保存/状态” |
| 智能问答 `CookingQA` | 智能问答 `agent` | E 替代 | 旧为 mock 规则；V2 为真实 LLM Agent + 7 工具（但无旧 8003 Agent 的图谱编辑/表单） |
| 执行中心 `ProcessExecutionV2` | 执行中心 `execution` | 退化 | 旧本地任务全流程；V2 仅生成/复用执行资产与展示 |
| 管理端·菜谱库 `Admin/RecipeLibrary` | 菜谱库 `recipes` | 部分继承 B | V2 无新增/编辑/删除/导入入口（导入在 compile）、无分类/菜系/状态筛选 |
| 管理端·视频库 `Admin/VideoLibrary` | 无 | 缺失 D | — |
| 管理端·工艺文件库 `Admin/ProcessLibrary` | 工艺文件库 `files` | 部分继承 B | V2 只展示当前菜谱标准工艺 + 版本，非设备工艺文件库，无状态/删除/搜索/动态图谱 |
| 管理端·设备库 `Admin/DeviceLibrary` | 设备库 `devices` | 部分继承 B（实质退化） | V2 只读 2 个内置设备，无 CRUD/状态登记/遥测模拟 |
| （无独立设置页，8003 原生配置接口） | 系统配置 `settings` | V2 新增/整合 | 只读状态；旧通过原生面板/API 可切换 Neo4j |
| 8003 原生工作台（chat/automation/graph/layered + 面板） | 无对应整体页面 | 未继承 D/C | Agent 对话部分由 V2 agent 页替代；审核/机械臂函数/知识导出/分层图谱全部缺 |
| 早期三服务前端 9 页 | 无 | 历史 D | 建议淘汰 |

### 5.2 关键交互差异（用户实际感受）

1. **图谱**：旧“流程图谱”可缩放、拖拽、放大查看、下载 SVG，并能从菜品节点逐层点开阶段/抽象步骤/步骤/状态；V2“流程查询”只能看到节点/关系数量与前 40 项表格，没有图。
2. **审核**：旧原生工作台可查看待审核卡片、编辑 `structured` JSON、保存、审核通过并继续流水线；V2 编译遇到校验问题只提示“需要人工审核”，没有后续页面，客户端重试会重新提交。
3. **任务中心**：旧执行中心有任务创建、警告勾选、开始/取消、自动推进步骤、日志、历史任务重开；V2 执行中心是“生成/复用执行工艺 + 展示结果”的单次动作页。
4. **菜谱管理**：旧菜谱库可直接新增/编辑/删除、批量导入、按分类/菜系标签筛选、从菜谱跳工艺/执行；V2 只能看列表/详情或去录入页重新编译。
5. **视频入口**：旧首页/用户端/管理端围绕视频组织（参考视频→精细化）；V2 去掉视频概念，改为“输入菜谱文本/JSON 直接编译”。视频能力本身旧也是模拟，非真要照搬。
6. **双区结构**：两者都有“用户功能/管理功能”双入口，但 V2 是同一 React 单页 + 左侧导航（用户页 5 个/管理页 4 个），旧是三区组件（Home/User/Admin）+ 跨端守卫。

---

## 6. 后端业务与 API 差异

| 能力域 | 旧（5001 + 8003） | V2（API + ops CLI） | 状态 |
| --- | --- | --- | --- |
| 菜谱编译/精细化 | 5001 `POST /api/process`（SSE，仅 refined）；8003 `POST /api/auto-recipe/run`（完整流水线、文件产物） | `POST /api/recipes`（同步）/ `POST /api/jobs`（异步+SSE）/ `GET /api/jobs/{id}`、`/events`；`compile_recipe` 五阶段 + `save_compile_result` | E |
| 菜谱精细化的独立草稿 | 5001 只生成 refined；旧 `prepare_refined_recipe` 支持只出 refined | V2 `prepare_refined_recipe`/`run_from_refined` 库函数存在，但无 HTTP 暴露 | C（未暴露） |
| 审核 | 8003 `/api/auto-recipe/reviews/*` 4 个 + `resume-review`，文件持久化 | 无 HTTP；仅 `resume_from_review` 库函数与 payload 构造函数 | D |
| 菜谱输入/上传 | 8003 `POST /api/recipes/upload`（multipart，txt/md/json，落盘并立即 refined）、工作区列/读 | 无 multipart；`POST /api/recipes` 接受 `raw_content`（dict 或字符串）+ `input_type`；前端仅 JSON | B |
| 同步文件产物 | `outputs/{filename}`、`artifacts/{filename}`（svg/md）、`overview` | `GET /api/recipes/{id}/assets`（版本列表）、`GET /api/assets/{kind}/{id}?revision=`；无文件产物浏览 | B |
| 图谱读取 | stats/dishes/chain/search/similar/trace/compare/query Cypher | `GET /api/graph/find`（label+name）；`GET /api/recipes/{id}/graph` 读投影 | D |
| 图谱可视化数据 | layered SVG、dishes/expand 图节点数据 | `GET /api/recipes/{id}/graph` 返回投影 `nodes/relationships`（label/key/properties） | B/C（数据在，视图/展开缺） |
| Neo4j 写入/同步 | `POST /api/auto-recipe/import-graph` 真实写 Neo4j + SVG | `project_recipe(sink=...)` 有代码；HTTP 不传 sink | C |
| 设备预览 | robot-preview/device-preview（按输出文件名） | `POST /api/recipes/{id}/execution`（按菜谱+设备，资产持久化+复用） | E |
| 知识导出 | `/api/knowledge/*` + `/knowledge/exports/*.html` | 无 | D |
| Agent | WS `/ws`（AgentLoop，20+ 工具，会话、表单、Neo4j 切换） | `POST /api/agent/chat`、`/api/agent/jobs`（7 工具，无状态/无表单） | B |
| 配置/健康/Neo4j 运维 | `/api/config`、`/api/neo4j/status\|check\|switch`、`/api/health/live\|dependencies` | `/api/health`、`/api/config/status`、`/api/devices`、`/api/agent/health`、`/api/agent/tools` | B（缺 check/switch/依赖探测） |
| 资产/版本/血缘 | 无（文件输出 + localStorage + Neo4j） | `GET /api/assets/{kind}/{id}`、`GET /api/recipes/{id}/assets`、SQLite `revisions/generations/edges` | **V2 新增优势** |
| 标准工艺 | 原型 `Auto_Recipe/standard_process` 已有 3 文件但主链路 0 调用（旧 README 自述） | `process/service.py::build_process`、`process/validator.py`、`GET/POST /api/recipes/{id}/process`、前端树形视图 | **V2 新增/补齐** |
| 任务并发/超时 | 8003 同步 `asyncio.to_thread` + 管线无统一并发控制 | `_job_slots` 信号量 `max_concurrency=2`、`recipe_timeout_seconds=600`、SSE 事件 | V2 新增 |

**接口契约差异需注意**（供 GPT 决定兼容策略）：

- 旧 8003 所有业务错误用 `HTTPException(detail=...)`，5001 用 `{"success": false, "message", "error"}`；V2 统一 `FastAPI HTTPException(detail)`。
- 旧路径以 `/api/auto-recipe/*`、`/api/graph/*`、`/api/dishes/*` 命名；V2 以 `/api/recipes/*`、`/api/jobs/*` 为主。旧 `API说明.md` 中的对接路径在 V2 全部 404（除 `/api/health`），不能直接对接旧调用方。
- 旧 `input_type` 值为 `text/markdown/structured_json`，V2 `compiler/adapters` 支持同值（`dispatch_raw`），但 `RecipeInput` 默认 `structured_json` 且前端不暴露 text。

---

## 7. 数据、工艺、图谱和设备能力差异

### 7.1 数据迁移与可用性

| 数据 | 旧现状 | V2 迁移/现状 | 差异/缺口 |
| --- | --- | --- | --- |
| 原始 cooking JSON | `data/cooking_data` 210 份（`0_青椒炒肉丝_cooking.json` … `108_清炒小菜_cooking.json`） | 210 个数字 ID 资产导入为 **legacy**（`raw` 为原 dict，`canonical=None`、无 process） | 数据在但**不能用于工艺/图谱/执行**，需重编（见第 4 篇第四节/前份文档方案） |
| final_json 菜谱 | `Auto_Recipe/data/output` 等 53 个 `dish_*` ID（6 个自环 Pending） | 53 个 `dish_*`：47 转 canonical + process（HIT），6 self-loop 留 legacy；另 1 测试菜谱等历史项 | 47 HIT 可用；6 道自环依赖需上游/人工修，未解决 |
| 旧图谱 raw_dag_v1 | `cooking-process/data/dag_data` 210 份 | 原文件归档为 legacy graph，未重建成新版投影 | 不复用旧图谱，V2 由 canonical/process 重新投影 |
| 旧审核记录 | `Auto_Recipe/data/review` 4 份 | 作为 legacy artifact 归档，无活动审核队列 | 审核能力缺失（F27） |
| 旧标准工艺参考 | `Auto_Recipe/data/standard_process` 3 份 | 作为 legacy 参考归档，不提升为 active process | 2 份旧标准工艺因待人工确认/缺源未激活；V2 已有 47 份真实 process |
| 旧设备执行参考 | `菜谱执行函数整理` 30 道/17 道、95 个历史执行文件 | 1257 legacy artifact 归档（含设备函数整理产物），不可派发 | 历史文件大部分无 UI 入口；V2 当前执行资产仅对 47 道有效菜谱生成 |
| 历史工作区菜谱 | `cooking/workspace/recipes` 15 份（txt/json） | 部分进入 53 final_json；未逐项确认 | 需按 name/dish 映射核查是否有遗漏（UNKNOWN） |
| 原始语料 1.8G | `cooking-process/data/raw/recipe_corpus_finetune.json`（1,479,764 行，无 Recipe ID） | **未迁移**（迁移报告理由：无 Recipe ID） | 不构成菜谱资产缺失；作为训练语料需单独治理 |
| 浏览器本地数据 | 旧菜谱编辑/新增、工艺文件状态、设备登记、视频关联、执行任务/日志、审核修改草稿均存 localStorage | V2 不读取旧浏览器存储；无导入工具 | **无法从仓库恢复**；若用户旧浏览器仍有业务数据，需单独导出（UNKNOWN） |
| Neo4j 历史图库 | 旧 8003 写入的 Neo4j 图（标签/节点/边/知识导出） | 未迁移；V2 48 条投影全部 pending；本机 7687 未监听 | 旧图数据仍在旧环境（未启动验证），V2 不依赖旧图 |
| 旧库表/字段 | 旧无统一 DB；文件 + localStorage + Neo4j | SQLite `assets/revisions/generations/edges/graph_projections/generation_attempts` + `assets/` blobs | V2 是全新资产模型，非旧 schema 1:1 迁移；属性字段不同（旧 L0-L4 Neo4j 标签 vs V2 `Recipe/Hyperedge/Ingredient/Action/State/Tool/StandardFunction`） |

### 7.2 工艺（Process）

- 旧：真正被主链路消费的是 Auto_Recipe 输出的 `final_json` + `graph.json` 及双设备 mapper 产物；标准工艺 L2 只有原型文件与未接线 builder；无统一工艺资产版本/状态机（前端 localStorage 里的 `generated/published/archived` 只存在浏览器）。
- V2：`Standard Process IR V1.2`（`process/service.py::build_process`、`process/validator.py`、`process/schema.py`），与 recipe/process/artifact 资产版本、gen_key 血缘、`GET/POST /api/recipes/{id}/process`、前端 `ProcessTree` 均为真实；47 道有效菜谱均有 process，是 V2 **新增的真实能力**。
- 差距：V2 无工艺文件“发布/归档/删除/搜索/生命周期”操作；无“按设备类型分别保存工艺文件”的库概念（只有 artifact 资产）；旧 `process.md`/文本工艺下载在 V2 改为 JSON 下载（`GET .../process` + download 保存为 .json；artifact 下载也为 JSON envelope）——需确认是否要保留可读 Markdown/文本导出。

### 7.3 图谱

| 维度 | 旧 | V2 |
| --- | --- | --- |
| 存储/后端 | Neo4j（`graph_engine.Neo4jStore`）；写/读/查询/统计/对比/溯源均 Cypher；可连接切换 | SQLite `graph_projections` 文档 JSON（离线投影）；`Neo4jGraphStore` 仅底层同步类 |
| 数据模型 | 菜品/制作流程/阶段/抽象步骤/具体步骤/状态链/标签/食材/动作/工具等，L0-L4 分层 | Recipe/Hyperedge/Ingredient/Action/State/Tool/StandardFunction；47 道投影合计 1469 合并节点/2991 关系 |
| 可视化 | `/api/graph/layered/{id}` 返回 L0-L4 SVG；`GraphViewer` 缩放拖拽下载；`ProcessLibrary` 动态图展开/收起；原生 layered tab 总览全部 | 前端 `GraphResult`：节点/关系数量 + 前 40 行表格；无 SVG/分层/展开/缩放 |
| 查询/检索 | stats/dishes/chain/search/similar/trace/compare/query(Cypher) | `/api/graph/find?label&name`（后端）；Agent `query_graph` 工具 |
| 编辑 | Agent 工具直接改 Neo4j（read/write tags/phases/abstracts/steps、create/delete dish） | 无编辑接口/工具；只能重新编译生成新 canonical 再由 projector 写本地投影 |
| 同步/状态 | 长期在线 Neo4j；`import-graph` 成功即写完并渲染 SVG；失败明确 500 | 投影 `pending` 固定；API 不传 sink；`/api/health` 却 `neo4j: REAL, neo4j_sync: configured`；7687 未监听 |

### 7.4 设备与执行

| 维度 | 旧 | V2 |
| --- | --- | --- |
| 设备模型 | 前端 `deviceStore` localStorage：2 种子设备（`device-arm-a` 机械臂、`device-oven-a` 微蒸烤）、状态/能力/类型字段；无后端设备表 | 后端 `AgentService.DEVICES` 写死 2 设备；`config/devices.toml` 被读但未消费；`GET /api/devices` 只读 |
| 适配器 | 8003 `storage/robot_function_mapper.py` + `midea_function_mapper.py` + `function/btbu_robot_device.py`；产出候选 calls/workflow/warnings | `devices/btbu.py::translate`、`devices/midea.py::translate`、`devices/service.py::build_execution`；基于 Standard Process；输出 artifact 资产 + `lead_time_changes`/warnings/unsupported；真实代码（非 mock） |
| 设备执行产物 | 8003 预览结果加 `processStore` localStorage 工艺文件；`菜谱执行函数整理` 离线 30/17 道文件 | artifact 资产（`artifact:{recipe}:{device}`）+ SQLite 版本/血缘 + HIT 复用；47 个有效执行资产左右；无 UI 列表/生命周期 |
| 执行任务 | 本地模拟任务（localStorage）：创建/开始/自动推进/取消/日志/快照；无真实设备下发 | 无任务；只返回 `requires_review`/`dispatched:false`/download URL |
| 真实设备 | 未实现（文档+UI 标注） | 未实现（`dispatch_available:false`） |

### 7.5 资产与自动复用能力（V2 新底座，不可回退）

- V2 `AssetStore`：`revision` 追加、内容哈希/语义 fingerprint、gen_key 幂等、`recipe_to_process`/`process_to_artifact` 血缘、`HIT/STALE/MISS/legacy` 判定；`GET /api/recipes/{id}/assets` 提供版本。
- 已发现的数据质量缺陷（前次 V2-10 审查）：冲突副本隔离、`process_to_artifact` 错误边来源/重复、legacy generation 缺失等，需修复而非重写。这些是数据血缘问题，不影响“模块不需要重做”的判断，但会影响血缘查询/审计可信度。

---

## 8. Agent 和智能能力差异

| 能力 | 旧 | V2 | 状态 |
| --- | --- | --- | --- |
| 对话协议/入口 | 8003 `/ws` WebSocket + 缓存 `_sessions`（按 session_id 在进程内存中保留 AgentLoop 与消息历史）；原生工作台 chat tab 渲染文本/工具卡/动态表单 | `POST /api/agent/chat`（同步）与 `POST /api/agent/jobs`（异步 202 + SSE `/api/jobs/{id}/events`）；V2 `agent` 页面用 jobs + SSE；无会话 ID/跨轮记忆 | B |
| 模型与规划 | `agent_core.AgentLoop` 支持 Anthropic/OpenAI 风格 tool_calls 循环；`prompt_engine.AGENT_SYSTEM/trim_messages`；工具多（见下） | `AgentService`：`llm` 模式 `_conversation` 用 `LLMGateway.tool_turn`，system prompt 限定中文、最多 10 次工具调用、600s 时限、禁止编造；无模型时 `_intent` 规则路由 | B（V2 真实；约束/工具少） |
| 工具清单 | 20+：`read_recipe/list_recipes/read_file`、`list_dishes/search_dishes/create_dish/delete_dish`、`read/write_tags`、`read/write_phases`、`read/write_abstracts`、`read/write_steps`、`query_neo4j/get_graph_stats/check_neo4j_connection`、`request_neo4j_switch_form/request_user_form/switch_neo4j_database/update_status_panel` 等 | 7：`list_recipes/compile_recipe/get_process/list_devices/build_execution/query_graph/get_assets` | B/D：资产型工具为 V2 新架构能力；图谱编辑/Neo4j/表单/文件读取类未继承 |
| 交互式表单/确认 | `request_user_form`、`request_neo4j_switch_form` 可推送动态表单，前端渲染并回传 `form_submit`；删除菜品要求二次确认；`switch_neo4j_database` 需连接信息 | 无表单工具；无删除/写操作故无确认；compile/execution 为普通工具调用，不向用户二次确认 | D |
| 上下文 | 旧原生 chat 通过会话消息历史自动携带；CulinaryMaster CookingQA 基于预置 mock 数据 | V2 Agent 页面把 `selected`（recipe_id）拼入消息文本 `当前菜谱：{selected} 。用户需求…`；后端 `_recipe_id` 正则仅匹配 `dish_[\w\-]+`；`_intent` 只识别 `dish_*` | B（legacy 数字 ID/中文菜名无法被正则提取，GLM 模式下依赖 LLM 解析） |
| 结果呈现 | 原生工作台：文本、工具卡（JSON input/result）、动态表单、状态面板、知识导出链接 | V2 前端 `AgentResult`/`ToolResult`：按工具类型渲染菜谱列表、工艺树、设备、执行步骤、资产表格；off 支持 trace SSE 进度 | E/B（V2 结果卡更适合当前资产；缺工具卡通用JSON/表单） |
| 工具安全/审计 | `agent_core` 注册工具无权限层（本机无鉴权）；工具输入脱敏密码；`_reject_write_cypher` 保护只读查询 | V2 工具 schema 校验 + `LLMGateway` 超时 + tool trace 仅任务内存；无持久审计/权限层；无图谱写工具故风险更低 | B |

---

## 9. 完整业务流程对照

### 9.1 旧系统真实主流程（按代码还原）

```text
[首页/资源管理]
  ├─ 菜谱/视频/设备/工艺管理（浏览器 localStorage，模拟分析/遥测）
  └─ 一键启动 5001/8003/Neo4j

[用户端主流程]
  视频转菜谱页（或直接菜谱）
    → 5001 POST /api/process（SSE：形状/温度/时间/用量精细化）
    → 保存 refined 到 localStorage 菜谱
    → 菜谱转流程图：8003 /api/auto-recipe/run（六阶段，LLM 校验→成功输出文件/待审核文件/失败文件）
        → 若 pending_review：原生工作台人工审核（save/approve/resume） → 续跑
        → /api/auto-recipe/import-graph 写 Neo4j + 生成 graph.svg/process.md
        → /api/graph/layered/{dish_id} 渲染 L0-L4 SVG（前端缩放/钻取）
    → 菜谱转工艺：/api/auto-recipe/device-preview（robot/steam_roast）
        → 预览候选动作/workflow + warnings
        → 保存为工艺文件（localStorage：generated）
        → 工艺文件库（发布/归档/删除/动态图谱/下载）
    → 执行中心（完全本地模拟：选工艺→警告确认→创建任务→开始/自动推进/取消→日志/历史）
    → 无真实设备下发

[智能问答]
  CulinaryMaster：mock 规则问答（无后端）
  8003 原生工作台：WS Agent → Neo4j 图谱读写/查询/切换/知识导出/机械臂预览/流水线审核
```

### 9.2 V2 当前流程

```text
[首页/服务状态]
  → 用户功能：录入菜谱（表单/JSON）→ /api/jobs（SSE）→ compile_recipe（adapt/standardize/refine/structure/validate）
      → ok：save_compile_result → recipe asset + process asset（HIT）
      → pending_review：仅返回审查 payload（结束，无法处理）
      → failed：仅返回失败 payload
  → 工艺查询：GET/POST process（HIT）；ProcessTree 展示；legacy 提示
  → 流程查询：GET graph（自动投影本地文档）；表格前 40 节点
  → 智能问答：/api/agent/jobs（7 工具）→ 资产查询/编译/工艺/设备/执行/图谱查找
  → 执行中心：选设备 → /api/recipes/{id}/execution → 生成/复用 artifact → 展示警告/步骤/下载
  → 管理功能：菜谱库（列表/详情）、工艺文件库（标准工艺+版本）、设备库（只读2设备）、系统配置（只读）
  → 无审核闭环、无设备工艺文件库、无任务/日志、无图谱可视/展开、无知识导出、无视频
```

### 9.3 流程断点清单（相对旧可完成的操作）

| # | 旧能完成、V2 无法完成 | 断点位置 | 影响 |
| --- | --- | --- | --- |
| 1 | 编译 pending_review 后人工查看/修改/批准/续跑 | V2 无审核表/API/UI（`main.py` 仅透传 `result.review`；`pipeline.resume_from_review` 不可达） | AI 整理失败的菜谱永远无法人工修复，用户只能重试 |
| 2 | 菜谱编辑后再生成新版本/删除/分类筛选/批量导入 | V2 菜谱库无编辑/删除/筛选；导入仅单 JSON | 菜谱库无法治理；150+ legacy 混排 |
| 3 | 查看分层流程图、缩放、按节点钻取 | V2 GraphResult 只表格前 40 | 图谱资产对用户几乎不可用 |
| 4 | 工艺文件发布/归档/删除/搜索/按设备查看 | V2 无工艺文件库，只有标准工艺树+版本 | 无法把工艺作为可管理对象交付 |
| 5 | 执行任务创建/开始/取消/日志/审批确认门禁 | V2 无任务表/状态机；`requires_review` 仅提示 | 无法做执行前核对与执行记录沉淀 |
| 6 | 设备增删改查/登记在线/能力校验/运行状态 | V2 设备只读写死；`devices.toml` 无消费者 | 设备配置化不可用 |
| 7 | 图谱检索（按食材/动作/工具查菜、相似、溯源、对比） | V2 仅后端 `/api/graph/find`，无 UI；无 chain/compare | 知识图谱只“看当前菜”，不能“查关系” |
| 8 | 知识库 HTML 导出 | V2 无接口 | 无法把图谱/菜谱整理交付给外部 |
| 9 | 参考资料/视频入口管理 | V2 无视频库/视频关联（表空） | 旧演示性流程丢失（旧本身无解析） |
| 10 | 原始/精细化结果对比、精细化草稿独立保存 | V2 前端只显示 canonical；无对比组件 | 用户看不到“整理前后差异”，验收不直观 |
| 11 | 旧 8003 API 调用方按 API 说明对接 | V2 旧路径 404（路径/响应 schema 全变） | 若存在外部工具链/脚本调用旧接口，迁移成本高（UNKNOWN 是否有外部调用方） |

---

## 10. 已经完成但尚未暴露给用户的功能（V2）

1. **`GET /api/graph/find`**：已实现按 Ingredient/Action/Tool/StandardFunction 名称查关联菜谱；前端无搜索入口，仅 Agent `query_graph` 间接用。
2. **四层资产查看**：`GET /api/recipes/{id}` 返回 `raw/refined/canonical/process`；前端只用 canonical（raw 作兜底），refined 完全未展示；历史版本下载也未展示 raw/refined 层。
3. **文本/Markdown 输入适配**：`compiler/adapters/text_adapter.py`、`dispatch_raw(content, input_type="text"/"markdown")` 已实现；API `RecipeInput` 接受 `raw_content` 字符串 + `input_type`，但前端只接 JSON 文件；无 multipart 上传。
4. **同步编译 `POST /api/recipes`**：存在但前端未用（统一走 jobs SSE）。
5. **审核续跑库函数 `resume_from_review` + `review/queue.py` / `failed_queue.py` 构造器**：已实现；无存储/API/UI。
6. **Neo4j sink 同步能力**：`graph/service.py::project_recipe(sink=...)`、`graph/neo4j.py::Neo4jGraphStore.from_config()`、`apps/ops/main.py graph --sync` 已实现；Web API 不传 sink，用户不可达。
7. **`POST /api/recipes/{id}/graph/project`** 显式投影接口：前端无按钮（页面选择菜谱自动 GET graph）。
8. **通用资产读取 `GET /api/assets/{kind}/{id}?revision=`**：可读取历史版本与 legacy artifact；前端仅 Recipe/Process/Artifact 局部用，旧归档 artifact 无浏览页。
9. **多版本资产与血缘**：`revisions/generations/edges` 完整模型、`asset_versions()`；前端只有“按当前菜谱查询版本”的简化表。
10. **设备适配器 BTBU 提前量折算/`lead_time_changes`/`unsupported`**：已实现并在执行结果返回；前端展示简略，`requires_review` 仅显示警告不阻断（无任务可阻断）。
11. **标准工艺预览文本 `process/preview.py::render_preview` 与 `ops process inspect`**：CLI 可用，Web 不暴露。
12. **图谱写删除能力**：`project_recipe(delete=True)` 与 ops CLI 支持，无 Web/Agent 工具。

---

## 11. 完全缺失或退化的功能清单

### 11.1 完全缺失（D）

- 服务一键启动/停止与依赖探测（`vite-local-services.cjs` 等价物）
- 最近动态/最近任务日志（旧首页 `TaskLogCard`/`recentTasks`）
- 视频库（上传预览/关联菜谱/搜索删除/模拟动作分析）与视频转菜谱入口
- 视频解析转菜谱（旧也未实现，占位）
- 图谱分层 SVG 可视化/缩放/浮层/下载
- 图谱动态钻取（dishes/expand，L0-L4 节点展开）
- 图谱只读检索（stats/dishes/chain/search/similar/trace/compare/Cypher）
- 知识库 HTML 导出
- 图谱数据编辑（Agent 写工具/菜品增删）
- 审核队列（持久化/查看/修改/批准/续跑）及其前端
- 执行中心本地任务（确认/创建/开始/推进/取消/步骤/详情/日志/历史）
- 设备库管理（增删改查/状态登记/能力校验/模拟运行状态）
- 早期三服务 DAG/Instruct/前端（历史，不恢复）

### 11.2 退化/部分继承（B/C）

- 菜谱文件导入（TXT/MD/批量/multipart 上传）
- 流水线输入/产物队列管理（overview、outputs、SVG/md 产物）
- 菜谱库管理（编辑/删除/分类菜系筛选/状态/标签）
- 菜谱详情分层查看与原始/精细化对比
- 工艺文件库（设备工艺列表/搜索/双视图/发布归档删除）
- 智能问答/Agent（工具面收窄、无会话历史、无表单/图谱编辑）
- 健康检查/配置（缺 Neo4j 连接测试/切换/真实同步状态；neo4j 状态误报）
- 首页统计与双区导航（缺任务/最近动态/硬守卫）
- Neo4j import/sync（C）
- 精细化独立草稿/结果对比（C/B）

---

## 12. 应该直接迁移的旧项目功能（第一类）

> 原则：旧业务逻辑成熟、不冲突 V2 资产架构；迁移时用 V2 存储/接口重写外层，但业务规则与交互直接继承。

| 旧功能 | 旧文件/函数（可直接参考/迁移） | V2 落点建议 | 涉及 V2 文件 | 优先级 |
| --- | --- | --- | --- | --- |
| 审核队列与续跑 | `Auto_Recipe/review/{queue,failed_queue}.py`；`auto_recipe_service.py::get_review_detail/update_review/approve_review/resume_review`；`cooking/static/app.js` 审核卡片/编辑/批准/续跑流程 | 新增审核表/队列目录（SQLite `reviews` 或资产化 review payload）；API `GET /api/reviews`、`GET /api/reviews/{id}`、`POST /save`、`/approve`、`/resume`；前端审核页/菜谱库待审核分区 | `src/apps/api/main.py`、`src/cooking/compiler/pipeline.py`（已有 `resume_from_review`）、`src/cooking/compiler/review/*`、`frontend/src/main.jsx` | P0 |
| 菜谱导入解析（JSON/TXT 分段/批量） | `CulinaryMaster/src/services/recipeFileImport.ts`、`components/RecipeEntryPanel.tsx`（`parseIngredientLine`、批量多选） | 前端导入组件 + 后端 multipart `POST /api/recipes/import`（或前端解析后走 jobs）+ 批量任务汇总 | `frontend/src/main.jsx`、`src/apps/api/main.py`、`compiler/adapters/text_adapter.py` | P0 |
| 菜谱/精细化结果对比 UI | `components/Processing/ResultComparison.tsx`、`RecipeDisplay.tsx` | 菜谱详情增加 Raw/Refined/Canonical 切换与对比；后端四层已具备 | `frontend/src/components.jsx`、`src/cooking/infra/asset_store.py`（无需改逻辑） | P0 |
| 菜谱库 CRUD/标签搜索 UI 逻辑 | `Admin/RecipeLibrary/index.tsx`、`services/recipeStore.ts`、`services/recipeGraphResolver.ts`（`cuisineTagValues`/`recipeCuisineTags`） | 菜谱列表增删改查走 V2 API（编辑=重新编译写新 revision，删除=软下架/归档）；标签来自 canonical.tags，筛选 API 支持 status/tag/query | `src/apps/api/main.py`、`src/cooking/infra/asset_store.py`、`frontend/src/main.jsx` | P0 |
| 图谱分层 SVG 渲染 | `20260707-cooking-v3/cooking/server.py::_render_layered_graph_svg`、`graph_engine.py` 的 `get_dish_graph/get_step_chain` 查询语义；`CulinaryMaster/src/components/Processing/GraphViewer.tsx`（缩放/拖拽/下载） | 在 V2 投影上实现 L0-L4 分层布局与 SVG（Recipe→phases→abstracts/steps→actions/state/deps），或把投影同步 Neo4j 后复用渲染；前端增加 GraphViewer | `src/cooking/graph/*`、`src/apps/api/main.py`、`frontend/src/components.jsx` | P1 |
| 图谱动态展开交互 | `Admin/ProcessLibrary/index.tsx` 动态图谱、`services/graphDisplay.ts`（展开/收起/过滤/合并）、`services/cookingProcessApi.ts` 的 `getGraphDishes/expandGraphNode` | 基于 V2 投影 `(label,key)` 增加 `GET /api/graph/recipes`、`GET /api/graph/expand?node=...`；前端复用展开/过滤逻辑 | `src/cooking/graph/projector.py`、`service.py`、`frontend/src/components.jsx` | P1 |
| 机械臂/美的映射规则校验 | `Auto_Recipe/storage/{robot_function_mapper,midea_function_mapper}.py`、`Auto_Recipe/audit/lead_*`、`function/btbu_robot_device.py`；`菜谱执行函数整理` 30/17 道产物 | 作为 V2 `devices/btbu.py`/`midea.py` 回归基准（golden 对比），不重写规则；重点校验提前量折算一致性 | `src/cooking/devices/{btbu,midea}.py`（规则已移植，补回归测试） | P1（回归验证） |
| 知识库 HTML 导出（若保留） | `server.py` `_render_export_html/_collect_dish_export/_write_knowledge_export`；`static/app.js` `exportKnowledge` | 从 V2 投影/资产生成 HTML 导出（单菜/全部） | 新增 `src/cooking/export/` 或 `apps/api` 路由 + 前端入口 | P2 |
| 设备库管理界面 | `Admin/DeviceLibrary/index.tsx`、`services/deviceStore.ts`（表单字段/类型推断/能力校验） | 设备注册表落 SQLite 或 `config/devices.toml`（要求有消费者）；接口 CRUD/在线登记；前端设备页编辑 | `src/cooking/devices/*`、`src/apps/api/main.py`、`frontend/src/main.jsx` | P1/P2 |
| 用户/管理上下文携带 | `navigation/areaNav.ts`、`routes` 传参 | 保持当前选中菜谱全局上下文；需要时把 deviceId/processId 纳入 workbench state | `frontend/src/main.jsx` | P2 |

---

## 13. 应该重新构建的功能（第二类）

> 旧功能与 V2 架构冲突（旧多为 localStorage/直接写 Neo4j/多服务进程），但业务目标必须保留，需在 V2 重新设计。

| 业务能力 | 旧实现方式（为何不能直接照搬） | V2 建议形态 | 涉及 V2 文件 | 优先级 |
| --- | --- | --- | --- | --- |
| 执行中心任务与确认流 | `executionTaskStore.ts` localStorage + `simulation/*` 定时器推进；无服务端持久化/无真实执行 | 新增 SQLite `execution_tasks`/`execution_task_logs`（或资产化任务快照）；API 创建/确认/开始/取消/步进（服务端模拟或仅状态机）/查询；保留“本地模拟、不下发真机”标识；`requires_review` 作为创建任务前必须人工确认的门禁；任务快照引用 artifact gen_key 防漂移 | `src/apps/api/main.py`、新增 `src/cooking/execution/`、`frontend/src/main.jsx` | P1 |
| 工艺文件库与生命周期 | 旧 `processStore` localStorage，`generated→published→archived` 仅浏览器状态；工艺文件是本地拼装文本 | 在 artifact/process 资产上增加生命周期字段（或单独 process_releases 表）：draft/generated/published/archived；接口发布/归档/恢复/删除（软删）；前端工艺文件库按设备/released 管理；执行中心只接受 generated/published | `src/cooking/infra/asset_store.py`、`registry/sqlite.py`、`src/apps/api/main.py`、`frontend/src/main.jsx` | P1 |
| 图谱数据编辑（Agent/管理端） | 旧 Agent 工具直接对 Neo4j 做 L0-L4 写操作；与 V2“资产 revision+投影”架构不一致，且绕过 canonical/process 校验 | 编辑对象改为 recipe canonical/process 资产：生成新 revision（保留旧版）+ 校验 + 重新投影；Agent 工具提供 `update_recipe`/`update_process`/`reproject_graph` 等带确认的受限写；图谱可视/审核联动 | `src/cooking/agent/service.py`、`compiler/*`、`graph/*`、前端审核/编辑页 | P2 |
| Neo4j 同步与连接管理 | 旧 `import-graph` 按文件导入 + `/api/neo4j/switch` 接受明文密码并写回密钥、无任务状态；V2 路由从不传 sink 且状态假阳性 | 方案 A（推荐）：后台可选同步任务（projection→Neo4j）状态 `pending/syncing/imported/failed`、可重试/失败告警、API 显式触发与真实 connect 探测；方案 B：明确声明 Neo4j 为实验能力、默认离线、UI 不显示 configured 为已同步。密码只走服务端密钥文件，不提供前端切换 | `src/cooking/graph/{service,neo4j}.py`、`src/apps/api/main.py`、`docs`/前端设置页 | P1（做真实同步或明确降级） |
| 菜谱精细化独立阶段与草稿 | 旧 5001 服务仅 refined，独立 SSE；V2 编译必须一次走完 5 阶段且失败/待审处理弱 | 若要保留“先精细化再继续”：暴露 `POST /api/recipes/prepare-refined`（复用 `pipeline.prepare_refined_recipe`）并落 refined 草稿/审核区；否则把“精细化对比”作为编译结果视图即可 | `src/cooking/compiler/pipeline.py`（已有函数）、`main.py`、前端 | P2 |
| 历史任务/动态 | 旧 `simulationEventBus` + localStorage 驱动首页/执行中心；V2 无事件 sink | 后端任务事件/审计表 + 首页最近任务/动态；与审核、执行任务共用事件模型 | 新增 `src/cooking/core/events` 或表、`main.py`、前端首页 | P2 |
| 图谱检索/对比/溯源（如保留） | 旧直接 Cypher 查询 Neo4j，暴露 `/api/query` 任意 Cypher（高风险，无鉴权） | 基于 V2 投影做受控查询 API：search/find（食材/动作/工具/菜名）、chain（Recipe→steps→actions/states）、compare（两 recipe 投影差异）、trace；不向浏览器开放任意 Cypher；复杂查询走 ops CLI/管理员 | `src/cooking/graph/service.py`、`main.py`、前端流程查询页 | P2 |
| 知识导出 | 旧从 Neo4j 导出 HTML；V2 数据在 SQLite/投影，需重建生成模板 | 基于投影/资产生成独立 HTML（可选包含分层 SVG/步骤表），作为后台导出任务或同步 API | 新增 export 模块、`main.py` | P2 |
| 视频库（若业务需要） | 旧仅 localStorage 预览+模拟动作分析，没有真实解析；照搬无意义 | 若确需：仅保留“视频文件选择→转写/人工整理文本→走 V2 compile”极简入口；否则按 14 节淘汰 | 前端 + 可选文件上传 API | P3/决策 |
| 服务启动/依赖状态 | 旧多服务 + Vite 插件针对 5001/8003/Neo4j；V2 单服务无需照搬 | 提供 `GET /api/health/dependencies` 真实探测（LLM/Neo4j/资产库），根目录脚本或 README 启动命令；可选运维页面 | `main.py`、`scripts/` | P2 |

---

## 14. 建议淘汰的功能及理由（第四类）

| 旧功能/模块 | 旧实现文件 | 淘汰理由 |
| --- | --- | --- |
| 视频解析转菜谱 `/api/video/parse` | `CulinaryMaster/src/services/cookingProcessApi.ts::parseVideoToRecipe`（只抛错） | 旧项目从未实现，无算法/训练产物；不是“V2 缺失的能力” |
| 视频库模拟动作分析 | `services/simulation/videoSimulation.ts`、`Admin/VideoLibrary/index.tsx` | 纯本地模拟进度与固定置信度，不连接任何模型/服务，不构成真实业务能力；若保留仅可保留极简上传/关联入口 |
| 早期三服务 DAG/Instruct（5002/5003）+ 早期前端 | `cooking-process/backend/services/{dag,instruct}`、`cooking-process/frontend` | 非当前主链路（CulinaryMaster/8003 均不引用）；其 DAG/指令目标已被 8003 Auto_Recipe 与 V2 Standard Process+DeviceAdapter 覆盖；恢复会造成第二套架构/端口/前端维护负担 |
| 直接 Cypher 浏览器查询 `/api/query` | `20260707-cooking-v3/cooking/server.py` | 无鉴权、任意 Cypher 读写风险高；若需查询，改为 V2 受控查询 API 或管理员 ops CLI，不作为浏览器功能 |
| 允许前端提交密码切换 Neo4j `/api/neo4j/switch` | 同上 | 旧实现会把密码写入本机密钥文件且无鉴权，不适合作为 Web 功能；连接配置保留在服务端配置文件/运维 CLI |
| 独立 5001 菜谱精细化服务进程 | `cooking-process/backend/services/recipe` | V2 Compiler 内嵌 refine 阶段已覆盖（`shape/temperature/time/ingredient_task`）；保留第二后端只会增加启动/部署/密钥复杂度；旧逻辑作为行为基准（golden）参考即可 |
| 旧 `CulinaryMaster` `mock/pipeline` 4 案例规则问答 | `pages/CookingQA.tsx`、`src/mock/*` | 已被 V2 真实 Agent（LLM+7 工具）替代；V2 可保留样例数据做离线降级/演示，不保留“假装回答”的规则主路径 |
| 旧未接线页面 `Pages.tsx/PagesReal.tsx/IntelligentProcessing.tsx` | `CulinaryMaster/src/pages/*` | 当前 App/Area 未引用，属历史死页面；不应作为迁移依据 |
| 旧浏览器 localStorage 作为业务数据源 | `recipeStore/processStore/deviceStore/videoStore/executionTaskStore` | 不可跨用户/跨设备、无备份、易丢失；V2 已用 SQLite 资产库替代，这是升级而非缺陷；旧 localStorage 数据若存在仅做一次性导出参考（UNKNOWN） |

---

## 15. 后续功能恢复实施优先级

### P0（先恢复用户立刻能感知的“可用性闭环”）

1. **菜谱库治理**：`GET /api/recipes` 默认 HIT + `status=legacy|all` 过滤、分页/搜索；前端默认 HIT 分区，legacy 标注待整理并禁用工艺/执行；统计卡分离有效/历史。
2. **菜谱重编数据治理**：对 218 legacy（210 数字 raw + 6 自环 + 冲突/历史）按前份文档方案幂等重编；先 5 道常见 dish_ legacy，再批量；未重编保持隐藏。
3. **审核队列（端到端）**：pending_review 落库（review 表或 review 资产）+ API（list/detail/save/approve/resume）+ 前端审核页/菜谱库待审核入口；复用 `resume_from_review`；审批记录/操作者/时间留痕；失败队列同样落库查询。
4. **菜谱管理 CRUD**：编辑（改动→新 compile/新 revision、旧版本保留）、软删除/停用、分类/标签筛选（canonical.tags）、详情四层 Tab（Raw/Refined/Canonical/Process）+ 原/精细化对比；补 TXT/MD 解析与批量导入。
5. **修复“状态假阳性”**：`/api/health`、`/api/config/status` 的 neo4j 状态改为真实（未连接/未同步/pending），不再是配置即 REAL；legacy/STALE 错误口径修正为“历史资产未核验，需重新整理”。

### P1（恢复知识与执行主干）

6. **图谱分层可视化**：基于本地投影实现阶段→抽象步骤→步骤→动作/时间/依赖的 SVG/交互图（先离线投影，不等 Neo4j）；前端 GraphViewer 缩放/拖拽/下载；`/api/graph/find` 增加前端检索入口。
7. **图谱动态展开/按食材动作检索**：V2 `graph/projector` 增加节点层级关系字段或对投影做展开查询 API；前端支持点击节点展开下一层；可选 search/similar/trace/compare 受控 API。
8. **工艺文件库生命周期**：artifact 状态字段/表（draft/generated/published/archived）+ 接口 + 前端按设备浏览/搜索/发布/归档/删除；下载保留 JSON + 可读文本/Markdown 导出；执行中心限制只选 generated/published。
9. **执行中心本地任务**：SQLite 任务/日志表 + 状态机 API + 前端任务页；`requires_review` 必须勾选确认才能创建任务；步骤推进/取消/日志/历史快照（明确“本地模拟、不派发真机”）。
10. **设备库管理与配置化**：设备注册表落 `config/devices.toml`（加消费者）或 SQLite；CRUD/在线登记/能力校验/启停；`/api/devices` 动态读取；前端设备页从只读变管理页；适配器保持现有真实实现。
11. **Neo4j 同步落地或正式降级**：二选一落定——实现投影→Neo4j 后台同步任务（状态/重试/真实探测）并允许管理员触发；或明确移除同步宣称，UI 仅显示离线图谱。同时将 `graph.uri` 默认空/文档标注可选，避免“配置即已连接”。

### P2（知识增强/Agent 与管理完善）

12. **Agent 能力扩展**：会话历史持久化、dialog turn trace 落库；增加资产写工具（编辑 canonical/重新编译/重投影/触发审核）并带人工确认；若要图谱编辑，走资产 revision 而非直接 Cypher；按需恢复交互式表单/删除确认。
13. **知识库导出**：基于投影生成单菜/全部 HTML（含泳道图/步骤表/版本信息）。
14. **运维与可观测**：依赖健康探测（LLM 真实调用/Neo4j connect/DB），任务持久化/容量限制、资产清理/备份恢复工具、legacy artifact 浏览入口。
15. **历史任务/首页动态**：基于任务表与事件表恢复“最近任务/动态/统计”面板。

### P3（可选/后置）

16. **视频极简输入**（若确认业务需要）：上传视频→转写/人工文本→标准 compile；不恢复旧模拟分析。
17. 旧接口兼容层（仅当确认有外部系统仍按旧 `API说明.md` 调用时再做 `/api/r2c/*`、`/api/auto-recipe/*` 映射）。

---

## 16. 尚无法确定的事项（UNKNOWN）

1. **旧浏览器 localStorage 是否含有真实业务数据**（用户编辑/新增的菜谱、工艺文件状态/发布记录、执行任务/日志、设备登记、视频关联、审核草稿）：仓库中不可见，V2 未导入；需确认用户是否使用过这些本地功能及是否需要导出。
2. **旧 Neo4j 数据库实例现状**：当前 127.0.0.1:7687 未监听；旧图数据库是否已停止、数据位于何处、是否有 dump/备份、是否还有旧图谱查询/知识导出需求——UNKNOWN。V2 迁移报告也指出未找到可用 Neo4j dump。
3. **业务是否需要恢复视频链路**（上传/参考视频/转写）：旧从未实现真实解析，需产品确认是淘汰还是重建极简入口。
4. **图谱检索/对比/溯源/Cypher 查询/知识导出**的真实使用频率与外部依赖；若仅为内部技术演示可后置或淘汰部分。
5. **早期三服务 `cooking-process` 是否仍有独立使用/维护者**；从代码引用看已被取代，但需负责人确认后再彻底弃用。
6. **外部调用方兼容性**：旧 `API说明.md` 的接口是否被仓库外脚本/工具调用（V2 路径/响应均不同）；UNKNOWN。
7. **6 道自环 Pending 菜谱（宫保鸡丁、番茄炒鸡蛋、西红柿炒鸡蛋、酸辣土豆丝、青椒炒肉丝、联调验证鸡肉土豆炖菜20261028B）** 的处理方式：旧数据依赖自环（`Canonical dependency self-loop cannot be projected`），需人工修订或规则容忍；V2 是否接受人工修订后成为 HIT——待 GPT 决策。
8. **旧 `dish_端到端联调测试菜20261028土豆胡萝卜炖鸡` 等测试菜谱/旧冲突资产**是否可退役/隐藏：需确认保留策略。
9. **V2 真实浏览器端到端交互验证**：本次仅代码/SSR/contract 检查，未逐页手工点击；深水区交互（SSE 断开重连、上传、图谱渲染、Agent 多轮）需后续人工/自动化验收。
10. **旧 5001 精细化与 V2 refine 的逐道输出差异**：旧 5001 提示词/模型（通义/DeepSeek）与 V2 CDM/gateway 提示词是否完全等价，未做全量对照（旧 `prompt/` 与 V2 `config/prompts` 同源但需逐字节/golden 核对）；UNKNOWN。
11. **旧 `CulinaryMaster/src/pages/*` 历史死页面（Pages/PagesReal/IntelligentProcessing）是否曾用于生产**：代码未被引用，UNKNOWN。
12. **V2-10 迁移后的数据血缘缺陷现状**（gen 缺失/边异常/冲突副本）：本报告扫描见 assets 1618、edges 95、generations 1364，与迁移报告口径有变化（此前修复提交后）；需数据负责人确认最终口径与是否仍待修复；不作为功能状态判断依据。
13. **旧 `Auto_Recipe/data/device_execution` 为空而根 `菜谱执行函数整理` 有 30/17 道文件**：旧运行时实际生成的设备执行文件数量与来源需确认，V2 已按迁移 manifest 归档 1257 legacy artifact。

---

## 附录 A：核心功能证据速查（关键代码位置）

| 证据点 | 旧 | V2 |
| --- | --- | --- |
| 入口/导航 | `CulinaryMaster/src/App.tsx`, `src/areas/*`, `src/navigation/*` | `frontend/src/main.jsx`（`pages`/`userPages`/`adminPages`） |
| 服务启动/健康 | `CulinaryMaster/vite-local-services.cjs`; `server.py /api/health*` | `src/apps/api/main.py` `/api/health`, `/api/config/status` |
| 精细化 | `cooking-process/backend/services/recipe/app.py`; `CulinaryMaster/src/services/recipeRefinementService.ts`; `PagesPipeline.tsx` | `src/cooking/compiler/refine/*`; `pipeline.py::refine_recipe` |
| 编译流水线 | `Auto_Recipe/pipeline/{runner,stages}.py`; `cooking/auto_recipe_service.py` | `src/cooking/compiler/pipeline.py`; `compiler/stages/*` |
| 审核 | `auto_recipe_service.py` reviews 函数; `static/app.js` review handlers; `Auto_Recipe/review/*` | `compiler/review/*`（仅 payload）; `pipeline.resume_from_review` |
| 设备预览/适配 | `storage/{robot_function_mapper,midea_function_mapper}.py`; `function/btbu_robot_device.py`; `server.py` robot/device-preview | `src/cooking/devices/{btbu,midea,service}.py` |
| 执行任务 | `CulinaryMaster/src/pages/ProcessExecutionV2.tsx`; `services/executionTaskStore.ts`; `simulation/*` | `frontend/src/main.jsx` execution; `POST /api/recipes/{id}/execution`（无任务） |
| 菜谱库/管理 | `Admin/RecipeLibrary/index.tsx`; `services/recipeStore.ts`; `ProcessLibrary`; `DeviceLibrary`; `VideoLibrary` | `frontend/src/main.jsx` recipes/files/devices；`AssetStore` |
| 图谱模型/投影 | `cooking/graph_engine.py` (Neo4jStore) | `src/cooking/graph/{projector,service,neo4j}.py` |
| 图谱 API | `server.py` layered/dishes/expand/stats/query | `main.py` `/api/recipes/{id}/graph`, `/api/graph/find` |
| Agent | `cooking/agent_core.py`; `cooking/server.py /ws`; `cooking/prompt_engine.py`; `cooking/static/app.js` | `src/cooking/agent/service.py`; `src/apps/api/main.py /api/agent/*` |
| 数据/资产 | `data/cooking_data`; `Auto_Recipe/data/*`; localStorage stores | `var/graph-demo/registry.sqlite3`; `var/graph-demo/assets`; `src/cooking/infra/asset_store.py`; `registry/sqlite.py` |
| 迁移与审查 | — | `docs/audit/V2-10_MIGRATION_EXECUTION_REPORT.md`; `V2-10_DEEPSEEK_FINAL_REVIEW.md`; `scripts/migrate_legacy.py` |

## 附录 B：给 GPT 的拍板建议（按影响面排序）

1. **先做菜谱治理/审核闭环/legacy 重编三件事**：否则“AI 整理→人工把关→资产复用”链路在 V2 不成立；这是旧系统有、V2 缺的最关键业务安全阀。
2. **图谱按“先本地投影可视化、后可选 Neo4j 同步”推进**：不要让图谱页面依赖 Neo4j 在线；同时把 Neo4j 状态如实化（避免假阳性）。
3. **工艺文件库与执行任务按“V2 资产化 + SQLite 任务表”重建**，不照搬 localStorage 模拟；但保留旧的状态语义（generated/published/archived）与执行确认门禁，且全程标注“本地模拟、不派发真机”。
4. **Agent 扩展坚持“改资产+重投影”，不要恢复直接写 Neo4j**：与 V2 revision/血缘一致性一致，避免出现绕过校验的图数据。
5. **明确淘汰清单**（视频模拟分析、5002/5003 早期链路、任意 Cypher Web 查询、旧 5001 独立进程），避免把技术债带进 V2。
