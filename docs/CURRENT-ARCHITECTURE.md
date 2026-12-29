# 当前项目架构检查报告

检查日期：2026-12-24  
检查根目录：`D:\work\cookingsystem`  
检查范围：`cook-code-v2`、`cook-database`、`cook-data-core`  
本轮性质：只读检查。除本报告外没有修改代码、配置、数据库或 JSON 资产，也没有迁移真实数据。

## 1. 结论摘要

- `cook-code-v2` 是当前唯一包含完整 Python/FastAPI 业务后端、React 专家系统前端、SQLite 注册表和 JSON 资产的项目。
- `cook-database` 已经是独立的 React + Vite + Ant Design 管理前端，包含七个一级菜单、API 封装、图谱组件、测试和启动脚本；它通过 HTTP 访问 `cook-code-v2` 的 8003 服务，不引用原前端源码、iframe 或 `/#kb`。
- `cook-data-core` 当前为空目录，没有 package、Python 包、数据库适配器、迁移脚本或测试；统一公共数据访问层尚未实现。
- 当前正式业务数据仍位于 `cook-code-v2/var/graph-demo`，不是根目录建议的 `data`。`cook-code-v2` 的后端 `main.py` 直接把 `DB` 和 `BLOBS` 固定为该路径；两个前端都只能通过 8003 API 访问它。
- 正式 SQLite 已通过只读方式检查：`quick_check=ok`、外键检查无错误；1,505 个资产、1,535 个修订、49 个图谱投影，所有数据库 blob 均存在且在资产根目录内。
- 工作区根目录不是 Git 仓库。`cook-code-v2` 自身是 Git 仓库且有大量未提交修改和新增文件；`cook-database`、`cook-data-core` 未发现 `.git` 目录。报告没有改变任何这些状态。

## 2. 实际目录结构

### 2.1 总根目录

```text
D:\work\cookingsystem
├─ cook-code-v2\
├─ cook-database\
├─ cook-data-core\
└─ docs\                         # 本报告所在目录
```

### 2.2 `cook-code-v2`

```text
cook-code-v2\
├─ src\
│  ├─ apps\api\main.py          # FastAPI 应用和全部 HTTP 路由
│  └─ cooking\
│     ├─ recipes\                # 菜谱业务与精细化快照
│     ├─ kb\                     # 知识库列表、详情、编辑、归档、恢复、图谱状态
│     ├─ infra\registry\        # SQLite 注册表和 schema.sql
│     ├─ infra\asset_store.py    # 资产保存、版本、命中和关联
│     ├─ graph\                  # V2 投影、Neo4j sink、旧图、分层 SVG
│     ├─ process\                # 标准工艺构建、校验、预览
│     ├─ devices\                # BTBU机械臂、美的微蒸烤一体机、家庭明火炒菜机 适配器
│     ├─ compiler\               # 原始菜谱编译流水线
│     └─ core\                   # 路径和 TOML 配置解析
├─ frontend\src\                # 专家系统 React/Vite 前端
├─ config\                      # app/devices/graph/llm 等配置
├─ var\graph-demo\
│  ├─ registry.sqlite3           # 当前正式运行库
│  ├─ assets\                   # 当前运行库引用的 JSON blob
│  └─ backups\                  # 备份快照
├─ data\dataset.manifest.json   # 数据集清单，不是注册表
├─ .tmp\                        # 大量临时/测试数据库和资产
├─ tests\                       # Python 单元、契约、集成和回放测试
├─ scripts\                     # 迁移、修复、回填和检查脚本
├─ docs\codex-kb\               # 知识库接口/契约/验收资料
├─ pyproject.toml
├─ Dockerfile
└─ docker-compose.yml
```

### 2.3 `cook-database`

```text
cook-database\
├─ src\
│  ├─ App.jsx、main.jsx
│  ├─ api\                       # client、recipes、knowledgeBase、graphs
│  ├─ layouts\MainLayout.jsx     # 独立侧栏和布局
│  ├─ pages\                     # Dashboard、Records、RecordDetail、Graph、RecycleBin
│  ├─ components\                # GraphViewer、JsonViewer、RecipeEditor、StatusTag
│  ├─ hooks\useJob.js
│  ├─ utils\                     # 数据校验、差异、图谱布局
│  └─ styles\main.css
├─ scripts\                     # 后端检查、实时 UI 和共享数据只读验证
├─ tests\unit、e2e、isolated_backend.py
├─ docs\                        # API、缺口、验收、截图和验证结果
├─ package.json、package-lock.json
├─ vite.config.js、playwright.config.js
├─ start.bat
└─ README.md、PROGRESS.md、API.md
```

### 2.4 `cook-data-core`

当前目录为空，没有可复用实现或配置文件。它是待建立的公共层，不是现有数据目录，也没有独立数据库。

## 3. 三个子项目的实际状态

### `cook-code-v2`

这是可运行的 V2 专家系统。后端包含真实编译、资产注册、版本追加、菜谱/精细化、标准工艺、设备 artifact、旧版图谱和 V2 语义投影逻辑。前端仍保留知识库页面 `frontend/src/knowledge-base.jsx`，以及 `graph.jsx`、`process.jsx` 等现有图谱和工艺视图。

Git 状态为 `master` 分支，相对最近提交 `1091c96 feat: deliver V2-14 refinement and device adapters with V2-13B user workflows` 有大量未提交修改、新增文件及一个删除项。未提交内容涵盖后端、前端、配置、测试、审计资料和知识库模块，不能在后续重构中假设工作区干净。

### `cook-database`

已经完成独立前端交付，默认监听 `127.0.0.1:5174`。现有页面和测试覆盖：

- 数据总览：真实四层记录数量、三类设备分布、健康状态。
- 原始菜谱：搜索/过滤/分页、TXT/Markdown/JSON 导入、异步任务、编辑、整菜软删除/恢复。
- 精细化菜谱：来源校验、食材和步骤编辑、归档/恢复、历史。
- 标准工艺：函数树 SVG、`contains`/`depends_on`、节点编辑、缩放/平移/全屏、JSON 和历史。
- 设备工艺：BTBU机械臂 `execution.calls`、美的微蒸烤一体机 `cooking_workflow`、家庭明火炒菜机 工作流/条件的真实展示；只有后端契约已验证的 美的微蒸烤一体机 instruction 可编辑。
- 知识图谱：已保存旧图资产和已有语义投影的只读展示，避免调用可能生成投影的 GET `/graph`。
- 回收站和版本：当前可由知识库接口查询的归档、恢复、历史差异和来源追溯。

README/PROGRESS 声称的构建、单元、E2E、共享数据和实时 UI 验证证据已保存在项目 `docs` 中；本轮没有重新执行写操作测试。该项目没有自己的业务后端或数据库。

### `cook-data-core`

尚未开始实现。当前没有跨项目依赖，因此两个系统也还没有真正共享一个抽取后的公共 Python 包。

## 4. 当前数据存储和数据库结构

### 4.1 正式运行数据

后端源码 `cook-code-v2/src/apps/api/main.py` 当前定义：

```python
ROOT = Path(__file__).resolve().parents[3]
VAR = ROOT / "var" / "graph-demo"
DB, BLOBS = VAR / "registry.sqlite3", VAR / "assets"
```

因此当前正式数据是：

- SQLite：`cook-code-v2/var/graph-demo/registry.sqlite3`，2,985,984 bytes。
- JSON 资产：`cook-code-v2/var/graph-demo/assets`。
- 备份：`cook-code-v2/var/graph-demo/backups`。
- Neo4j：外部实例，由 `config/graph.toml` 和 secrets 配置，不能从本地文件推断实际在线状态。

### 4.2 只读核查结果

| 项目 | 结果 |
|---|---:|
| `assets` | 1,505 |
| `revisions` | 1,535 |
| `recipe` assets | 268 |
| `process` assets | 49 |
| `artifact` assets | 1,188 |
| revisions=`valid` | 200 |
| revisions=`legacy` | 1,335 |
| `edges` | 153 |
| `graph_projections` | 49 |
| Neo4j 投影状态 | 49 条全部 `pending` |
| `kb_archive` | 0 |
| `kb_events` | 0 |
| 外键检查 | 无错误 |
| SQLite `quick_check` | `ok` |
| revision/projection blob 缺失 | 0 |
| blob 路径越出资产根目录 | 0 |

artifact 细分显示：1,085 条自然键没有设备字段、48 条为 `structured_graph`、30 条为 `btbu_robot`、21 条为 `midea_steam_roast`、3 条为 `openfire_household`，另有 1 条 `device-arm-a`。因此统计设备工艺时不能把全部 artifact 当作设备工艺，也必须排除 `structured_graph`。

### 4.3 SQLite 表

当前正式库包含 `assets`、`revisions`、`generations`、`graph_projections`、`edges`、`recipe_metadata`、`refined_recipes`、`kb_archive`、`kb_events`、`reviews`、`review_events`、`execution_tasks`、`execution_task_events`、`recipe_identity_tags`、`video_recipe_link`、`generation_attempts` 等表。核心版本字段包括 `content_hash`、`semantic_fingerprint`、`gen_key`、`provenance`、`status`、`blob_path` 和 `created_at`。

### 4.4 其他 SQLite 文件

全根目录可见约 1,660 个 SQLite/DB 文件。绝大多数位于 `cook-code-v2/.tmp`、`cook-code-v2/var/kb-*`、`var/*/pytest`、迁移检查和回滚目录，是测试临时库、备份或历史验证结果。它们不是正式数据源，不能合并或任选其一作为迁移源。后续迁移必须以运行中的 8003 实例实际打开的 `DB` 配置和上述正式库为准，并在迁移前生成清单及哈希。

## 5. 数据读取、写入和生成流程

### 5.1 菜谱和资产

1. API 路由在 `src/apps/api/main.py` 接收请求。
2. `_store()` 每次创建 `AssetStore(SQLiteAssetRepository(DB, BLOBS))`。
3. `SQLiteAssetRepository` 应用 `src/cooking/infra/registry/schema.sql`，在 SQLite 中记录资产、修订、自然键、来源和边；JSON 正文写入 `assets/<kind>/.../rN.json`。
4. `RecipeService` 负责列表、详情、异步编译、raw/refined 修改、软删除/恢复和来源检查。
5. `AssetStore` 负责 HIT/MISS/STALE、版本追加、标准工艺资产边和图谱文件。
6. `KnowledgeBaseService` 负责 `/api/kb/records` 的四层摘要、详情、有限字段编辑、归档/恢复和图谱登记读取。

### 5.2 标准工艺和设备

标准工艺由 compiler/canonical/process builder 生成，保存为 `process` asset，和 recipe 通过 `recipe_to_process` 关联。设备适配器 `devices/service.py` 根据同一 process 生成 artifact，并建立 `process_to_artifact` 边。BTBU机械臂、美的微蒸烤一体机、家庭明火炒菜机 的 payload 由各自 translator 生成；管理前端只把调用序列/工作流作为文本和 SVG 展示，不执行设备字符串。

知识库人工编辑通过 `PATCH /api/kb/records/{key}` 追加新修订，使用 `base_revision` 做冲突检查，并返回新 key。前端会用新 key 重新读取；归档只写 `kb_archive` 和事件，不删除历史 JSON。

### 5.3 图谱

旧图来自 recipe 的 `graph_json` 或 graph artifact；V2 语义投影写入 `graph_projections` 和 JSON blob，状态目前全是 `pending`。`Neo4jGraphStore` 通过 `config/graph.toml` 的 URI/用户名和 secrets 中的密码连接 Neo4j，使用 `neo4j` Python 驱动进行按菜谱替换写入/查询。API 的 `GET /api/kb/graphs/{recipe_id}` 当前只返回登记状态，并固定返回 Neo4j `configured: false, instance_status: unverified`；它不会读取 Neo4j 内容。

严格只读场景不能调用 `/api/recipes/{id}/graph`，因为源码允许在缺少投影时生成并持久化投影；管理前端已改为读取已有资产/登记。

## 6. 当前接口和依赖关系

### 后端主要接口

`main.py` 当前提供：

- 健康/配置：`GET /api/health`、`/api/config/status`、`/api/devices`。
- 菜谱：`GET/POST /api/recipes`、`GET /api/recipes/{id}`、`POST /raw`、`POST /refined`、软删除/恢复、资产和 process 查询。
- 任务：`/api/jobs`、SSE events、review routes。
- 知识库：`GET/PATCH/DELETE/POST restore /api/kb/records...`、`GET /api/kb/graphs/{recipe_id}`。
- 图谱：旧图 JSON、分层 SVG、投影和查询路由。
- 设备任务：`/api/execution-tasks...`，管理前端不提供设备控制入口。

### 依赖关系

```text
cook-database React/Vite (5174)
        │  Vite /api proxy
        ▼
cook-code-v2 FastAPI (8003)
        │
        ├─ cooking.recipes / cooking.kb / cooking.graph / cooking.devices
        ├─ var/graph-demo/registry.sqlite3
        ├─ var/graph-demo/assets/*.json
        └─ optional Neo4j (config + secrets)

cook-code-v2 frontend (5173) ──同样通过 8003──┘
cook-data-core ──当前为空，尚未接入──
```

`cook-database` 的生产代码没有导入 `cook-code-v2` 的前端源码或 `node_modules`。测试专用 `tests/isolated_backend.py` 会通过环境变量导入原项目 Python 源码，并创建临时 SQLite/资产目录；这只属于测试依赖，不能当作生产架构。

## 7. 可直接复用、需抽取和需重构部分

### 可直接复用

- `cooking.infra.registry.schema.sql`、`SQLiteAssetRepository` 的版本/来源/边/原子事务基础。
- `AssetStore`、`RecipeService`、`KnowledgeBaseService` 及现有 HTTP 契约。
- `cooking.process.builder`、`validator`、`graph.layered_svg`、`graph.projector`。
- `devices/btbu.py`、`midea.py`、`openfire.py`、`devices/service.py` 的适配器和校验。
- 前端 `cook-database` 已有 API client、四层记录页、SVG `GraphViewer`、JSON viewer、异步任务轮询和冲突处理。
- 原前端的 `graph.jsx`、`process.jsx`、`knowledge-base.jsx` 作为行为和字段映射参考，但不应被新项目直接运行时引用。

### 需要抽取或重构

- 将 `SQLiteAssetRepository`、`AssetStore`、路径解析、schema 迁移、JSON blob 原子写入、版本/归档/边查询抽取到 `cook-data-core`，形成一个明确的 Python 包。
- 将 `main.py` 的 `ROOT/VAR/DB/BLOBS` 常量改为统一配置对象；`cook-code-v2` 和新管理后端都从同一配置读取同一数据根。
- 将当前只存在于 `cook-code-v2` 后端的管理路由拆为可复用服务层，避免在 `cook-database` 建立第二份业务规则。
- 为标准工艺和三个设备定义后端正式的参数白名单、范围、派生 artifact 失效策略和审计事件；当前 BTBU机械臂/家庭明火炒菜机 参数编辑仍受后端能力限制。
- 增加只读图谱内容接口，明确区分本地投影、旧图文件、Neo4j 查询和过期状态。
- 增加可分页的历史、归档、最近修改和统计接口。目前总览无法真实提供全库历史版本数、全部归档数、最近人工修改等指标。
- 统一错误模型和版本冲突响应，补充文件写入失败时的数据库/文件补偿测试。

## 8. 目录移动后需要修复的配置

已发现的移动后路径问题：

1. `cook-database/tests/isolated_backend.py` 默认仍写死 `D:\work\cook-code-v2`。生产不使用它，但默认值应改为基于总根目录或显式 `CKBMS_EXPERT_ROOT`。
2. `cook-database/scripts/check-backend.mjs`、README 和启动说明中的后端命令仍写死 `D:\work\cook-code-v2`。应改为基于 `D:\work\cookingsystem\cook-code-v2` 或统一环境变量。
3. `cook-database/docs/test-results-browser.json` 记录了旧路径 `D:/work/cook-database`，属于历史测试证据，不是运行配置；重跑测试时会生成新证据。
4. `cook-code-v2/src/cooking/core/paths.py` 默认项目根按 `pyproject.toml` 向上探测，当前在新目录结构下仍能定位自身根；`COOKING_PROJECT_ROOT`、`COOKING_DATA_ROOT`、`CULINARY_DATASET_ROOT` 已支持显式覆盖。
5. `cook-code-v2` 后端的 `DB/BLOBS` 仍相对自身项目固定为 `var/graph-demo`。若统一到根目录 `data`，必须先迁移并修改 compose、Docker bind mount、备份脚本、测试 fixture 和启动文档，不能只改环境变量。
6. `cook-code-v2/config/graph.toml` 当前仍是运行配置来源；`cook-code-v2/secrets.toml` 含 Neo4j 密钥配置，任何公共层都不得复制或打包该密码。

## 9. 推荐统一数据架构

建议将 `cook-data-core` 做成仅由服务端使用的 Python 包，而不是前端包：

```text
D:\work\cookingsystem\
├─ data\
│  ├─ registry.sqlite3
│  ├─ assets\
│  ├─ backups\
│  └─ manifest.json
├─ cook-data-core\
│  └─ src\cook_data_core\
│     ├─ config.py
│     ├─ registry.py
│     ├─ asset_store.py
│     ├─ revisions.py
│     ├─ relations.py
│     ├─ archive.py
│     ├─ validation.py
│     └─ migrations\
├─ cook-code-v2\
│  └─ src\...                    # 专家算法和业务服务，依赖 cook-data-core
└─ cook-database\
   └─ backend\                  # 管理 API，依赖同一个 cook-data-core
```

推荐原则：

- 只保留一份 SQLite 注册表和一份 JSON blob 根；两个后端进程通过同一个绝对配置读取它们。
- 共享层负责事务、版本冲突、临时 blob、原子 rename、清理补偿、来源和边；业务层只负责菜谱/工艺/设备规则。
- 管理系统拥有独立后端进程和端口，但不拥有独立业务数据库；它调用共享层读写同一份数据。
- Neo4j 仍是外部图数据库，密码只进入后端 secrets；前端只接收状态或受限查询结果。
- `data` 目录迁移完成前，继续把 `cook-code-v2/var/graph-demo` 当作唯一事实源，禁止通过复制数据库形成“双写同步”。

## 10. 分阶段改造计划

### 阶段 0：冻结和基线

- 记录正式库、`assets`、配置文件、Neo4j 配置来源的 SHA-256/文件清单。
- 为 `cook-code-v2` 当前未提交工作建立独立分支或补丁快照。
- 明确 8003 当前实际启动进程使用的 `DB/BLOBS`，禁止仅凭目录名判断。

### 阶段 1：建立 `cook-data-core`

- 新增 `cook-data-core/pyproject.toml`、`src/cook_data_core/`、单元测试。
- 从 `cook-code-v2/src/cooking/infra/registry/sqlite.py`、`asset_store.py`、`core/paths.py` 抽取实现，先保持 API 兼容。
- 抽取 schema 迁移和 blob 原子写入；补充并发、回滚、缺 blob、路径穿越和版本冲突测试。
- 不迁移数据，不改变现有默认路径，先让专家系统使用兼容适配器通过测试。

### 阶段 2：接入专家系统

- 修改 `cook-code-v2/src/apps/api/main.py`、`src/cooking/recipes/service.py`、`src/cooking/kb/service.py` 等导入公共层。
- 用统一配置替换 `ROOT/VAR/DB/BLOBS` 常量，默认仍指向现有 `var/graph-demo`。
- 运行原有 Python 测试和知识库验收，确认 asset_id/revision/provenance 不变。

### 阶段 3：独立管理后端

- 在 `cook-database` 增加独立 Python/FastAPI backend，复用公共层和服务契约；前端 Vite 仅代理该后端。
- 逐步把 `/api/kb` 管理路由从 `cook-code-v2` 服务层抽成公共管理 API，保留旧路由兼容期。
- 补充全库统计、归档列表、历史列表、审计和只读图谱内容 API。

### 阶段 4：数据根迁移

- 停止两个写入服务，复制正式 `registry.sqlite3` 和完整 `assets` 到临时目标目录。
- 校验表计数、每条 `blob_path`、哈希、边、版本和图谱投影清单；保留只读原始快照。
- 修改统一配置、Docker volume、启动脚本和测试环境，先以只读模式启动验证，再开放写入。
- 通过 API 对比新旧服务的 recipe asset_id、revision、content_hash 和 response 数量；确认一致后再切换默认数据根。

### 阶段 5：清理和长期维护

- 只在确认无回滚需求后处理旧临时/备份目录，不删除任何未确认的副本。
- 为公共层、专家系统和管理系统分别建立 Git 仓库或明确子项目提交边界。
- 将 API/契约/验收报告从 `docs/codex-kb` 更新为三项目共同维护的文档。

## 11. 数据迁移方案和风险

### 建议方案

1. 以当前运行中的 `cook-code-v2/var/graph-demo` 为唯一源，建立 `manifest.json`，记录 SQLite、每个 JSON blob、schema 版本和时间。
2. 使用 SQLite 在线备份或停机复制，不直接复制可能正在写入的文件；同时复制 `assets`，保持相对 `blob_path` 不变。
3. 在隔离目录打开目标库，执行 `PRAGMA quick_check`、`foreign_key_check`，逐行验证所有 `revisions` 和 `graph_projections` 的 blob、内容哈希和路径范围。
4. 通过 8003 API 与目标服务 API 做只读对比，至少覆盖四层记录、历史版本、边、图谱状态和设备 artifact 分类。
5. 通过人工确认后切换 `COOKING_DATA_ROOT`/统一配置；保留原库只读快照和回滚指针。

### 风险

- 目录中存在大量测试库/备份库，误选源会造成菜谱数量、版本和边丢失或回退。
- SQLite 与 JSON 是两类存储，单独复制其中一个会产生悬空 `blob_path` 或缺失登记。
- 运行时写入和文件 rename 不是一个原生 SQLite 事务；停机或使用已有 `atomic()`/补偿机制是必要条件。
- 现有 1,335 个 legacy 修订和 49 个 pending 投影不能在迁移时自动“升级”或伪造 Neo4j imported 状态。
- `recipe_metadata` 当前仅有 2 条记录，`kb_archive/kb_events` 为空；不能据此推断所有历史/删除数据已经不存在，可能只是现有 API 未登记。
- Neo4j secrets 和外部数据库不可随资产复制；迁移后必须单独验证连接和投影状态。
- `cook-code-v2` 有大量未提交修改，直接批量抽取容易覆盖用户成果；每阶段应使用小提交、兼容适配器和回归测试。

## 12. 启动方式和运行环境

### 专家系统后端

在新总根目录下建议使用：

```bat
cd /d D:\work\cookingsystem\cook-code-v2
set PYTHONPATH=src
python -m apps.api.main
```

后端默认 `http://127.0.0.1:8003`。它要求 Python `>=3.11`，实际检查环境为 Python `3.13.12`；依赖见 `pyproject.toml`。当前没有发现 8003 监听进程。

### 专家系统前端

```bat
cd /d D:\work\cookingsystem\cook-code-v2\frontend
npm install
npm run dev
```

Vite 配置默认 `127.0.0.1:5173`，`/api` 代理到 8003。它只用于专家系统业务页面，管理系统不依赖该前端。

### 数据库管理系统前端

```bat
cd /d D:\work\cookingsystem\cook-database
npm install
npm run dev
```

默认访问 `http://127.0.0.1:5174`，`vite.config.js` 将 `/api` 代理到 `CKBMS_BACKEND_URL`，默认 `http://127.0.0.1:8003`。`start.bat` 会检查 Node/npm、依赖和已有后端健康状态，不会启动第二个后端或创建数据库。

实际检查的 Node/npm 为 Node `v22.23.2`、npm `10.9.8`。`cook-database` 的 E2E 测试可以使用 `CKBMS_EXPERT_ROOT` 指定专家源码，并在临时目录启动隔离测试后端；该测试服务不属于正式部署。

### Neo4j

配置文件是 `cook-code-v2/config/graph.toml`，默认 URI 为 `neo4j://127.0.0.1:7687`，用户名和 database 在 TOML 中，密码由 `load_secrets()` 从 secrets 文件读取。当前报告没有连接或修改 Neo4j；本地 API 登记状态显示为未验证，不能据此声称 Neo4j 在线或已同步。

## 13. 当前阻塞项和下一步输入

在开始实际联合重构前，需要确认：

1. 是否批准以 `cook-code-v2/var/graph-demo` 为唯一源，还是先由运维指定另一个经过核验的正式库。
2. `cook-data-core` 采用独立 Python 包、Git 子模块或三个项目同仓库目录依赖中的哪一种发布方式。
3. 管理系统的独立后端是否必须与前端放在 `cook-database` 内，还是允许复用 8003 进程但由公共层承载业务服务。
4. 统一数据目录 `D:\work\cookingsystem\data` 的切换窗口和回滚保留期限。

本报告完成的是现状分析，不执行上述改造，也没有改变任何真实业务数据。
