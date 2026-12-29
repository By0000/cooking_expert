# Cook Code V2 前后端接口规范与技术交接文档

适用范围：前端应用开发、业务交互实现、API 集成、部署联调及功能验收。

本文规定现有后端接口的集成方式、数据契约、业务状态及前端展示要求，不涉及新增后端服务或接口层。配套文件 [OPENAPI_CURRENT.json](OPENAPI_CURRENT.json) 从当前 `apps.api.main:app.openapi()` 导出，可用于接口检索、客户端工具导入及类型生成。部分接口使用动态字典定义响应，OpenAPI 未完整声明其业务字段；相关集成应同时遵循本文的数据结构和状态约定。

文档结构：第 1 至 4 节说明系统架构、运行环境、模块职责及基础数据模型；第 5 至 11 节定义各业务模块的接口和调用流程；第 12 至 14 节规定异常处理、安全约束、联调验收及交接确认事项。当前 OpenAPI 包含 40 个 API 路径、45 个操作，另有 `/`、`/assets`、`/videos` 静态入口及 FastAPI 自动文档入口。

编制依据及验证范围：本文依据路由定义、服务实现、数据模型和现有前端调用编制，并完成 OpenAPI 导出与一致性核对。本次未执行生产环境写操作、真实模型调用或硬件联调。部署实例与本文技术基线的一致性须在环境联调阶段确认。

## 1. 系统概述与能力范围

系统业务流程为：原始菜谱输入 → 标准化与精细化 → 结构化图谱及 Canonical IR → Standard Process V1.2 → 设备执行参考文件。编译校验未通过的结果进入人工审核流程；设备适配结果根据警告和确认标记执行人工核对。

设备执行参考文件生成与硬件执行属于不同业务阶段。当前系统未提供设备指令派发、遥测采集及运行完成回调，执行任务仅支持 prepared、waiting_device、cancelled 三种状态。前端状态展示必须以服务端返回为依据，不得增加缺少后端支持的运行中、烹饪完成或定时自动推进状态。

后端采用 Python/FastAPI，前端采用 React/Vite。SQLite Registry 持久化资产索引、版本、血缘、审核、执行任务及标识编号，JSON Blob 存储资产正文。数据访问与持久化统一由后端服务负责；前端通过 HTTP API 获取业务数据，不直接访问数据库、服务端文件系统，也不将 localStorage 作为菜谱业务主数据源。

### 1.1 当前能力边界

| 能力 | 当前实际情况 |
|---|---|
| 菜谱新增/查询/编辑/筛选/软删除恢复 | 已有 API |
| JSON/TXT/Markdown 导入 | 浏览器读取文本或 JSON 后逐份提交编译作业；采用 JSON 请求体，不使用 multipart 上传 |
| 精细化、独立图谱文件、标准工艺保存 | 已实现；失败/待审核可只保留精细化快照 |
| 人工审核 | 已有持久化队列、编辑、批准、拒绝、恢复和历史 |
| 分层 SVG 与语义图谱 | 两套不同契约，见第 7 节 |
| 三设备执行参考 | BTBU机械臂、美的微蒸烤一体机、家庭明火炒菜机，均不真实下发 |
| 执行中心 | 后端持久化准备任务、警告确认和等待设备声明 |
| Agent | 后端具备接口及工具调用；当前主前端问答页仍为预留入口 |
| 视频库 | 两个静态示例视频 + 浏览器当前会话预览/关联；无后端视频 CRUD/上传 |
| 视频转菜谱/视频识别 | 仅预留入口，尚无业务 API |
| 配置修改/设备管理 CRUD/账号权限 | 尚无对应写 API；设置页只能看状态 |

## 2. 启动、连接与环境

### 2.1 本地开发

后端使用项目现有 Python 环境，推荐版本为 3.12，运行依赖以 pyproject.toml 为准。前端联调不涉及业务数据目录调整或历史数据重新迁移。

```powershell
cd D:\work\cook-code-v2
$env:PYTHONPATH = "$PWD\src"
# 若已存在 .venv，使用它；否则使用负责人提供的现有 Python 环境。
.\.venv\Scripts\python.exe -m uvicorn apps.api.main:app --host 127.0.0.1 --port 8003 --workers 1
```

启动前应确认 8003 端口占用情况及现有实例版本，运行中服务的停止或替换须按项目运维流程执行。隔离验收环境必须同时使用独立数据库、Blob 副本及独立端口；仅调整监听端口不能实现数据隔离。

```powershell
cd D:\work\cook-code-v2\frontend
npm ci
npm run dev
```

前端默认 5173。`frontend/vite.config.js` 目前只代理 `/api` 到 `http://127.0.0.1:8003`，API 调用用相对路径 `/api/...`。

`/videos` 当前未配置 Vite 代理。开发环境中的两个示例视频由 frontend/public/videos 提供，可通过 5173 同源访问。前端迁移至独立工程时，应同步配置静态资源或 `/videos` 后端代理。`/assets` 的代理规则须区分前端构建资源与后端服务路径，避免资源路由冲突。

开发文档：`http://127.0.0.1:8003/docs`、`/redoc`、`/openapi.json`。应核对现场 OpenAPI 与附带文件是否同一版本。

### 2.2 构建与同源运行

`npm run build` 输出 frontend/dist。后端 `/` 返回该 index.html，`/assets` 提供 dist/assets，`/videos` 提供 frontend/public/videos。正式构建可由后端一个端口提供页面和 API，无需单独 Node 运行服务。

当前页面采用 `#graph`、`#process` 等 Hash 路由。后端未配置通用 SPA 路径回退；若迁移至 History 路由，必须同步设计反向代理及页面回退规则。现有 `/recipes/:id` 等非 API 路径不具备自动返回前端入口文件的保证。

Docker 端口映射配置为宿主 18200 → 容器 8003，详见 deploy/README.md 及 V2-23 交付报告。最近一次部署记录状态为 BLOCKED，服务器环境尚未完成上线验收；正式联调地址和可用性应由项目负责人确认。

### 2.3 Base URL、CORS 和密钥

- 现有 frontend/src/api.js 使用相对路径调用 fetch，未读取 VITE_API_BASE_URL。独立前端工程应集中定义 API_BASE，并统一应用于 REST、SSE、下载和媒体资源地址。
- 当前 CORS 配置允许 `*` origin/method/header，未启用 credentials=true；系统尚无登录、Bearer Token 或 Cookie 会话鉴权协议。客户端应遵循现有认证契约，不自行添加无服务端支持的认证机制；模型密钥仅允许在后端配置和使用。
- secrets.toml 只由后端读，或用 COOKING_SECRETS_FILE 指定路径；config/*.toml 是后端配置。项目不会自动加载 .env；Vite 自身 env 行为不能替代后端配置。
- GET health 中 llm=REAL、llm_configured=true 代表配置完整性，不证明模型网络请求成功。Neo4j configured 也不等于同步成功。
- 单进程、单 worker；`/api/jobs` 的任务状态和 SSE 事件在内存中，不支持多实例轮询或重启续传。

## 3. 功能模块与页面映射

| 后端模块/源码 | 职责 | 前端主要显示 |
|---|---|---|
| src/apps/api/main.py | 全部公开 HTTP 路由、输入模型、SSE | api.js；所有页面 |
| cooking/recipes/service.py | 列表、详情、元数据、编译保存入口 | recipes.jsx、entry.jsx |
| cooking/compiler/pipeline.py | 标准化/精细化/结构化/校验、待审核结果 | 上传三步进度、四层详情 |
| cooking/recipes/refined_store.py | 先行保存精细化快照 | refined 下载、失败后保留结果 |
| cooking/reviews/service.py | 审核状态机及恢复幂等 | reviews.jsx |
| cooking/infra/asset_store.py、registry/ | 资产版本、缓存、新旧身份、血缘 | 版本列表、四层、HIT 提示 |
| cooking/graph/store.py、legacy_source.py、layered_svg.py | 独立图谱文件、历史读取、分层 SVG | pipeline-pages.jsx、layered.jsx |
| cooking/graph/projector.py、service.py | 语义节点/关系与本地投影查询 | graph.jsx、食材/动作/工具检索 |
| cooking/process/service.py | Standard Process V1.2、LLM 填充/降级 | ProcessTree、StepLayers |
| cooking/devices/service.py、btbu.py、midea.py、openfire.py | 三设备纯适配、执行资产复用 | process.jsx、执行文件库 |
| cooking/devices/identity.py、registry/ | BTBU机械臂 静态/动态标签 | BTBU机械臂 tag 原文与下载 |
| cooking/execution/tasks.py | 准备任务、警告确认、等待设备/取消 | execution.jsx |
| cooking/agent/service.py、llm/gateway.py | Agent 工具编排、模型访问 | 后续问答页、工具调用进度 |

前端页面入口以 main.jsx 的 pages 为准，共 14 个 key：

| key | 页面/文件 | 数据与交互 |
|---|---|---|
| home | legacy-pages.jsx / LegacyHome | 菜谱、设备、health/config、最近客户端任务摘要 |
| replica | replica.jsx | 固定 53 道、四层内容和静态/本地视频；视频识别未开放 |
| graph | pipeline-pages.jsx / RecipeToGraph | valid 选择器；先 generate，再 layered |
| process | pipeline-pages.jsx / RecipeToProcess | 标准工艺、三设备执行参考与下载 |
| execution | execution.jsx | 持久化执行任务、工艺版本、警告确认 |
| agent | legacy-pages.jsx / InterfacePlaceholder | 当前主入口占位；后端 Agent 可由新前端接入 |
| compile | main.jsx、entry.jsx | 新建/上传/SSE、批量导入 |
| recipes | recipes.jsx | 管理库、四层、编辑、元数据、回收站、历史 |
| reviews | reviews.jsx | pending/resolved/rejected/resume_failed/completed |
| files | legacy-pages.jsx / ProcessLibrary | 仅 process 资产 |
| execution-files | legacy-pages.jsx / ExecutionFileLibrary | 设备执行 artifact，排除图谱资产 |
| devices | legacy-pages.jsx / DeviceLibrary | 能力展示，非在线硬件监控 |
| videos | legacy-pages.jsx / VideoLibrary | 本地会话视频预览，未实现服务端持久化 |
| settings | main.jsx | 只读配置状态，无保存密钥 API |

现有可复用组件及展示适配逻辑位于 components.jsx、process.jsx、graph.jsx、layered.jsx、recipe-diff.jsx、presentation.js。前端重构可调整视觉和组件组织，但必须保持数据语义、状态转换及接口能力边界一致。

## 4. 全局数据与状态规则

### 4.1 标识符与版本模型

| ID | 示例 | 用途 |
|---|---|---|
| recipe_id | dish_冬笋炒肉丝 | 菜谱业务身份，不能仅凭菜名替换 |
| asset_id | recipe:dish_冬笋炒肉丝、process:...、artifact:...:btbu_robot | 某种资产身份 |
| revision | 1、2 | 该资产的版本；recipe/process/graph 各自计数 |
| job_id | 不透明随机字符串 | 内存编译/Agent 作业，不是执行任务 |
| review_id | rv_... | 持久化人工审核 |
| task_id | 不透明字符串 | 持久化执行准备任务 |

包含中文、冒号或斜杠的路径参数应使用 encodeURIComponent 编码。资产访问优先使用接口返回的 url，独立部署时统一解析相对 API_BASE 的地址。blob_path 为服务端内部存储路径，不得用于构造客户端资源地址。

### 4.2 状态分类与展示语义

- asset_state：valid / legacy / deleted，资产生命周期。
- freshness：current / stale / unverified，派生工艺新鲜度。
- status=HIT/MISS/STALE：生成或复用请求结果，不是菜谱永久状态。
- 编译 job 外层 status：queued/running/complete/failed；complete 的 result.status 仍可能 failed、pending_review、duplicate_conflict，必须检查内层。
- 审核 status：pending_review/resolved/rejected/resume_failed/completed；批准 resolved 不等于已保存完成。
- 执行任务 status：prepared/waiting_device/cancelled；waiting_device 只是声明等待接入。
- 家庭明火炒菜机 的 validation.status=PARTIALLY_ADAPTED 表示部分适配，前端应展示人工核对要求，不得标记为可执行或已派发。

### 4.3 三种菜谱列表口径

GET recipes 返回符合查询条件的主菜谱数组，范围不限于固定 53 道目录，默认排除已删除记录。当前不提供服务端分页，界面统计应根据实际响应计算。

- 复刻目录：catalogRecipes，仅 config/scope_53.json 中固定 53 道，保留目录内 Legacy。
- 用户工作区：workspaceRecipes，只列 asset_state=valid 且未删除，包含名单外新上传有效菜谱。
- 管理库：managedRecipes，目录 53 道 + 新上传 valid + 新有效菜谱的回收站入口，不混入名单外 Legacy 历史归档。

frontend/src/catalog.js 中的三种过滤器分别对应不同业务范围。新增有效菜谱应纳入工作区和管理库，历史 Legacy 不得进入生成任务选择器。服务端查询条件负责基础筛选，前端依据页面用途进一步约束展示范围。

## 5. 菜谱 API 与典型响应

### 5.1 路由清单

以下路径统一以 `/api` 为前缀。

| 方法 | 路径 | 输入/返回及注意点 |
|---|---|---|
| GET | /recipes | q/category/tag/asset_state/freshness/include_deleted；返回数组 |
| GET | /recipes/{rid} | 详情含 layers/metadata/editable/reviews |
| POST | /recipes | 同步编译，RecipeInput；成功通常 200，冲突 409；推荐长任务用 /jobs |
| PATCH | /recipes/{rid} | `{category?,tags?}`，至少一项；分类≤100字符，标签≤30项、单项≤100 |
| POST | /recipes/{rid}/soft-delete | `{reason?:string}`，逻辑删除，非删资产 |
| POST | /recipes/{rid}/restore | 无 body 必填，恢复 metadata |
| POST | /recipes/{rid}/raw | RecipeInput，202；Raw 编辑并重新编译，保持 Recipe ID |
| POST | /recipes/{rid}/refined | `{refined:{name?,ingredients?,steps?}}`，202；恢复结构化阶段 |
| GET | /recipes/{rid}/refined | 最新独立精细化快照；无快照 404，可能详情 refined 非空但该接口 404 |
| POST | /recipes/{rid}/refine | RecipeInput，可 `{}` 复用原 Raw，202；继续完整后续链路，不只生成细化文本 |
| GET | /recipes/{rid}/assets | `{versions:[...]}`，全部历史层/版本 |
| GET | /assets/{kind}/{asset_id}?revision=N | kind=recipe/process/artifact；返回包装后的资产正文，省略版本读最新 |

查询示例：`GET /api/recipes?q=肉&asset_state=valid&freshness=current`。回收站查询应同时设置 `include_deleted=true&asset_state=deleted`；仅设置 asset_state=deleted 时，记录仍受默认删除过滤条件限制。category/tag 使用精确匹配，q 对 ID 和菜名执行不区分大小写的包含匹配。当前不支持排序及分页参数，前端分页属于客户端展示逻辑。

### 5.2 列表与详情关键字段

列表元素示意（仅说明结构，不代表固定数据）：

```json
{
  "recipe_id":"dish_示例菜", "name":"示例菜", "status":"HIT", "reason":"...",
  "category":"家常菜", "tags":["快手"], "canonical_tags":[{"dimension":"菜系","value":"家常菜"}],
  "deleted":false, "deleted_at":null, "updated_at":"ISO8601",
  "asset_state":"valid", "freshness":"current", "revision":2,
  "layers":{"raw":true,"refined":true,"canonical":true,"process":true}, "url":"/api/recipes/..."
}
```

列表与详情的 layers 字段类型不同：列表为各层可用性布尔值，详情为对应层的完整内容。`latest_revision` 表示 recipe 资产版本。详情还包含 refined_snapshot（revision/created_at 或 null）、available_layers、editable.raw/refined、metadata（category/tags/deleted/deleted_at/updated_at）及 reviews（未完成审核的 ID/status）。

四层内容类型分别为：Raw 字符串或 JSON 对象；Refined 精细化对象，可包含 `_refine_report` 等历史字段；Canonical 标准 IR；Process V1.2 工艺树。内容为 null 时应展示“未保存”，不得在前端生成替代数据。编译器 tags 与人工维护的 metadata.tags 应区分展示，元数据 PATCH 不修改 Canonical tags。

独立精细化接口返回 `{recipe_id,revision,refined,provenance,source_hash,created_at}`。该快照在后续结构化及持久化步骤之前保存，因此 failed/pending_review 状态下仍可能可读，而正式 recipe 资产尚未建立。快照保存成功仅代表精细化阶段完成，不代表完整编译成功。

资产版本元素含 kind、asset_id、revision、content_hash、semantic_fingerprint、status、category、natural_keys、provenance、url。provenance 含 generator_id/version、inputs、metadata。下载读取返回：

```json
{"asset_id":"artifact:...","revision":1,"payload":{}}
```

资产读取响应的 payload 类型由资产类别决定：设备资产包含设备信封，其 payload 内为设备正文；独立图谱资产的 payload 直接为图谱对象。客户端应按类别解析，不应采用固定层数的通用解包逻辑。

### 5.3 上传输入与冲突

RecipeInput 字段包括 raw_content（对象或文本）、input_type（structured_json/text/markdown，默认 structured_json）、source_name（最多 200 字符，用于来源展示）、target_recipe_id（新建时通常省略）、edit_layer（raw/refined）及 refined（对象）。file_path 仅接受空字符串，不支持通过客户端指定服务端磁盘路径。

```json
{
  "raw_content":{"name":"示例菜","ingredients":["青椒150克","猪肉200克"],"steps":["切配","翻炒至熟","装盘"]},
  "input_type":"structured_json","source_name":"午餐.json"
}
```

TXT/MD 导入时 raw_content 为字符串，input_type 分别为 text/markdown。每份业务内容的服务端校验上限为 2 MiB，现有前端文件校验使用相同上限。source_name 仅为显示字段，不具备内容哈希或来源证明语义；source_hash 和 provenance 由后端生成和维护。

成功常见结果：`{status:"MISS"|"HIT",recipe_id,revision,process_revision,url,reason,refined_revision?}`。pending_review 返回 review_id/issues/stage；duplicate_conflict 返回已有 recipe_id/existing_revision/message。

当前 valid 菜谱的同名同内容请求可返回 HIT，同名不同内容请求被拒绝；历史 Legacy 不参与按名称查重。固定目录内六道 Legacy 支持通过同名上传追加 valid 版本，并保留旧 r1；名单外 Legacy 发生同 ID 冲突时仍拒绝写入。前端应提供编辑已有菜谱或调整输入的处理路径，不得自动改写 ID 或追加名称后缀规避冲突策略。

## 6. 异步编译作业与 SSE 集成

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | /api/jobs | RecipeInput → 202 `{job_id,status:"queued"}` |
| GET | /api/jobs/{jid} | `{status,result? 或 error?}`，不带 events |
| GET | /api/jobs/{jid}/events | text/event-stream，编译与 Agent 共用 |

标准调用流程为：提交期间禁止重复请求 → POST jobs → 通过 EventSource 订阅 → 收到 complete 后检查 result.status。HIT/MISS 应触发列表与详情刷新；pending_review 应提供审核入口；冲突应展示已有记录；failed 应展示失败原因及可用快照入口。

事件名和 data：

```text
event: start
data: {"event":"start"}

event: progress
data: {"event":"progress","stage":"structure","progress":0.8}

event: refined_saved
data: {"event":"refined_saved","recipe_id":"dish_示例菜","refined_revision":1}

event: complete
data: {"event":"complete","result":{"status":"MISS","recipe_id":"dish_示例菜","revision":1}}

event: error
data: {"event":"error","message":"任务处理异常，请重试"}
```

stage 包括 adapt/standardize/refine/structure/validate/finalize/process。三步展示映射定义于 presentation.js：adapt/standardize/refine 及 refined_saved 对应精细化，structure/validate/finalize 对应图谱生成，process 对应标准工艺生成。progress 表示阶段进度，可能多次达到 1.0，不构成持久化成功确认；保存状态应依据完成结果及后续查询判定。

```javascript
const API_BASE = ''; // REST 与 SSE 共用部署环境的服务地址。
const created = await fetch(`${API_BASE}/api/jobs`, {
  method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(input)
});
if (!created.ok) throw new Error(`提交失败 ${created.status}`);
const {job_id} = await created.json();
const events = new EventSource(`${API_BASE}/api/jobs/${encodeURIComponent(job_id)}/events`);
events.addEventListener('progress', e => renderProgress(JSON.parse(e.data)));
events.addEventListener('refined_saved', e => showSnapshot(JSON.parse(e.data)));
events.addEventListener('complete', e => {
  events.close();
  const result = JSON.parse(e.data).result;
  handleBusinessResult(result); // 按业务状态处理结果，独立于传输层成功状态。
});
events.addEventListener('error', e => {
  events.close();
  // 服务端 error 事件包含 data；传输中断事件通常不包含 data。
  showError(e.data ? JSON.parse(e.data).message : '连接中断，请查询作业和菜谱结果，避免重复提交');
});
```

需处理组件卸载关闭 EventSource、请求超时和错误 JSON。现有 runJob 等待上限 660 秒，后端 recipe_timeout_seconds 当前 600、max_concurrency 当前 2；以运行配置为准。批量导入当前是前端顺序逐文件调用 jobs，无单独批量任务 API。

作业生命周期限制：当前未提供 cancel-job API，AbortController 或关闭 SSE 仅终止客户端等待，已启动任务仍可能继续执行。事件流未实现 event id/Last-Event-ID 去重协议，重连可能重新发送历史事件；客户端不得因连接中断自动重新提交 POST。进程重启后 job_id 可能返回 404，已持久化的菜谱、审核和快照仍可能存在。反向代理应为 SSE 禁用响应缓冲并配置合理的读取超时；网络异常后应优先查询作业及持久化记录，防止重复模型调用。

## 7. 图谱接口与数据契约

| 方法/路径 | 返回/行为 | 适用页面 |
|---|---|---|
| POST /recipes/{rid}/graph/generate | HIT/MISS/LEGACY，幂等补独立文件 | “生成流程图”按钮第一步 |
| GET /recipes/{rid}/graph/layered | `{svg,recipe_id,name,source,source_path,warnings,profile,tolerances,graph_asset}` | 分层展示，第二步 |
| GET /recipes/{rid}/graph.json | 纯旧版 JSON、带下载 Content-Disposition | 图谱原文下载 |
| GET /recipes/{rid}/graph | 语义投影，可能已展开或生成包装 | 关系网络/知识查询 |
| POST /recipes/{rid}/graph/project | `{status,projection,projection_ref}` | 明确请求语义投影，不是独立文件补建 |
| GET /graph/find?label=Ingredient&name=冬笋 | `{label,name,recipes:[recipe_id...]}` | 按食材/动作/工具搜索 |

graph/generate 的业务行为为：valid 菜谱缺少文件时返回 MISS、created=true；已有文件时返回 HIT、created=false；Legacy 返回 HTTP 200、status=LEGACY，不生成新文件。MISS 可附 validation_profile=historical、strict_errors、tolerances、warnings，历史兼容诊断不应按接口调用失败处理。新编译执行严格校验，存量补建使用历史兼容校验；前端不得隐式修改历史 JSON。

layered.graph_asset 为 `{asset_id,revision}` 或 null。source=legacy 对应历史图谱；compiled 来源但无独立文件时对应临时导出。独立文件是否已保存应以 graph_asset 为依据，不能仅根据 source=compiled 判定。

旧版 JSON 顶层字段包括 dish（dish_id/name）、ingredients、tags、phases、abstracts、steps，可包含 device_type。steps 为分组字典，例如 `dish_示例菜_ph1_ab0:[...]`。step_id 仅在所属 abstract 内唯一，节点标识应包含分组上下文。步骤字段包括 name/actions/times/depends_on/input_state/output_state，跨抽象依赖仅能依据明确的服务端字段展示。L0–L4 布局须使用真实层级数据，缺少可靠层级时采用通用关系图。

语义投影为 `{recipe_id,schema_version,source_assets,nodes,relationships,operation,stale?,sync_status?}`。节点 `{label,key,properties}`；关系 `{type,from:[label,key],to:[label,key],properties}`；节点身份必须同时用 label+key，关系角色属性保留。标签包含 Recipe/Hyperedge/Ingredient/Action/Tool/State/StandardFunction。

GET graph 在已有投影时返回上述 document；缺失时调用 project_recipe，返回 `{status:"pending",projection,projection_ref}` 并持久化本地投影。Legacy 可返回 `{status:"legacy",nodes:[],relationships:[],legacy_assets,...}`。前端可通过 `data.projection ?? data` 适配响应形态。该 GET 可能产生投影写入，需要严格只读的展示场景应优先使用 layered/graph.json。

find 支持 Ingredient/Action/Tool/StandardFunction，执行精确匹配，其中 StandardFunction 按 key 查询。检索范围限于已建立、非 stale 且未标记删除操作的投影；空结果仅表示当前可检索投影中无匹配项，不代表原始菜谱不存在该食材。当前不支持任意 Cypher、Neo4j 动态展开或层级节点按需加载。

SVG 渲染应限定为可信后端生成内容。使用 dangerouslySetInnerHTML 时，须评估脚本及外链风险、CSP 和内容净化措施；用户上传的任意 SVG 不得直接注入页面。原始 JSON 与调用文本应通过具有转义能力的文本组件展示。

## 8. 标准工艺与三设备文件

### 8.1 标准工艺

GET `/recipes/{rid}/process` 返回顶层工艺对象及 metadata，不使用 `{process:...}` 包装；资产缺失时返回 404。顶层字段为 schema_version=V1.2、dish_id、recipe_name、source_graph_ref、tags、ingredients、root_function。

root_function 通过 children 构成递归结构，kind 为 root/stage/abstract/leaf。叶节点包含 function_id/name/params（step_id/actions/times/depends_on）、inputs/outputs/constraints 等字段。ProcessTree 对应树视图，StepLayers 对应阶段、抽象步骤、具体步骤及动作、时间、依赖和输入输出状态。params.step_id 仅具有局部标识语义。

metadata.generation_mode 可为 llm/deterministic/deterministic_fallback，llm 字段可包含 provider/model 或 error。deterministic_fallback 表示模型填充失败后保留确定性骨架，前端不得标记为模型填充成功。工艺生成元数据不反映设备在线状态或硬件执行能力。

POST `/recipes/{rid}/process` 用于获取或生成有效工艺，返回 `{status:"HIT"|"MISS"|"legacy"|"missing",recipe_id,process?,url?,message?}`。该操作可能调用 LLM 并写入新版本，不应作为详情组件初始化时的默认查询。HTTP 200、status=legacy 表示业务前置条件未满足，应展示重新上传同名菜谱或选择有效菜谱的操作说明。

### 8.2 设备发现与生成

GET `/devices` 返回 `{devices:{[device_id]:descriptor},dispatch_available:false}`，其中 devices 为按 device_id 索引的对象。

| device_id | adapter | 查看器/正文 |
|---|---|---|
| btbu_robot | btbu | 机械臂 calls + audit + tag |
| midea_steam_roast | midea | cooking_workflow |
| openfire_household | openfire | 明火 bindings/conditions/calibration/validation 工作流 |

设备展示名称取 descriptor.name，查看器按 adapter 精确分派；未知适配器应保留未识别状态，不得归入默认设备类型。工艺查询选项仅显示设备名称，结果标题使用“菜名 · vN”，不追加设备类型后缀。

POST `/recipes/{rid}/execution` 接受 `{device_id,device_spec?:object}`。device_spec 尚未定义前端动态表单契约，相关参数必须经前后端确认后使用；参数变化将影响生成缓存键。

```json
{
  "status":"MISS","recipe_id":"dish_示例菜","device_id":"btbu_robot",
  "artifact":{"recipe_id":"dish_示例菜","device_id":"btbu_robot","schema_name":"btbu-execution","schema_version":"1.1","payload":{}},
  "asset_id":"artifact:dish_示例菜:btbu_robot","artifact_revision":1,
  "requires_review":true,"dispatched":false,"reason":"...","url":"/api/assets/artifact/..."
}
```

生成前置条件为有效主菜谱及与当前资产匹配的持久化工艺。工艺缺失或 stale 通常返回 409，设备适配 ValueError 返回 400。BTBU机械臂 禁止为已删除菜谱生成文件；其他准入条件以服务端业务结果为准。前端选择器应预先排除已删除及 Legacy 菜谱。

- BTBU机械臂：正文 `{tag,execution:{dish_id,name,device_type:"btbu",calls:[],warnings:[]},audit:{dish_id,changes,skipped,warnings,verdict,anomalies}}`。generator 2.1/schema 1.1；calls 原文与中文说明并列，audit 不可丢失。tag 静态 001–053 + 新有效主菜谱本地动态 054–999，后端分配，前端不能生成/指定/回收，耗尽需展示真实错误。
- 美的微蒸烤一体机：正文 `{recipe_name,device_type:"midea",schema_version:"1.0",cooking_workflow,warnings}`；每步 step_id/action/executor/instruction/parameters/requires_confirmation/preconditions/completion_condition/source...。parameters 可含 mode/temperature_c/duration_seconds/note，缺失显示未记录。
- 家庭明火炒菜机：device_type=openfire/schema 1.0；material_bindings/equipment_bindings/state_definitions/cooking_workflow/conditions/calibration_profiles/realization_mappings/warnings/validation。每步有 function_ref/equipment_refs/inputs/outputs/parameters/control/observations/depends_on/source...。validation.status 当前 PARTIALLY_ADAPTED，requires_confirmation=true、device_calls=[]，不可直接下发；不含 tag。

美的微蒸烤一体机/家庭明火炒菜机 不展示机械臂标签。温度、时长或模式缺失时应显示“未记录”，不得填充推测值。警告中的 `[E01]` 等步骤编号及原文必须保留。查看器内临时勾选仅为客户端核对状态；持久化任务确认必须调用 acknowledge。

文件库分类规则：标准工艺仅 kind=process；执行文件为 valid artifact 且有 device_id 或 category=execution；独立图谱为 artifact/category=structured_graph，无 device_id。Legacy 历史执行归档不等于有效可派发指令。

## 9. 执行准备任务接口与状态转换

| 方法/路径 | 输入/行为 |
|---|---|
| GET /execution-tasks | 任务数组，created_at 倒序，无分页 |
| POST /execution-tasks | `{recipe_id,device_id,process_asset_id?,process_revision?:正整数}` → prepared |
| GET /execution-tasks/{tid} | 任务、事件、警告和资产版本 |
| POST /execution-tasks/{tid}/artifact | `{generate:true}` 或 `{artifact_asset_id,artifact_revision?}` |
| POST /execution-tasks/{tid}/acknowledge | 确认后端警告，无 body 必填 |
| POST /execution-tasks/{tid}/wait-for-device | 已绑定有效文件、需核对时已 acknowledge；进入 waiting_device |
| POST /execution-tasks/{tid}/cancel | 持久化 cancelled，非向硬件发送停机 |

任务响应包含 task_id/recipe_id/device_id/process_asset_id/process_revision/artifact_asset_id/artifact_revision/status、requires_review、warnings_acknowledged、events、warnings、artifact_ref、dispatch_available=false、device_connected=false。部分持久化标志字段以 0/1 返回，客户端应在展示层统一转换为布尔值。

artifact_ref 为 `{asset_id,revision,status}` 或 null。events 元素包含 event_id/task_id/event_type/payload/created_at，payload 已由服务端解析为对象，无需再次执行 JSON.parse。审核历史使用 detail 和可选 snapshot，客户端应分别定义两类事件的数据模型。

标准流程为：选择 valid 菜谱及设备 → 选择 process 版本 → 创建任务 → 关联或生成执行文件 → 展示警告 → acknowledge → wait-for-device。更换执行文件后确认状态将被清除，须重新核对。仅 prepared 状态允许变更文件；waiting_device/cancelled 不支持恢复至 prepared，应创建新任务。部分确认及等待操作具有幂等性，状态展示仍以最新服务端响应为准。

新上传 valid 菜谱可建任务，不限固定 53 道；不存在/不合范围 403，设备未登记 422，版本与工艺不匹配/未确认/状态冲突通常 409。没有 progress SSE、真实运行进度、开始烹饪、结束烹饪、遥测接口。

## 10. 人工审核完整状态机

| 方法/路径 | 输入/返回 |
|---|---|
| GET /reviews?status=pending_review&limit=100 | `{reviews,counts}`；status 可 all/pending_review/resolved/completed/rejected/resume_failed；limit 限定 1–500 |
| GET /reviews/{id} | refined recipe、structured、issues、raw_content、provenance、resolution 等 |
| GET /reviews/{id}/history?include_snapshot=false | `{review_id,events}`，可带 snapshot |
| POST /reviews/{id}/save | `{structured:object,note?:string}`，仍 pending_review |
| POST /reviews/{id}/approve | `{structured?:object,note?:string}`，变 resolved |
| POST /reviews/{id}/reject | `{note?:string}`，变 rejected |
| POST /reviews/{id}/resume | 无必填请求体；批准后恢复编译并持久化生成结果 |

structured 为 structure 阶段对象，包含 tags/phases/abstracts/steps 等字段，区别于完整 recipe 详情及原始步骤字符串数组。编辑器应以审核详情中的 structured 为初始数据，仅修改允许编辑的字段并保留其余结构。issues 包含 stage/severity/message/context 等诊断信息；客户端不得通过自动删除依赖关系规避校验。

```text
pending_review --save--> pending_review
pending_review --approve--> resolved --resume成功--> completed
pending_review/resume_failed --reject--> rejected
resolved/resume_failed --resume重新校验不通过--> pending_review
resolved/resume_failed --resume异常--> resume_failed --resume--> 可重试
```

completed 状态重复调用 resume 将返回已有结果，不新增 revision；rejected 状态暂无直接重开接口。恢复成功时 HTTP 200 响应的 status="ok"，decision_status="MISS"/"HIT"，并包含 recipe_id/revision/process_revision/review_id/url。客户端须单独处理该成功结构，完成后跳转 recipe_id 详情并刷新列表、四层内容及版本信息。

恢复异常可能返回 409/500，同时审核状态已持久化为 resume_failed，因此异常后应重新查询详情及历史。批准仅表示进入 resolved 状态，不能据此显示审核完成或资产保存成功。后端提供事务幂等保障，前端仍须实施提交互斥及受控重试。

## 11. Agent 接入

| 方法/路径 | 说明 |
|---|---|
| GET /agent/health | available/mode/llm_configured/tools |
| GET /agent/tools | name/description 数组，不是工具 JSON schema 表单接口 |
| POST /agent/chat | `{message:string}`，1–4000 字符，同步 |
| POST /agent/jobs | 相同 body，202 后复用 jobs/{id}/events |

Agent job 事件主要包括 `tool`（stage/message）、complete 和 error，不能仅监听 progress。stage 可为 plan/tool_start/tool_result，tool_result.message 可能为 JSON 字符串。工具输出应作为业务数据处理，不得作为可执行指令或未经安全处理的 HTML 渲染。

llm 模式响应可含 status/message/model_reply/trace/result；demo_rules 模式含 mode/message/intent/tool/result/tools，结构不完全一致，应显式适配。业务状态可为 complete/requires_review/pending_review/error/timeout/limit，HTTP 成功不保证工具成功。

后端工具包括 list_recipes/compile_recipe/get_process/list_devices/build_execution/query_graph/get_assets。Agent 工具调用可能创建编译、工艺或执行参考资产，因此聊天请求具有潜在写入行为。当前智能问答主页面为预留入口；新前端接入时应明确展示工具调用及资产生成结果。Agent 不提供真实设备派发能力。

## 12. 错误、下载与安全注意事项

当前接口未采用统一的 `{code,data,message}` 响应封装，客户端应按各接口契约解析，不得假定所有响应均包含 data 字段。

- 普通 FastAPI 错误：`{"detail":"说明"}`。
- 业务结构错误：`{"detail":{"code?或status?,"message":"说明","errors?":[]}}`。
- 请求模型校验：422 detail 数组（loc/msg/type），应逐项归纳。
- 同步菜谱冲突 409；异步 complete.result.status=duplicate_conflict 可以是作业正常结束。
- 设备适配错误通常返回 400，审核或业务冲突通常为 409，任务范围限制为 403，未知设备可能为 422，并发限制为 429，服务异常为 500。未统一包装的 service ValueError 可能表现为 500；客户端须兼容非 JSON 错误响应。

客户端应根据 Content-Type 解析 JSON 或文本，保留 HTTP status 和业务 detail，并在展示层统一转换为中文提示。现有 api.js 直接调用 response.json，独立客户端应补充代理超时及 HTML 错误页的容错逻辑。日志不得包含密钥；内部路径和 provenance 仅按业务需要展示，不作为公开下载地址。

下载处理：graph.json 返回纯文档，可直接读取为 Blob；process/refined/asset API 返回 JSON，可通过 Blob 和 URL.createObjectURL 实现下载，并在使用结束后释放对象 URL。跨域读取 Content-Disposition 需要代理支持或后端显式暴露响应头；当前 CORS 未配置 expose_headers。历史版本下载必须传入 revision，以确保读取指定版本。

当前未提供身份认证、租户隔离及服务端视频上传限流等生产网关能力。公网部署前须确认访问控制和安全边界；客户端菜单分区及管理按钮不构成服务端权限控制。

## 13. 联调步骤与验收清单

1. 环境一致性：确认运行实例加载当前代码，API_BASE、/api 代理及 EventSource 指向同一后端。通过 /docs 核对路由，不能仅依赖 health version；当前 app.version 仍为 2.9.0。
2. 基础查询：调用 health/config/devices/recipes，验证 valid、Legacy、内容缺失及已删除状态的展示，确认新增有效菜谱不受固定目录过滤限制。
3. 只读资产：分别抽查 valid 与 Legacy 菜谱的详情、四层内容、图谱/SVG、工艺缺失提示、历史版本及下载功能。
4. 编译作业：在隔离库中创建测试菜谱，验证 POST jobs、SSE 订阅及三份文件查询，覆盖 pending_review、失败、重复输入 HIT 和同名冲突。
5. 编辑与导入：确认 Raw/Refined 编辑保持 Recipe ID，并独立追加版本；历史版本仍可下载。批量导入须逐文件展示排队、阶段进度及成功、审核、冲突、失败结果。
6. 审核流程：验证 save → approve → resume → 详情跳转；校验失败返回 pending_review，异常进入可重试的 resume_failed，completed 重复恢复不新增版本。
7. 设备展示：确认三设备查看器准确分派，缺失参数不填充推测值，BTBU机械臂 标签取自后端，家庭明火炒菜机 保留部分适配及未下发提示。
8. 执行任务：验证版本关联、核对、等待和取消流程；更换文件后确认状态清除，新增有效菜谱具备相应任务入口。
9. 生命周期与请求清理：验证软删除默认隐藏及回收站恢复；菜谱切换后，过期请求不得覆盖当前详情；组件卸载时释放 EventSource、待处理请求和视频对象 URL。
10. 工程检查：完成前端构建及 `node frontend/check-interface.mjs`。真实 API 检查通过 COOKING_CHECK_API 指向隔离服务；COOKING_CHECK_LIBRARIES=1 中的固定目录统计仅用于回归核对，不作为产品运行时常量。

写入验收必须使用隔离测试资产，不涉及正式历史菜谱修改、重复迁移、批量重编译或真实设备派发。真实模型调用应遵循已确认的测试范围和调用预算。模型连接失败或六道历史菜谱尚未完成重编译等状态，应按实际结果展示。

## 14. 技术交接确认事项

| 事项 | 原因 |
|---|---|
| 最终联调后端 URL、当前部署版本 | V2-23 文件已准备但最近上线验收尚未完成 |
| 前端是否独立仓库/同源部署/路径前缀 | 决定代理、SSE、媒体、下载和 router base |
| 设计稿与必须保留的页面流程 | 不应删除审核/历史/软删除/任务功能 |
| 是否接入现有 Agent 后端 | 当前前端占位，不能从文案推断已实现完整问答 UI |
| 视频是否要求后端持久化 | 当前没有此 API，需要独立后端范围确认 |
| 访问控制、上传权限、审计展示范围 | 当前接口无登录权限体系 |
| 可写隔离数据及模型调用预算 | 避免前端联调污染生产或重复 LLM 请求 |
| 图谱选用分层 SVG 还是语义网络 | 不同契约、不同空状态及潜在写入行为 |
| 超时/断线后任务恢复体验 | 编译 job 内存态，不能承诺跨重启恢复 |
| 真实硬件与标识注册是否接入 | 当前只有执行参考、本地标签规则和等待声明 |

后端接口变更时，应同步维护本文及 OPENAPI_CURRENT.json，并通过联调确认客户端兼容性。接口差异必须通过契约调整或明确的数据适配解决，不得以模拟业务数据替代真实响应。
