# V2-11 实施计划（修订版：按 GPT 审查意见收敛）

- 文档性质：**仅方案与实施计划**。本轮不修改任何代码、数据库、配置或运行资产；待 GPT 最终放行后方可实施。
- 视觉与交互基准：旧项目 `D:/work/cooking-code/CulinaryMaster`（完整规范、逐页布局与截图索引见 `docs/audit/V2-11_VISUAL_PARITY_SPEC.md`，本版保留不删改）。
- 实施工程：`D:/work/cook-code-v2`。
- 数据基线日期：2026-12-17（只读核验）。
- 本版替代上一版计划（原 P0–P13 编号废弃，原 D1–D6 决策表收敛为 4 个交付阶段 + 3 项待放行边界）。
- 修订记录：§0.4 为 GPT 终审四项的定向补充，§0.5 为终审最后四点的定向修正，§0.6 为 GPT 对本计划（2）终审四项的最终修订；四阶段安排、五类资产统计、53 道业务范围、旧版视觉基准与业务范围均保持不变。

---

## 0. 本版修订要点

### 0.1 对应 GPT 审查意见的修订

| GPT 意见 | 本版处理 |
| --- | --- |
| 数据安全：不删除、不改原资产、不做不可逆归档 | **完全取消**原 P2 的“211 条归档迁移”与任何归档标记列；改为只读白名单在 API 读取层过滤；数据库与资产零改动；移除范围开关即可恢复全量可见 |
| 核心资产清单要区分五类，确认 47/6 与设备覆盖 | §2 拆成五类资产分别列出来源、存储位置、覆盖数与缺失名单；明确 47 道有工艺 = 47 道有投影（同一批），6 道缺失完全重合；设备执行资产覆盖（btbu 29/53、midea 20/53）独立于工艺覆盖，不得混谈 |
| 视频转菜谱要区分五项能力 | §3.1 逐项核对：V2 无视频理解/帧提取/ASR、无视频→菜谱生成；现有可用能力仅限菜谱文本/结构化编译与保存；新增仅限视频上传、播放、绑定、关联展示；不用文字 Compiler 冒充视频理解 |
| 图谱数据来源、结构、层级映射 | §3.2 明确双数据源：旧版原始图谱 JSON（53/53 已归档在 V2 资产库）→ 真实 L0–L4；V2 投影（47/53）→ 通用关系图；StandardFunction.level 不等于旧版层级；缺失即标记，不生成虚假节点/关系 |
| 执行中心区分四类语义 | §3.3 区分执行方案生成（已有真实能力）、人工确认（计算标记 + 界面确认 + 事件记录）、任务记录（新增最小表，仅真实动作）、真实设备派发（未接入、不开放、无成功状态） |
| 11 阶段合并为 4 个交付阶段 | §4 合并为：1 数据范围与资产基础；2 旧版视觉与管理区复刻；3 用户功能区复刻；4 整体交付。每阶段列明修改文件、新增文件、前后端接口、实际交付结果、主要验收标准 |
| 减少重复测试任务 | 验收标准按阶段只列关键门槛，最终验收合并为一份清单（§6），不再拆大量重复测试任务 |

### 0.2 最终范围（不变）

| 类别 | 本轮口径 |
| --- | --- |
| 数据范围 | 仅旧项目 53 道菜谱（`Auto_Recipe/data/graph_data/json/dish_*_graph.json`）；菜谱库、所有菜谱选择器、视频关联、流程查询、工艺查询只允许这 53 道；其余 211 道不删除、不改原资产、不归档，仅通过白名单过滤不出现在业务界面与业务接口 |
| 核心资产 A | 知识图谱：53 道全部可查；旧版 L0–L4 仅在有真实层级依据时展示；支持缩放、拖动、复位、全屏、展开/收起；保留 V2 投影能力与真实投影数据 |
| 核心资产 B | 标准工艺文件：53 道范围；元信息、步骤、设备类型、版本、列表/搜索/详情/版本查看；BTBU 与美的分支；6 道缺失工艺用旧版中间产物与真实 Compiler 恢复，失败明确标记 |
| 核心资产 C | 设备执行函数：函数名称、说明、参数、顺序、与菜谱工艺对应关系、不支持项与警告；BTBU 与美的分别展示；保留 V2 真实 Adapter/Compiler；无真实连接只展示执行方案 |
| 管理功能区 | 菜谱库（仅 53）、视频库（上传/卡片/绑定/预览）、工艺文件库（跨菜谱列表/搜索/状态/详情）、设备库（展示/能力/管理界面）；保留 V2 审核、版本、四层资产等真实功能 |
| 用户功能区 | 必须实现：视频转菜谱、流程查询、工艺查询、执行中心；恢复旧版页面布局、区块和交互结构，使用 V2 真实数据与 API |
| 例外（只留接口） | 智能问答、烹饪大师复刻：保留页面入口、路由、API 接入位置与扩展结构；不开发业务、不输出模拟结果 |
| 明确不做 | 其余 200+ 道菜谱的展示与操作；智能问答/烹饪大师复刻业务；旧版识别进度、设备温度/在线、自动执行推进等模拟；无关后端重构；破坏现有 V2 数据与业务；新增 `@app.delete`/`@router.delete` 路由 |

### 0.3 待 GPT 放行确认的 3 项边界

| 编号 | 边界 | 本版方案 | 若 GPT 不认可 |
| --- | --- | --- | --- |
| E1 | 视频转菜谱能力边界 | 实现真实视频上传、播放、绑定 53 道、关联菜谱展示；视频内容理解与视频→菜谱生成**不实现**，`POST /api/videos/{video_id}/convert` 只作为扩展位返回 501 `capability_unavailable`，页面明示未接入；绝不调用文字 Compiler 冒充 | 若要求真正视频理解，需要另立算法/模型专项，本轮无法交付，不能接受用假进度/假结果替代 |
| E2 | 执行中心任务记录 | 新增 `execution_tasks`、`execution_task_events` 两张新表与接口：`execution_tasks` 为**可受控更新的任务状态摘要表**（仅任务服务在状态机允许迁移内更新），`execution_task_events` 为**严格只追加的历史事件表**；仅记录真实动作（创建/关联或生成 artifact/确认/等待设备接入/取消），状态限 `prepared/waiting_device/cancelled`，状态更新与事件写入同事务（§3.4） | 若不新增表，执行中心历史区只能展示明确空态，无法持久化任务记录 |
| E3 | 设备库管理界面 | 新增 `device_profiles` 表作为**展示层覆盖**（名称/类型/类别/能力标签/备注/展示状态），不修改 `/api/devices` 的 Adapter 映射；新增档案默认 `adapter_available=false`、`dispatch_available=false`（未适配、不可执行），删除为展示归档；不得通过档案接口把这两个标记改为 true（见 §3.5） | 若不新增档案表，设备库只能只读展示，无法满足“管理界面”的新增/编辑能力 |

### 0.4 本轮补充修订（GPT 最终审查四项，其余全部保留）

| 补充项 | 落点 | 要点 |
| --- | --- | --- |
| 新增/写入接口的 53 白名单约束 | §1.4、§4.2 | 只读过滤不能防止新写入产生范围外菜谱：`POST /api/recipes`、`POST /api/jobs`（批量导入逐份提交同一路径）、`/raw`、`/refined`、`/process`、`/graph/project`、`/execution`、`/soft-delete`、`/restore`、`PATCH`、视频绑定、任务创建等写入接口统一范围守卫；解析出的菜谱不在 53 名单时在落库前拒绝（不产生任何资产/revision/node），资源型写操作对范围外 `recipe_id` 返回 404/403 |
| 执行任务表数据一致性 | §3.4、§4.4 | `execution_task_events` 只追加（服务层无改删方法 + SQLite 触发器拒绝 UPDATE/DELETE）；`execution_tasks.status` 每次变更与对应事件在同一事务；状态仅 `prepared → waiting_device → cancelled`（及 `prepared → cancelled`），`waiting_device` 语义固定为“执行方案已就绪、等待设备接入”，不代表执行中/已完成；无任何成功态 |
| 视频库解绑接口 | §3.1、§4.3 | 明确 `POST /api/videos/{video_id}/unbind`：将 `video_recipe_link.status` 置为 `unlinked`（保留关联行，不物理删除）；与上传、播放、绑定、逻辑归档（`POST /api/videos/{video_id}/archive`）构成闭环；不新增 DELETE 路由 |
| 设备档案与真实 Adapter 边界 | §3.5、§4.3 | `device_profiles` 仅为展示档案；`adapter_available` 只能由真实 Adapter 注册表派生，档案接口不可写入为 true；`dispatch_available` 本轮恒为 false；新增档案两个字段默认 false；执行中心设备选择器只列 `adapter_available=true` 的真实 Adapter 设备 |

### 0.5 终审最后修正（GPT 最终四点，其余全部保留）

| 修正项 | 落点 | 要点 |
| --- | --- | --- |
| 任务表与事件表定义澄清 | §3.4 | `execution_tasks` 是**可受控更新**的任务状态摘要表（非 append-only，但只能由任务服务在状态机允许的迁移中更新，禁止任意改字段/越权流转）；`execution_task_events` 是**严格只追加**的历史事件表（服务层无改删方法 + DB 触发器拒绝 UPDATE/DELETE）；每次状态更新与对应事件写入必须在同一事务内，不允许状态与事件不一致 |
| 补齐任务操作接口 | §3.4、§3.3、§4.4 | 新增 `POST /api/execution-tasks/{id}/artifact`（校验真实 artifact 属于本任务菜谱/设备后关联，写 `artifact_loaded` 或 `artifact_generated` 事件）与 `POST /api/execution-tasks/{id}/wait-for-device`（校验存在真实 artifact 且必要人工确认后，状态 `prepared → waiting_device`，写 `waiting_device_declared` 事件）；两接口均做真实数据校验与状态约束；`waiting_device` 仍只代表等待设备接入，不代表已下发或执行 |
| 手动设备档案 ID 机制 | §3.5、§4.3 | `device_profiles.profile_id` 由服务端生成唯一 ID（`dp_<uuid4hex>`），不接受客户端指定；手动新增 `source='manual'`（真实 Adapter 覆盖档案 `source='adapter'` 且 `device_id` 绑定真实设备）；编辑/归档按真实 `profile_id` 寻址；手动档案绝不进入 Adapter 注册表或执行中心设备选择器 |
| 设备库监控指标真实性 | §3.6、§4.3、§6 | 逐项标明数据来源：在线/忙碌/维护/温度等遥测指标无真实接口，显示“暂无数据”；Adapter 注册/适配状态不得冒充在线状态；静态能力标识可来自真实 Adapter 能力定义并标注“静态注册能力”；保留旧版 `device-monitor` 四卡视觉结构但值不造数 |

### 0.6 本计划（2）终审四项最终修订（其余全部保留）

| 修正项 | 落点 | 要点 |
| --- | --- | --- |
| E2 与 §3.4 表定义统一 | §0.3 E2、§3.4 | 统一表述：`execution_tasks` 是可受控更新的任务状态摘要表；`execution_task_events` 是严格只追加的历史事件表；删除 §0.3 中“两张只增不改”的旧措辞；§3.4 表结构标题改为“两张均为本轮新增表，仅事件表 append-only” |
| 人工确认继承规则 | §3.4 | 更换不同 artifact 时 `warnings_acknowledged` 必须重置为 0；新 artifact 需人工确认时必须重新确认；`warnings_acknowledged` 事件载荷必须包含 `artifact_asset_id` 与 `artifact_revision`；`wait-for-device` 必须校验确认对应当前任务关联的 artifact；重复提交相同 `artifact_asset_id + artifact_revision` 幂等且不重置确认 |
| artifact 生成与任务事务回滚边界 | §3.4 | 真实 Adapter 生成与持久化 artifact 在任务关联事务之外独立提交；若任务关联事务失败，已持久化 artifact 不删除、不回滚，保留为未关联资产，可后续重新关联；任务侧事务回滚不留半写；绝不允许任务已关联 artifact 却无对应事件 |
| A-01 与 §1.4 措辞一致 | §6 A-01 | 范围外新菜谱不得产生 recipe/revision/blob；`POST /api/jobs` 可保留 failed job 的审计/失败原因记录（不落菜谱资产）；验收文字与 §1.4 完全一致，不再写“零落库” |

---

## 1. 数据安全与 53 道范围控制

### 1.1 白名单原则

- 冻结名单：53 个 `recipe_id`（`dish_<名称>`），来源为旧项目 `graph_data/json/dish_*_graph.json` 文件清单，固化为受版本管理的只读配置 `config/scope_53.json`（实施阶段新增；本方案阶段不创建）。
- 只读过滤：不写数据库、不修改任何 asset/revision/blob、不增加 `scope_status`/`archived` 列、不移动或复制旧资产、不删除任何数据。
- 范围外 211 道保持原样在库中，只在业务读取边界被过滤；移除白名单配置或关闭范围开关即可恢复全量可见（可逆）。

### 1.2 过滤执行点

| 执行点 | 行为 |
| --- | --- |
| `GET /api/recipes` | 默认仅返回白名单 53 道；保留 q/category/tag/asset_state/freshness/include_deleted 语义；返回仍为数组 |
| 所有带 `recipe_id` 的菜谱接口 | 详情、raw/refined、process（GET/POST）、assets、execution、graph、graph/project、legacy-graph：范围外统一 404，错误体沿用现有 `detail` 结构，不泄露范围外数据 |
| `GET /api/reviews` 等列表 | 返回项若带 `recipe_id` 则过滤到 53 道（当前 reviews 0 行，行为无副作用） |
| `GET /api/graph/find` | 结果过滤到 53 道 |
| 智能问答工具 | 工具返回的菜谱列表/选择结果通过同一范围函数过滤（不修改 Agent 业务逻辑） |

### 1.3 开关与测试

- 范围开关默认开启；仅内部单元测试 fixtures 可显式关闭，以保留对全量 264 条数据的既有回归测试；实际运行服务与全部验收始终保持开启。
- 不做任何迁移脚本、不做归档备份要求（因无数据库写操作）；实施阶段如需为 6 道缺失菜谱生成新的 process/graph revision，则仅通过 V2 现有真实接口追加新版本，并在操作前做一次只读备份用于回滚。

### 1.4 新增/写入接口的 53 白名单约束（防止产生无法显示的范围外菜谱）

只读过滤只能挡住“已有”范围外菜谱；V2 现有 `POST /api/recipes` 与批量导入（前端 `RecipeImportPanel` 逐份调用 `POST /api/jobs`，无 `target_recipe_id`）都会**新建菜谱**。若不加约束，新菜谱会产生范围外 `recipe_id`，写入后立刻被 `GET /api/recipes` 过滤而“消失”，却已占用资产库。因此范围守卫必须同时作用于写边界：

| 接口 | 现状行为 | 本轮约束（统一走 `src/cooking/scope.py`） | 拒绝时行为 |
| --- | --- | --- | --- |
| `POST /api/recipes` | 编译文本/结构化内容并落库，可产生新 `recipe_id`；同名返回 409 | 编译结果解析出的 `recipe_id`（含新建 id 与 HIT 命中的既有 id）必须 ∈ 53 白名单，否则**落库前**拒绝 | `403` `{"detail":{"code":"out_of_scope","message":"菜谱不在本轮 53 道业务范围内"}}`；不写 recipe/raw/artifact/graph/edge，不返回 job |
| `POST /api/jobs`（批量导入每份文件一次调用） | 无 `target_recipe_id` 时为新建（编译结果 `HIT`/`MISS` 都可能落库）；带 `target_recipe_id` 时为编辑 | ① 带 `target_recipe_id`：提交时同步校验，范围外直接拒绝、不创建 job；② 不带 `target_recipe_id`：`persist_compile_result` 落库前校验解析出的 `recipe_id`，范围外则该 job 结束为 `failed`，`message="菜谱不在本轮 53 道业务范围内"`，`result` 不返回可点击的菜谱 id；批量导入表格对应行显示“范围外·已跳过”（`status=failed`），继续处理后续文件 | 不产生 recipe/revision/blob；job 记录保留失败原因；不占范围外 id |
| `POST /api/recipes/{id}/raw`、`/refined`、`/process`、`/graph/project`、`/execution`、`/soft-delete`、`/restore`、`PATCH /api/recipes/{id}` | 对既有菜谱读写 | 全部先经 `ensure_in_scope(recipe_id)`；范围外按读语义返回 404（不泄露存在性） | 404；无任何副作用 |
| `POST /api/reviews/{id}/save|approve|reject|resume` | 审核写 | 若关联菜谱不在 53 道则拒绝；当前 reviews 仅可能来自 53 道内新建/导入 | 404/403；不写审核状态 |
| `POST /api/agent/jobs`、`POST /api/agent/chat` 触发的落库路径 | Agent 工具可调用编译/保存 | 落库统一收口在 `RecipeService.persist_compile_result` 与 `persist` 边界，范围校验对 Agent 路径同样生效（不改 Agent 业务逻辑） | 工具返回 `out_of_scope` 错误；不落库 |
| 新增写接口（`POST /api/videos/{id}/bind`、`POST /api/execution-tasks` 等） | 本轮新增 | 目标 `recipe_id` 必须 ∈ 53；否则拒绝 | `403 out_of_scope`；不写关联/任务 |
| 内部一致性兜底 | — | ① 校验只认 `recipe_id`，不认名称模糊匹配；② `compile` 结果在落库前校验一次、`persist_compile_result` 内再校验一次（双层）；③ 验收用“导入一道新菜名文件”负向用例证明 0 新增 | 见 §4.2 验收与 §6 A-01 |

补充说明：`POST /api/recipes` 对 53 道内菜名（HIT 已有菜谱）的行为保持现有语义（返回重复/命中结果，不新建范围外 id）；对菜名不在 53 道的结构化/文本内容，一律拒绝，不在本轮开放“新建新菜谱”。范围外 211 道继续无法被编辑（写守卫 404）、不可见（读过滤），数据库与资产零改动。

---

## 2. 核心资产基线（五类分别核对）

> 统计口径：只读查询 `var/graph-demo/registry.sqlite3` 与 `GET /api/recipes`（2026-12-17）。53 道全部存在且未被删除；`recipe_asset` 53/53。

### 2.1 五类资产清单

| 资产类别 | 来源与存储 | 53 道覆盖 | 结构与判定 | 缺失/说明 |
| --- | --- | --- | --- | --- |
| ① 53 道原始图谱文件 | 旧 `Auto_Recipe/data/graph_data/json/dish_*_graph.json`；**53/53 已归档在 V2 资产库**（legacy artifact，category=`structured_graph`，`original_file_base64` 保存原文，可按 `source.path` 精确匹配） | **53/53** | `dish / device_type / ingredients / tags / phases / abstracts / steps`；53 道层级均完整：159 phases、190 abstracts、294 steps、267 tags、432 ingredients | `device_type`：robot 29、steam_roast 17、缺失 7（不影响图谱层级）；这是旧版 L0–L4 的唯一真实依据 |
| ② 当前 V2 图谱投影 | `graph_projections` + `var/graph-demo/assets/graph/**`；由 V2 process 资产经 `recipe-graph-projector v2.6.0` 派生 | **47/53** | 节点标签 `Recipe/Action/Hyperedge/Ingredient/State/StandardFunction`；关系 `PERFORMS/HAS_INGREDIENT/OUTPUT/DEFINED_BY/HAS_STEP/HAS_STANDARD_FUNCTION/DEPENDS_ON/IMPLEMENTS/INPUT`；`StandardFunction.level`（L2/L4）是功能粒度标注，**不是**旧版展示层级 | 缺 6 道（同 §2.2）；全库 48 道有投影（含范围外 1 道：`dish_运行验收专用20261217清炒西葫芦`），投影记录 49 行（`冬笋炒肉丝` 有 2 个版本） |
| ③ 当前 Standard Process 资产 | `assets` 中 `process` 资产（active valid） | **47/53** | 每道 1 个 process 资产；`layers.process` 为 true | 缺 6 道（名单见 §2.2）；全库 48 个 process 资产（47 + 范围外 1）；另有 2 个 legacy 归档旧工艺文件（酸辣土豆丝、青椒炒肉丝，仅作恢复参考，不计入当前有效工艺） |
| ④ BTBU 执行资产 | `assets` 中 `artifact` 且 `device_id=btbu_robot`，当前有效版本（非 `source_variant`、status=valid） | **29/53** | artifact payload 为 `calls[] / warnings[] / unsupported[] / lead_time_changes[]` | 缺 24 道；另有 legacy 归档的旧设备执行文件覆盖 30 道（历史来源，不是当前有效 V2 执行资产，不混计） |
| ⑤ Midea 执行资产 | `assets` 中 `artifact` 且 `device_id=midea_steam_roast`，当前有效版本 | **20/53** | artifact payload 为 `cooking_workflow[] / warnings[]`（含人工确认步骤与函数来源字段） | 缺 33 道；无当前有效资产覆盖 6 道缺工艺菜谱 |

补充：资产库总资产 1621（recipe 267 / process 48 / artifact 1306）；`video` 资产 0 条，`video_recipe_link` 0 行。

### 2.2 47 道已有工艺与 6 道缺失工艺的实际对应

- 47 道有标准工艺的菜谱，与 47 道有 V2 图谱投影的菜谱是**同一批**（process = 1:1 对应 projection 的来源）。
- 以下 6 道同时缺失标准工艺与 V2 图谱投影，`status=legacy`；但 6 道的**原始图谱文件已归档在 V2（①覆盖 53/53）**，且 6 道均有旧 `intermediate/01–04` 中间产物与 V2 已有 refined 层（可由真实 Compiler/工艺接口尝试恢复）：

| 菜谱 | 缺 process | 缺 V2 投影 | 旧中间产物 | 旧 `graph_data/process` | 旧 `standard_process` | 旧设备执行文件 |
| --- | --- | --- | --- | --- | --- | --- |
| 宫保鸡丁 | 是 | 是 | 01–04 齐全 | 有 | 无同名 | 无当前有效 |
| 番茄炒鸡蛋 | 是 | 是 | 01–04 齐全 | 有 | 无同名 | 无当前有效 |
| 联调验证鸡肉土豆炖菜20261028B | 是 | 是 | 01–04 齐全 | 有 | 无同名 | 无当前有效 |
| 西红柿炒鸡蛋 | 是 | 是 | 01–04 齐全 | 无 | 无同名 | 无当前有效 |
| 酸辣土豆丝 | 是 | 是 | 01–04 齐全 | 无 | 有 `dish_酸辣土豆丝_standard.json` | 旧 btbu / midea 文件有 |
| 青椒炒肉丝 | 是 | 是 | 01–04 齐全 | 有 | 有 `dish_青椒肉丝_standard.json`（名称略异） | 旧 btbu / midea 文件有 |

### 2.3 覆盖关系说明（避免混淆）

| 指标 | 数值 | 说明 |
| --- | --- | --- |
| 53 道原始图谱文件 | 53/53 | 已归档，只读可用；不依赖 process |
| 标准工艺文件（当前有效） | 47/53 | 缺 6 道；与 V2 投影缺失完全重合 |
| V2 图谱投影（当前有效） | 47/53 | 由 process 派生；不等同于原始图谱文件覆盖 |
| BTBU 执行资产（当前有效） | 29/53 | 独立于工艺覆盖；有工艺不等于有执行资产 |
| Midea 执行资产（当前有效） | 20/53 | 独立于工艺覆盖；6 道缺工艺菜谱当前均无两类有效执行资产 |

**结论**：不得用“工艺 47/53”推导“设备执行 47/53”，也不得用“原始图谱 53/53”推导“V2 投影 53/53”；三类分别展示、分别标记。

---

## 3. 能力边界与真实性口径

### 3.1 视频转菜谱：能力逐项核对

| 能力项 | V2 当前实际状态 | 本轮实现 | 使用现有代码 / 新增 | 真实性约束 |
| --- | --- | --- | --- | --- |
| 视频上传 | 无 `/api/videos` 路由、无文件存储；仅 schema 预留 `AssetKind=video` | 新增 `POST /api/videos`（multipart，校验类型/大小），二进制存 `var/graph-demo/videos/`，元数据登记为 `AssetKind=video` 资产 | 新增（复用现有资产库与 `video_recipe_link` 表） | 只接受真实文件；返回真实 `video_id` |
| 视频播放 | 无文件流接口 | 新增 `GET /api/videos/{video_id}/file`（支持 Range、正确 Content-Type） | 新增 | 文件不存在返回 404，不伪造资源 |
| 视频与菜谱关联 | `video_recipe_link(video_asset_id, recipe_asset_id, status, created_at)` 存在但 **0 行**，无 API；`status` 现有约束为 `unlinked / pending / linked` | 新增绑定接口（`POST /api/videos/{id}/bind`，目标菜谱必须在 53 白名单内，写 `status='linked'`，同键存在则更新）与**明确解绑接口**（`POST /api/videos/{id}/unbind`，将对应行置 `status='unlinked'`，保留关联行不物理删除；省略 `recipe_id` 时解绑该视频全部 `linked` 行）；绑定状态以 `video_recipe_link.status='linked'` 为唯一事实源，不依赖边表删除 | 新增（复用现有 `video_recipe_link` 表） | 范围外菜谱拒绝（403 `out_of_scope`）；解绑后立即从“已绑定菜谱”与视频库显示移除且持久；重复解绑幂等（已是 `unlinked` 返回 200 不重复写）；不新增 DELETE 路由 |
| 视频逻辑归档 | 无接口 | 新增 `POST /api/videos/{id}/archive`：资产元数据标记归档（`archived_at`），默认列表不返回；已归档视频不可播放/绑定/解绑（409）；不物理删除文件与资产 | 新增 | 归档非删除，可按同一接口约定恢复（如未来需要）；本轮界面只提供归档 |
| 视频内容理解（帧提取/ASR/视觉识别） | **不存在**：后端依赖仅 `httpx/jsonschema/fastapi/uvicorn/pydantic`，无 ffmpeg/opencv/whisper/ASR；旧前端 `parseVideoToRecipe` 明确抛错“视频解析接口尚未由后端实现；当前不能调用 POST /api/video/parse”；旧 20260707 工程亦无实现 | **不实现**；`GET /api/videos/capabilities` 返回 `understand:false`；页面展示能力未接入说明 | 扩展位保留，不新增假引擎 | 不显示识别进度/百分比/置信度/模拟识别结果 |
| 根据视频生成菜谱 | **不存在**；文字 Compiler 仅接受 `structured_json / text / markdown`（`POST /api/recipes`、`/raw`），不能接收视频 | **不实现**；`POST /api/videos/{video_id}/convert` 固定返回 501 `capability_unavailable`，不创建任务、不写假进度 | 扩展位保留 | 不得把文字 Compiler 包装成“视频理解”；不得用旧 mock 四案例冒充结果 |
| 菜谱细化与保存 | **存在真实能力**：`POST /api/recipes`（文本/结构化编译）、`POST /api/recipes/{id}/raw`、`POST /api/recipes/{id}/refined`、任务状态/SSE `/api/jobs/*`；仅对已有菜谱或结构化文本生效 | 视频转菜谱页右侧结果区只展示“已绑定菜谱”的真实 canonical/refined 内容；提供“前往菜谱编辑/细化”入口调用现有真实接口（用户手动编辑文本/结构化内容） | 复用现有 | 不把这些结果标为“由视频自动生成”；细化页签仅在真实 refined 层存在时可用 |

**页面实际交付**（“视频转菜谱”）：恢复旧版布局外壳（样本条 + 左视频面板 + 右菜谱结果/操作区），数据全部来自真实视频接口与 53 道真实菜谱；`convert` 按钮禁用并展示“视频理解能力未接入”的能力说明；接口 501 不产生假任务。旧版“烹饪大师复刻”仍为独立占位路由，不做业务。

### 3.2 图谱：数据来源、结构与层级映射

#### 数据源 A：旧版原始图谱（真实 L0–L4 唯一依据）

- 文件：53 个 `dish_*_graph.json`，已在 V2 资产库归档（§2.1①），无需复制或修改旧资产。
- 结构：`dish{dish_id,name}`、`tags[{dimension,value}]`、`phases[{name,ord,description}]`、`abstracts{phaseOrd:[{name}]}`、`steps{abstractId:[{step_id,name,actions,times,depends_on,input_state,output_state}]}`、`ingredients`。
- 层级映射（与旧版 `DynamicProcessGraph` 的 L0–L4 完全对应）：

| 层级 | 真实来源 | 节点/边 |
| --- | --- | --- |
| L0 菜品 | `dish` | 1 个菜品节点 |
| L1 标签 | `tags[]` | 菜品 → 标签（层级边） |
| L2 阶段 | `phases[]` | 菜品 → 阶段（层级边） |
| L3 抽象步骤 | `abstracts[phase.ord]` | 阶段 → 抽象步骤（层级边） |
| L4 具体步骤 | `steps[abstractId]` | 抽象步骤 → 步骤（层级边）；`depends_on` → 步骤间“下一步”边 |

- 判定规则：`tags/phases/abstracts/steps` 四项均存在时才按 L0–L4 展示；任一层缺失时页面标注“层级信息缺失：缺 xxx 层”，不补造节点或边。当前 53/53 原始图谱层级完整。
- 读取方式：新增只读接口 `GET /api/recipes/{recipe_id}/legacy-graph`，从 V2 已归档 legacy artifact（`category=structured_graph` 且 `source.path` 指向 `.../graph_data/json/dish_<名>_graph.json`）读取原文并返回；响应带 `source_path / source_sha256 / complete_layers / missing_layers`。若归档缺失或解析失败，返回明确缺失标记，不生成替代数据。

#### 数据源 B：V2 图谱投影（独立保留）

- 47/53 道有真实投影，来源为 V2 process（`RecipeProjector`），节点/关系结构见 §2.1②。
- 展示定位：作为“V2 关系投影 / 通用关系图”独立页签或视图保留，不冒充旧版 L0–L4；`StandardFunction.level`（L2/L4）仅为功能粒度，不映射为旧版展示层。
- 缺失处理：6 道无投影时显示“V2 图谱投影缺失（待补齐）”；原始图谱页签仍可用（A 覆盖 53/53）。P1 可尝试通过真实 `POST /process` + `POST /graph/project` 补齐，失败保持缺失标记。

#### 展示规则

- 默认/首屏按旧版呈现“旧版分层图谱（L0–L4，来源：原始图谱 JSON）”；用户可切换查看“V2 关系投影（47/53）”。
- 节点/关系数与对应数据源逐项一致；不因布局过滤丢弃节点，不凭空生成节点/关系/层级。
- 交互按旧版：缩放（按钮/滚轮）、拖动平移、复位、全屏 lightbox（Esc/遮罩关闭）、下载 SVG、L0–L4 节点展开/收起（按真实层级边折叠/展开）。

### 3.3 执行中心：四类语义分别落地

| 语义类别 | V2 当前状态 | 本轮方案 | 接口/状态 | 真实性约束 |
| --- | --- | --- | --- | --- |
| 执行方案生成 | **已有真实能力**：`POST /api/recipes/{id}/execution` 调用真实 BTBU/Midea Adapter，返回 artifact；`GET /assets` 可查看已有产物；覆盖 29/53（btbu）、20/53（midea） | 保留并接入旧版布局：选择菜谱/设备/版本 → 加载已有或真实生成执行工艺 → 展示步骤/函数/警告 | 复用现有 `/api/recipes/{id}/execution`、`/process`、`/assets` | 只展示 API 返回的真实产物；无产物显示“尚未生成”，生成必须走真实 Adapter |
| 人工确认 | `requires_review` 已由真实字段计算（含 `unsupported`/`warnings`/`requires_confirmation`）；前端有警告勾选交互；无后端持久化 | 界面保留警告核对勾选；创建任务后把“已核对警告”作为真实动作事件写入 `execution_task_events`（仅记录人工动作，不改变设备能力/可执行性） | `execution_task_events`（新增，随任务表） | 不把“勾选确认”写成“审核通过/可执行/已下发” |
| 任务记录 | **不存在**：无任务表、无任务 API、无历史接口 | 新增最小表 `execution_tasks`（可受控更新的任务状态摘要表）与 `execution_task_events`（严格只追加的历史事件表）；接口：`GET/POST /api/execution-tasks`、`GET /api/execution-tasks/{id}`、`POST /api/execution-tasks/{id}/artifact`（关联/生成真实执行文件）、`POST /api/execution-tasks/{id}/acknowledge`（记录人工核对）、`POST /api/execution-tasks/{id}/wait-for-device`（确认满足条件后进入等待设备接入）、`POST /api/execution-tasks/{id}/cancel`；状态仅 `prepared / waiting_device / cancelled` | 新增（只加表，不改旧表） | 事件只记录真实动作（创建/加载或生成文件/确认/转入等待设备/取消）；状态与事件同事务一致；不自动推进；无假日志 |
| 真实设备派发 | **不可用**：`/api/devices` 返回 `dispatch_available:false`，无设备连接与下发通道 | **不实现派发**；开始执行按钮禁用/隐藏并明确“真实设备未连接，指令未开放”；任务停在 `waiting_device` | 无下发接口 | 任何位置不得出现“已执行/执行完成/设备运行中/已下发”状态；不写成功假状态 |

### 3.4 execution_tasks 与 execution_task_events 数据一致性设计

**两张表的性质定义（严格区分）**

| 表 | 性质 | 允许的写操作 | 禁止的写操作 |
| --- | --- | --- | --- |
| `execution_tasks` | **可受控更新的任务状态摘要表**（不是 append-only 表） | 仅由任务服务在状态机允许的迁移中更新 `status`、`artifact_asset_id/revision`、`warnings_acknowledged`、`requires_review`、`updated_at`；每次更新与对应事件写入同一事务 | 禁止任意字段覆盖（`recipe_id`/`device_id`/`task_id`/`created_at` 创建后不可改）；禁止跳过状态机改 `status`；禁止直接改库脚本更新 |
| `execution_task_events` | **严格只追加的历史事件表**（append-only） | 仅 `INSERT`（由任务服务在同一事务内随状态/动作写入） | 禁止 UPDATE / DELETE（服务层无可变方法 + DB 触发器 `RAISE(ABORT,'execution_task_events is append-only')`）；禁止补写与真实动作不符的事件 |

**表结构（两张均为本轮新增表，`CREATE TABLE IF NOT EXISTS`，不改旧表；其中仅 `execution_task_events` 为 append-only，`execution_tasks` 为可受控更新表）**

- `execution_tasks`：`task_id TEXT PRIMARY KEY`（服务端生成）、`recipe_id TEXT NOT NULL`（创建时必须在 53 白名单）、`device_id TEXT NOT NULL`（必须是真实 Adapter 设备）、`process_asset_id TEXT` / `process_revision INTEGER`（创建时引用的真实 Standard Process）、`artifact_asset_id TEXT` / `artifact_revision INTEGER`（已加载/已生成的真实执行方案）、`requires_review INTEGER NOT NULL DEFAULT 0`（取自 artifact 真实字段快照）、`warnings_acknowledged INTEGER NOT NULL DEFAULT 0`（仅对当前 `artifact_asset_id + artifact_revision` 有效）、`status TEXT NOT NULL CHECK (status IN ('prepared','waiting_device','cancelled'))`、`created_at`、`updated_at`。
- `execution_task_events`：`event_id INTEGER PRIMARY KEY AUTOINCREMENT`、`task_id TEXT NOT NULL REFERENCES execution_tasks(task_id)`、`event_type TEXT NOT NULL CHECK (event_type IN ('created','artifact_loaded','artifact_generated','warnings_acknowledged','waiting_device_declared','cancelled'))`、`payload_json TEXT NOT NULL`（真实动作参数：`warnings_acknowledged` 事件载荷必须包含 `artifact_asset_id` 与 `artifact_revision`；`waiting_device_declared` 事件载荷包含 `artifact_asset_id`、`artifact_revision` 与所依据的 `warnings_acknowledged` event_id；其余事件含对应真实引用）、`created_at`。

**任务操作接口（全部遵循同一事务一致性规则）**

| 接口 | 请求与真实数据校验 | 状态约束与写入（同一事务） |
| --- | --- | --- |
| `POST /api/execution-tasks` | 校验 `recipe_id` ∈ 53 白名单（否则 403 `out_of_scope`）、`device_id` 为真实 Adapter 设备且 `adapter_available=true`（否则 422）、引用的 process 真实存在且属于该菜谱 | 插入 `execution_tasks`（`status='prepared'`，artifact 可空）+ 插入 `created` 事件；返回任务详情 |
| `POST /api/execution-tasks/{id}/artifact` | 两类模式，均只接受真实执行文件：① 关联已有：请求 `{artifact_asset_id, artifact_revision}`，服务端校验该 artifact 真实存在、revision `valid`、`natural_keys.recipe_id == task.recipe_id`、`natural_keys.device_id == task.device_id`，否则 422；② 生成后关联：请求 `{generate: true}`，服务端调用真实 Adapter 路径（与 `POST /api/recipes/{id}/execution` 相同，不新建假产物），按真实结果 `HIT` 复用既有产物或 `MISS` 新生成。**事务边界**：`generate` 的真实 Adapter 生成与产物持久化在任务关联事务**之外先行完成**（产物属于独立资产事务）；随后再开启任务关联事务。若任务关联事务失败，已持久化的真实 artifact **不回滚、不删除**，保留为未关联的有效资产，可后续重新 `POST .../artifact` 关联；任务侧因事务回滚保持原引用/空引用且不残留半写字段，绝不允许出现“任务已写入 artifact 引用但无对应事件”。 | 仅当任务 `status='prepared'` 合法（`waiting_device`/`cancelled` → 409）；同一事务内 `UPDATE execution_tasks` 写入 `artifact_asset_id/revision` 与 `requires_review` 真实快照 + 插入事件：关联已有（或 `generate` 的 `HIT` 复用）写 `artifact_loaded`，新生成写 `artifact_generated`。**人工确认继承规则**：提交与当前任务相同的 `artifact_asset_id + artifact_revision` 时幂等返回 200（不重复追加事件、**不重置** `warnings_acknowledged`）；更换为不同 artifact（含同 asset 不同 revision 或 `generate: true` 产生新产物/换绑另一版本）时，同事务内将 `warnings_acknowledged` **重置为 0**、`requires_review` 按新 artifact 真实字段重算，并写入对应 `artifact_loaded`/`artifact_generated` 事件；若新 artifact `requires_review=1`，必须重新 `acknowledge` 才能进入 `waiting_device`。任一步失败整体回滚（任务表与事件表都不落半写状态） |
| `POST /api/execution-tasks/{id}/acknowledge` | 仅当任务 `status='prepared'`、存在真实 artifact 且当前 artifact 的 `requires_review=1` 时合法（`cancelled`/`waiting_device` → 409；无 artifact 或 `requires_review=0` → 409/422）；`warnings_acknowledged` 针对当前任务关联的 artifact | 原子插入 `warnings_acknowledged` 事件（载荷必含当前 `artifact_asset_id`、`artifact_revision`）并置 `warnings_acknowledged=1`；**不改 `status`**；同一 `artifact_asset_id + artifact_revision` 重复调用幂等返回 200 不重复追加；不代表审核通过/可执行/已下发 |
| `POST /api/execution-tasks/{id}/wait-for-device` | 真实数据校验：任务 `status='prepared'`（已是 `waiting_device` 幂等返回 200 不重复写事件；`cancelled` → 409）；必须已有真实 `artifact_asset_id` 且对应 revision 仍有效（否则 409 `artifact_required`）；若 `requires_review=1`，必须存在**针对当前任务关联 artifact** 的 `warnings_acknowledged` 事件且其载荷 `artifact_asset_id + artifact_revision` 与任务当前引用一致、`warnings_acknowledged=1`，否则 409 `acknowledgement_required`（换过 artifact 而未重新确认即属此情形）；`device_id` 仍须为真实 Adapter 设备 | 原子 `UPDATE execution_tasks SET status='waiting_device'` + 插入 `waiting_device_declared` 事件（载荷记录当前 `artifact_asset_id`、`artifact_revision` 与所依据的已确认事件 event_id）；响应固定 `dispatch_available:false`、`device_connected:false`，前端文案固定“等待设备接入”；**不代表已下发、不产生任何设备指令、不启动执行** |
| `POST /api/execution-tasks/{id}/cancel` | 任务存在即可；已是 `cancelled` 幂等返回 200 不重复追加事件 | 对 `prepared` / `waiting_device` 合法：原子 `UPDATE status='cancelled'` + 插入 `cancelled` 事件，终态；取消后 `acknowledge` / `artifact` / `wait-for-device` 均 409；取消不删除任何 artifact/资产、不产生负向设备指令 |

**一致性不变量（服务层 + 数据库层双保险）**

| 规则 | 实现 |
| --- | --- |
| 事件只追加 | 事件表没有更新/删除方法；`schema.sql` 对 `execution_task_events` 建 `BEFORE UPDATE` / `BEFORE DELETE` 触发器 `RAISE(ABORT,'execution_task_events is append-only')`，即使误写 SQL 也无法篡改历史 |
| 状态与事件严格同事务 | `execution_tasks` 的任何变更（创建、关联 artifact、人工确认、进入 waiting_device、取消）都在同一 SQLite 事务（`BEGIN IMMEDIATE`）内完成：先 `UPDATE ... WHERE task_id=? AND status=?` 乐观校验旧状态，成功后再 `INSERT` 唯一对应事件；任一步失败该事务整体回滚；代码中不暴露任何绕过服务方法直接写 `execution_tasks.status` 的路径；不允许出现“状态已变但无事件”“有事件但状态/字段未变”或“事件与状态不匹配” |
| artifact 持久化与任务事务的回滚边界 | 真实 Adapter 生成 artifact 的资产库事务先独立提交，**不属于**任务关联事务：若 Adapter 已生成并持久化 artifact 而后续任务关联事务失败，该 artifact 保持存在且有效，作为未关联资产保留，不删除、不视为已回滚；任务侧事务回滚后保持原 artifact 引用（或空引用），无新事件、无半写字段；后续可通过 `POST /api/execution-tasks/{id}/artifact` 以真实 `artifact_asset_id + artifact_revision` 重新关联。反之，任务侧成功写入 `artifact_asset_id/revision` 的同一事务内必已写入对应的 `artifact_loaded` 或 `artifact_generated` 事件，绝不允许“任务已关联 artifact 但无对应事件”；任务事务失败也不得反向删除已持久化的真实 artifact |
| 状态机封闭 | `prepared → waiting_device`（仅 `wait-for-device`，事件 `waiting_device_declared`）；`prepared → cancelled`、`waiting_device → cancelled`（`cancel`，事件 `cancelled`）。`cancelled` 为终态；**不存在** `running / dispatched / completed / succeeded / failed` 状态，也无自动流转任务（无定时/后台推进器） |
| `waiting_device` 语义 | 仅表示“存在真实执行文件并完成必要人工确认，当前**等待设备接入**”，**不是**执行中、不是已下发；仅由 `wait-for-device` 接口进入；接口响应恒带 `dispatch_available:false`、`device_connected:false`，前端据此只显示“等待设备接入”等待态并禁用开始执行按钮 |
| 人工确认只记事实与继承规则 | 确认事件仅对当时任务关联的 artifact 有效：`warnings_acknowledged` 事件载荷必含 `artifact_asset_id` 与 `artifact_revision` 并写入摘要字段；不改变 `status`，不把“勾选确认”写成“审核通过/可执行/已下发”。任务更换为不同 artifact 时同事务重置 `warnings_acknowledged=0`（旧确认不可继承），新 artifact 若 `requires_review=1` 必须重新确认；重复提交同一 artifact（同 asset+revision）幂等，不重置确认；`wait-for-device` 校验确认事件与任务当前 artifact 引用完全一致 |
| 取消语义 | 对已 `cancelled` 任务幂等返回且不重复追加事件；取消后其余写接口返回 409；不删除 artifact/资产、不下发指令 |
| 创建前置校验 | `recipe_id` ∈ 53 白名单（否则 403 `out_of_scope`）；`device_id` 真实 Adapter 设备（否则 422，不创建“空壳任务”）；引用的 process/artifact 必须真实存在且匹配任务菜谱/设备 |
| 只读派生 | 任务详情接口返回 `status`、`events[]`（按 `event_id` 升序）、`artifact_ref`、`warnings`（来自 artifact 原文）、`dispatch_available:false`；对外不提供任何把状态写成成功或下发中的字段；历史列表仅由 `execution_tasks` 真实行生成 |
| 回滚/清理 | 本轮不提供删除任务接口；如需重置可回退新增表（仅包含本轮之后产生的真实记录）或停用相关路由，不影响既有资产表 |

### 3.5 device_profiles 展示档案与真实 Adapter 设备的边界

**两类对象必须严格区分**

| 维度 | 真实 Adapter 设备 | `device_profiles` 展示档案 |
| --- | --- | --- |
| 来源 | `src/cooking/devices/service.py` 的硬编码 Adapter 注册（`btbu_robot`、`midea_steam_roast`）与 `/api/devices` 派生输出 | 新增表 `device_profiles`，仅存储展示层：`profile_id`（PK）、`source`（`adapter` / `manual`）、`device_id`（仅 `source='adapter'` 覆盖项有值，指向真实设备；`source='manual'` 为 NULL）、`display_name / device_type / category / status_label / capabilities_json / notes / archived_at` |
| ID 生成机制 | 真实设备 ID 为固定的 `btbu_robot`、`midea_steam_roast`，不由档案接口创建 | 手动新增档案由**服务端**生成唯一 `profile_id`：`dp_<uuid4hex>`（如 `dp_9f2c...`），写入 `source='manual'`、`device_id=NULL`；客户端请求体中的 `profile_id`/`source`/`device_id`/`adapter_available`/`dispatch_available` 字段一律忽略或 422，不接受前端指定或复用 ID；编辑与归档只按服务端返回的真实 `profile_id` 寻址（不存在 404）；`profile_id`、`source` 创建后不可修改 |
| 隔离保证 | 手动档案不在 Adapter 注册表（`devices/service.py` 只认两个固定 Adapter，无任何由 `device_profiles` 注册 Adapter 的代码路径） | 手动档案绝不进入 Adapter 注册表、`/api/recipes/{id}/execution` 设备映射、执行任务 `device_id` 校验白名单或执行中心设备选择器；仅在设备库展示与管理界面出现 |
| 是否可执行 | 由真实 Adapter 与 Compiler 决定，本轮 `dispatch_available` 一律 false，仅支持执行方案生成 | **不可执行**：不参与 `/api/recipes/{id}/execution`、不参与执行任务创建、不进入执行中心设备选择器 |
| `adapter_available` | 对两个真实 Adapter 设备恒为 `true`（只读派生）；其他档案恒为 `false` | 请求体中出现 `adapter_available` 字段一律忽略/422，禁止通过档案编辑改 true |
| `dispatch_available` | 本轮真实 Adapter 设备亦为 `false`（无设备连接与下发通道） | 恒为 `false`；档案接口不接受该字段写入 |
| 新增档案默认值 | — | 新记录默认 `adapter_available=false`、`dispatch_available=false`、界面徽章“未适配档案·不可执行” |
| 编辑能力 | 不修改 Adapter 能力定义、不改变 `/api/devices` 的 `adapter`/`dispatch_available` 字段语义 | 可编辑名称/类型/类别/状态标签/能力标签/备注；按 `profile_id` 寻址：`POST /api/devices/profiles`（创建，返回 `profile_id`）、`PATCH /api/devices/profiles/{profile_id}`、`POST /api/devices/profiles/{profile_id}/archive`（逻辑归档，无 DELETE）；真实 Adapter 设备的展示覆盖档案同样以 `profile_id` 寻址，`source='adapter'` 且绑定 `device_id` |
| 合并读取 | `GET /api/devices` 返回真实设备项（`source="adapter"`，字段为真实派生值）并附加其展示档案覆盖（名称/备注等展示字段）；`GET /api/devices/profiles`（或 `?include_profiles=true`）返回全部档案，含手动新增的 `source="manual"` 条目（带服务端生成的 `profile_id`） | 同左；合并只覆盖展示字段，**绝不覆盖** `adapter_available/dispatch_available` 的真实值 |

约束落地：① `/api/devices` 输出新增 `adapter_available`、`dispatch_available`（均真实派生）、`profile`（展示覆盖）；② 手动新增档案不出现在执行中心/工艺查询的设备选择器中，设备库卡片明确显示“未适配档案·不可执行”；③ 对设备执行函数的展示仍只来自真实 Adapter 元数据与真实 artifact，不为手动档案生成假函数清单；④ 验收负向用例：通过档案接口提交 `adapter_available=true` 被拒绝或忽略且输出仍为 false，提交自定义 `profile_id` 被忽略且返回服务端生成的 ID，手动档案在 `/api/recipes/{id}/execution` 或任务创建中使用返回 422/404。

### 3.6 设备库监控指标真实性口径

旧版设备库监控区（`device-monitor` 4 卡）与卡片内“运行状态条/温度”在原项目是前端写死的模拟值。V2 没有任何设备遥测、心跳、运行状态或温度采集接口（`/api/devices` 仅返回静态注册与适配信息，`dispatch_available=false`）。本轮**保留旧版监控区四卡视觉结构**，但每个指标按真实来源逐项定义：

| 监控项（旧版位置） | 真实来源核查 | V2 本轮展示规则 |
| --- | --- | --- |
| 在线设备（`device-monitor` 卡 1） | **无**在线心跳/遥测接口；`/api/devices` 返回的设备数量是“已注册/适配设备数”，不能代表在线 | 显示 **“暂无数据”** + 副注“未接入设备在线状态接口”；不得用注册数、适配数或设备总数填充；不得显示“2 台在线”或在线徽章 |
| 忙碌设备（卡 2） | **无**设备运行/占用状态接口，无真实任务下发 | 显示 **“暂无数据”** + 副注“未接入设备运行状态接口”；不得根据任务记录/选中设备猜测忙碌数 |
| 维护设备（卡 3） | **无**维护状态上报接口；`device_profiles.status_label` 只是人工展示标签，不是设备状态 | 显示 **“暂无数据”** + 副注“未接入维护状态接口”；不以手动档案标签充当统计值（标签仅在卡片说明区展示并标注“手动档案标注，非设备上报”） |
| 能力标识（卡 4） | 真实静态来源：Adapter 注册表的能力定义（BTBU 取料/翻炒/装盘等、Midea 蒸制/烘烤/保温等，来自 `devices/btbu.py`、`devices/midea.py` 与 `/api/devices` 派生字段） | 可显示真实静态值：已适配设备数（=真实 Adapter 设备数）或能力标签集合，副注“静态注册能力，非实时状态”；不随“在线”语义使用 |
| 设备卡片内“运行状态/温度”条（旧版模拟行） | **无**任何遥测数据源 | 保留行位但显示 **“暂无数据（遥测未接入）”**；不显示具体温度、不显示“运行中/空闲/离线”；不渲染进度条假值 |
| 设备在线/离线状态徽章（旧版卡片 `Badge`） | **无**在线状态来源 | 仅可显示真实静态适配状态：`adapter_available=true` → “已适配·未连接”（明确不是在线）；`adapter_available=false` → “未适配档案·不可执行”；不得出现“在线/运行中/已连接设备” |

统一口径：**Adapter 注册/适配状态 ≠ 设备在线状态**；`adapter_available` 只表示“存在真实适配实现（可生成执行方案）”，`device_connected`/在线/忙碌/维护/温度均为无来源指标，页面与接口统一返回 `null` 并显示“暂无数据”。后端 `GET /api/devices` 不为上述遥测项返回任何伪造字段（可显式返回 `online: null, temperature: null, runtime_status: null` 并在 UI 显示“暂无数据”）。验收以页面 DOM/接口响应中不存在模拟数字、固定温度、在线计数为通过。

---

## 4. 四阶段实施计划

### 4.1 阶段总览

| 阶段 | 名称 | 依赖 | 主要交付 | 退出条件 |
| --- | --- | --- | --- | --- |
| 1 | 数据范围与资产基础 | 无 | 53 白名单与范围守卫；资产覆盖基线报告；6 道工艺/投影恢复结果；旧图谱只读接口 | 范围外不可见且数据零改动；五类资产覆盖与标记明确；legacy graph 53/53 可读 |
| 2 | 旧版视觉与管理区复刻 | 阶段 1 | 视觉基座与壳层；首页；管理区四库（菜谱/视频/工艺文件/设备）；视频与工艺文件/设备档案接口 | 首页与四库达到视觉验收；视频真实上传播放绑定；工艺文件库覆盖 53 状态；保留审核/版本/导入 |
| 3 | 用户功能区复刻 | 阶段 1、2 | 视频转菜谱、流程查询、工艺查询、执行中心；智能问答/烹饪大师复刻占位；执行任务最小接口 | 四页按旧版布局与真实数据可用；图谱双源正确；执行无假成功；占位无业务 |
| 4 | 整体交付 | 阶段 1–3 | 集成验收、截图/尺寸对照、回归、真实性审计、交付文档 | 全部验收项通过；旧项目与范围外数据未改；文档与证据齐备 |

### 4.2 阶段 1：数据范围与资产基础

**目标**：以只读白名单把业务范围收敛到 53 道；在不改旧数据的前提下建立资产基线；恢复 6 道缺失工艺/投影（失败明确标记）；提供旧版原始图谱只读读取能力。

- **需要修改的文件**
  - 后端：`src/apps/api/main.py`（范围守卫依赖、`/api/recipes` 过滤、范围外 404、新只读路由挂载）；`src/cooking/graph/service.py`（如需复用投影读取辅助，不做行为破坏）。
  - 测试：现有 `tests/` 中涉及全量 264 条的 API 用例仅在 fixture 显式关闭范围开关处兼容（不删断言）。
- **需要新增的文件**
  - `config/scope_53.json`（53 个 recipe_id 白名单；来自旧 `graph_data/json` 文件名，固化快照）。
  - `src/cooking/scope.py`（白名单加载、`in_scope`、`ensure_in_scope`、开关）。
  - `src/cooking/graph/legacy.py`（从已归档 `structured_graph` legacy artifact 读取并解析旧图谱，计算 `complete_layers/missing_layers`；只读）。
  - `docs/audit/V2-11_DATA_RECOVERY_REPORT.md`（五类资产覆盖矩阵、6 道恢复来源/结果/缺失字段/证据、范围外 211 条未改动证明）。
  - `tests/test_scope_53.py`（白名单、404、范围外数据不变）。
- **前后端接口**
  - 既有接口修改：`GET /api/recipes` 默认返回 53；所有菜谱作用域接口对范围外 `recipe_id` 返回 404；`GET /api/graph/find`、`GET /api/reviews` 列表按白名单过滤；`GET /api/recipes` 其余查询参数语义不变。
  - 写接口范围守卫（§1.4）：`POST /api/recipes`、`POST /api/jobs`（含批量导入逐份调用与 Agent 触发路径）在落库前校验解析出的 `recipe_id` ∈ 53，否则拒绝（403 `out_of_scope`）或 job `failed`，不产生任何 recipe/revision/blob；范围外 `recipe_id` 的 `/raw`、`/refined`、`/process`、`/graph/project`、`/execution`、`/soft-delete`、`/restore`、`PATCH` 返回 404；不再有任何路径可新建范围外菜谱。
  - 新增：`GET /api/recipes/{recipe_id}/legacy-graph` → `{recipe_id, source_path, source_sha256, graph, complete_layers, missing_layers}`（只读；无归档或解析失败返回 404/明确缺失结构）。
  - 6 道恢复使用现有真实接口：`POST /api/recipes/{id}/process`、`POST /api/recipes/{id}/graph/project`（只追加新 revision；失败不写假数据）。
  - 无 DELETE 路由。
- **实际交付结果**
  - 生效的只读 53 范围过滤（数据库、原资产、范围外 211 条完全未改动；开关可逆）。
  - 资产基线：五类覆盖数字与名单（§2）固化到恢复报告。
  - 6 道菜谱工艺与投影逐道处置结果：成功者为真实编译/生成的新 revision；失败者标 `missing/incomplete` 并列出原因。
  - 53/53 道 `legacy-graph` 可读取原始分层数据。
- **主要验收标准**
  - `GET /api/recipes` 长度 = 53 且 id 集合与 `config/scope_53.json` 完全一致；直接访问范围外菜谱的详情/process/assets/execution/graph 均为 404。
  - 写接口负向用例（§1.4）：`POST /api/recipes` 提交一道 53 道之外的新菜名内容 → 被拒且资产库 recipe/revision/blob 计数零增长；批量导入一份新菜名文件 → 对应行失败提示范围外、其余文件正常处理、零新增范围外菜谱；对范围外既有菜谱调用 `/raw`、`/process`、`PATCH`、`/soft-delete` → 404 且无变化。
  - 范围外数据守恒：实施前后 `assets/revisions/blob` 中范围外 211 条记录数与文件数完全一致；旧项目 `CulinaryMaster` 零改动。
  - `legacy-graph` 对 53 道均返回成功（或明确缺失），返回的 phases/abstracts/steps/tags 数量与归档原文一致；无合成节点。
  - 6 道缺失工艺/投影：每道有“已恢复且校验通过”或“保持缺失并说明原因”的明确结论，无占位步骤/假版本。
  - 现有 pytest 全量通过（含 `tests/boundary/test_no_destructive_routes.py`）。

### 4.3 阶段 2：旧版视觉与管理区复刻

**目标**：按 `V2-11_VISUAL_PARITY_SPEC.md` 落地旧版设计基座与壳层；恢复首页与管理区四库；补齐视频、工艺文件列表、设备档案三类后端支撑。

- **需要修改的文件**
  - 前端：`frontend/src/style.css`（引入 `legacy.css`、主题 token/字体/壳层/按钮/卡片/徽章；与 V2 既有类名冲突处改用命名空间类）、`frontend/src/main.jsx`（路由与导航：管理区加 `videos`，壳层/首页替换）、`frontend/src/components.jsx`（Badge/Card/Button/Modal/ConfirmDialog/Breadcrumb/Progress/StatCard 对齐旧规格）、`frontend/src/recipes.jsx`（菜谱库 5 统计卡/工具条/3 列竖卡/详情 hero/2 列卡片；保留 `RecipeImportPanel` 导入能力）、`frontend/src/api.js`（新增视频/工艺文件/设备档案封装）、`frontend/src/presentation.js`（真实枚举中文映射）。
  - 后端：`src/apps/api/main.py`（新路由）、`src/cooking/infra/registry/schema.sql`（仅追加 `device_profiles` 表；不改旧表）、`src/cooking/infra/registry/sqlite.py`（视频/链接/设备档案最小读写方法）；`src/cooking/devices/service.py`（读取真实 adapter 能力元数据，不改变生成逻辑）。
- **需要新增的文件**
  - 前端：`frontend/src/legacy.css`（旧版样式抽取，统一作用域并剔除模拟状态类与 `body{min-width}` 强约束中的不合理部分）、`frontend/src/home.jsx`（Hero/TaskLogCard/NumberCard/ResourceGrid/StatusStrip）、`frontend/src/video-library.jsx`、`frontend/src/process-library.jsx`、`frontend/src/device-library.jsx`。
  - 后端：`src/cooking/videos/service.py`（上传/流式播放/元数据/绑定/归档/能力查询）、`src/cooking/process/library.py`（跨菜谱工艺文件汇总与详情，聚合 process/assets/legacy 标记）、`src/cooking/devices/profiles.py`（设备展示档案覆盖层）。
  - 数据：旧版 2 个真实 mp4 与 2 张菜品图复制为 V2 新增样本资产（复制前确认资源可用，不修改旧项目）。
- **前后端接口**
  - 视频：`GET /api/videos`、`POST /api/videos`（multipart）、`GET /api/videos/{id}`、`PATCH /api/videos/{id}`（标题）、`POST /api/videos/{id}/bind`（仅 53 道，写 `video_recipe_link.status='linked'`）、`POST /api/videos/{id}/unbind`（`status='unlinked'`，保留关联行、幂等、不物理删除；可选 `recipe_id` 缺省解绑全部）、`POST /api/videos/{id}/archive`（逻辑归档，非删除）、`GET /api/videos/{id}/file`（Range 播放）、`GET /api/videos/capabilities`（`upload/playback/bind/unbind/archive=true, understand/generate_recipe=false`）。无 DELETE 路由。
  - 工艺文件库：`GET /api/process-files`（53 道范围，支持 q/device/status/recipe_id；条目标记 valid/legacy/missing）、`GET /api/process-files/{recipe_id}`（元信息、步骤/四层、版本列表、设备执行文件清单、原始图谱引用）。发布/归档按钮因后端无状态机而禁用并标注“后端未提供”，不新增假状态机、不新增 DELETE。
  - 设备库：`GET /api/devices` 增加真实派生字段 `adapter_available / dispatch_available / device_type / category / capabilities / functions / static_status`（`static_status` 仅为静态适配状态，如“已适配·未连接”，不是在线状态）并合并展示档案 `profile`；遥测类字段 `online / busy / maintenance / temperature / runtime_status` 一律不返回或返回 `null`（页面显示“暂无数据”）。展示档案接口按 `profile_id` 寻址：`GET /api/devices/profiles`、`POST /api/devices/profiles`（服务端生成 `dp_<uuid4hex>`，`source='manual'`，`device_id=NULL`）、`PATCH /api/devices/profiles/{profile_id}`、`POST /api/devices/profiles/{profile_id}/archive`（逻辑归档）；仅作用于展示档案层，不影响 Adapter。新增档案固定写入 `adapter_available=0`、`dispatch_available=0`，请求体中的 `profile_id/source/device_id/adapter_available/dispatch_available` 忽略或 422；读取时 `adapter_available` 仅由真实 Adapter 注册表派生、`dispatch_available` 恒为 `false`；手动档案绝不进入 Adapter 注册表或执行中心选择器（§3.5、§3.6）。
- **实际交付结果**
  - 旧版视觉基座 + 壳层 + 首页（旧版 Hero/任务日志真实数据/2 张 NumberCard/6 张资源卡/4 格真实状态条/环境说明；保留 V2 真实 `recent-activity` 融入，不恢复“一键启动服务”）。
  - 菜谱库与详情：仅 53 道；5 统计卡真实聚合；3 列竖卡（封面仅 2 道有真实图，其余“暂无图片”）；保留 V2 分类/标签/生命周期/新鲜度筛选与逻辑删除/恢复；详情展示真实四层资产与旧版 hero。
  - 视频库：旧版布局；真实上传/播放/绑定/解绑/预览/逻辑归档闭环；初始有 2 个真实样本（宫保鸡丁、西红柿炒鸡蛋）；无识别进度模拟。
  - 工艺文件库：跨菜谱列表/搜索/状态/详情，53 道全覆盖（47 有效 + 6 缺失标记）；详情含元信息 4 卡、版本、BTBU/Midea 分支、原始图谱 L0–L4 卡（接 P1 接口）。
  - 设备库：旧版展示（2 台真实设备 + 旧版监控区四卡视觉结构 + 能力/ID/状态的静态真实值）+ 展示档案编辑/新增（服务端生成 `profile_id`，新增默认 `adapter_available=false`、`dispatch_available=false`，界面标“未适配档案·不可执行”；设备库列表可见，执行中心设备选择器不出现）；新增/编辑不改变 `/api/devices` 适配器能力；监控区在线/忙碌/维护/温度等无来源指标全部显示“暂无数据”，仅能力标识展示真实静态注册能力（§3.6）。
  - 保留 V2 既有：人工审核 `reviews`、系统配置 `settings`、批量导入 `RecipeImportPanel`、版本查询、真实资产能力。
- **主要验收标准**
  - 视觉：首页、菜谱库、菜谱详情、视频库、工艺文件库、工艺文件详情、设备库的 1440×900 截图与 `measure-old.json` 对照满足 Spec §7.1 全局门槛与 §7.2 对应页面条目（关键尺寸误差 ≤2px、色值 hex 一致、区块顺序一致；保留的 V2 新功能须注明融入位置且不破坏旧布局）。
  - 数据：四库均只出现 53 道内的菜谱；视频绑定范围外被拒绝；工艺文件列表覆盖 53 道且 6 道缺失可见；设备字段与 `/api/devices` 及真实能力定义一致；无在线/温度/识别进度假数据。
  - 设备监控真实性：监控区四卡与设备卡片不存在任何模拟在线数/忙碌数/维护数/温度/运行状态；无来源项文案为“暂无数据”；能力标识为真实静态注册能力并注明“静态注册能力，非实时状态”；适配状态徽章只显示“已适配·未连接”/“未适配档案·不可执行”，不出现“在线/运行中”；接口响应中遥测字段为 `null` 或不存在。
  - 功能：真实 mp4 上传→列表→Range 播放→绑定→解绑→再绑定→逻辑归档闭环通过（解绑后绑定关系持久消失、关联行仍在且 `status='unlinked'`、记录未被物理删除）；绑定范围外菜谱 403；现有审核/配置/导入/版本功能回归通过；无 localStorage/`/__local-services` 调用。
  - 设备档案边界：档案接口无法把 `adapter_available`/`dispatch_available` 改为 true；手动新增档案由服务端生成唯一 `profile_id`、`source='manual'`、忽略客户端传入 ID/source，编辑与归档按真实 `profile_id` 生效、重复/不存在 ID 404；手动档案在 `/api/devices` 与设备库显示未适配/不可执行，执行中心设备选择器、`/api/recipes/{id}/execution` 与任务创建均不接受手动档案设备（422/404）；真实设备 `/api/devices` 能力字段与修改前一致。

### 4.4 阶段 3：用户功能区复刻

**目标**：恢复旧版用户区 5 项中的 4 项真实功能（视频转菜谱、流程查询、工艺查询、执行中心）与 2 项占位入口（烹饪大师复刻、智能问答）；接入真实数据与 API。

- **需要修改的文件**
  - 前端：`frontend/src/main.jsx`（用户导航顺序与路由：`#video-to-recipe` 视频转菜谱、`#graph` 流程查询、`#process` 工艺查询、`#agent` 智能问答占位、`#execution` 执行中心；另保留 `#replication` 烹饪大师复刻占位路由）、`frontend/src/graph.jsx`（旧版 `GraphViewer` 结构、缩放/拖拽/lightbox/下载、双数据源切换）、`frontend/src/process.jsx`（工艺查询/设备分支/函数级展示/警告核对）、`frontend/src/api.js`（任务/图谱/视频能力调用）、`frontend/src/style.css`（用户区官方样式接入 `legacy.css`）。
  - 后端：`src/apps/api/main.py`（执行任务、视频能力/convert 501 路由）、`src/cooking/infra/registry/schema.sql`（仅追加 `execution_tasks`、`execution_task_events` 两表）、`src/cooking/infra/registry/sqlite.py`（任务最小读写）。
- **需要新增的文件**
  - 前端：`frontend/src/video-to-recipe.jsx`（旧版样本条 + 左右工作区；真实视频/绑定菜谱/能力说明；不做模拟识别）、`frontend/src/recipe-display.jsx`（旧版可折叠菜谱输入展示）、`frontend/src/dynamic-process-graph.jsx`（L0–L4 展开/收起，仅用 `legacy-graph` 真实数据）、`frontend/src/execution.jsx`（旧版四段布局：任务准备/当前任务与任务关系/步骤表与侧栏/任务历史）、`frontend/src/placeholders.jsx`（`#replication` 与 `#agent` 的入口/扩展位）。
  - 后端：`src/cooking/execution/tasks.py`（任务创建/查询/关联 artifact/人工确认/转入等待设备/取消；`execution_tasks` 受控更新、`execution_task_events` 只追加，状态与事件同事务；状态限 `prepared/waiting_device/cancelled`）。
  - 测试：`tests/test_execution_tasks.py`、`tests/test_graph_legacy.py`（接口级）。
- **前后端接口**
  - 视频转菜谱：复用 P2 的 `/api/videos*`；新增 `GET /api/videos/capabilities`（若未在 P2 落地则此阶段落地）；`POST /api/videos/{video_id}/convert` 固定 501 `capability_unavailable`（不建任务、不写事件）；菜谱结果复用 `GET /api/recipes/{id}`、`/raw`、`/refined`。
  - 流程查询：`GET /api/recipes/{id}/legacy-graph`（旧版 L0–L4 数据源）、`GET /api/recipes/{id}/graph`（现有 V2 投影）、`POST /api/recipes/{id}/graph/project`（保留“更新本地图谱”）；`GET /api/graph/find`（搜索保留）。
  - 工艺查询：`GET /api/recipes/{id}/process`、`POST /api/recipes/{id}/process`、`GET /api/recipes/{id}/execution`、`GET /api/recipes/{id}/assets`、`GET /api/devices`、`GET /api/process-files/{recipe_id}`。
  - 执行中心：现有 `POST /api/recipes/{id}/execution`、`/process`、`/assets`；新增 `GET /api/execution-tasks`、`POST /api/execution-tasks`、`GET /api/execution-tasks/{task_id}`、`POST /api/execution-tasks/{task_id}/artifact`（关联已有真实 artifact 写 `artifact_loaded`，或真实生成写 `artifact_generated`；校验 artifact 属于任务菜谱/设备且仅 `prepared` 可调用；更换不同 artifact 时同事务重置 `warnings_acknowledged=0`，相同 artifact 幂等不重置；真实生成在任务事务外先持久化，任务事务失败不删除已生成 artifact，见 §3.4）、`POST /api/execution-tasks/{task_id}/acknowledge`（仅记录人工核对事件，载荷含当前 `artifact_asset_id + artifact_revision`，不改 `status`）、`POST /api/execution-tasks/{task_id}/wait-for-device`（校验当前真实 artifact 有效，且 `requires_review=1` 时确认事件对应任务当前 artifact 引用，通过后 `prepared → waiting_device`，写 `waiting_device_declared` 事件）、`POST /api/execution-tasks/{task_id}/cancel`（写 `cancelled` 事件并置终态）。`execution_tasks` 作为可受控更新的任务状态摘要表仅由上述服务方法更新，`execution_task_events` 严格只追加（DB 触发器拒绝 UPDATE/DELETE）；所有状态更新与事件写入同事务、禁止不一致；`waiting_device` 仅表示等待设备接入，不代表已下发或执行；响应恒含 `dispatch_available:false`、`device_connected:false`，无成功/执行中状态字段。
  - 占位页：`#replication` 不发起业务请求；`#agent` 保留现有 `/api/agent/*` 接入位（按 §0.2 例外口径只保留入口/路由/API 接入位/扩展结构，不新增业务）。
- **实际交付结果**
  - 视频转菜谱页：旧版布局外壳 + 真实视频/绑定/绑定菜谱展示 + 能力未接入明示；无模拟识别/进度/置信度。
  - 流程查询页：旧版输入卡（选菜谱/摘要/生成或更新图谱/RecipeDisplay）+ 图谱查看器 + 输出摘要 + 下一步；53/53 可看旧版 L0–L4，47/53 可切换 V2 投影，6 道投影缺失明示。
  - 工艺查询页：旧版输入卡（菜谱 + 设备 + 生成/更新工艺 + RecipeDisplay）+ 结果查看器（BTBU 分支：调用列表/终端原文/警告；美的分支：工作流/人工确认/警告）+ 输出摘要；无执行文件时明确空态。
  - 执行中心：旧版四段布局；真实方案生成（复用已有 artifact 或真实生成）；`/artifact` 关联真实执行文件；警告人工核对；`/wait-for-device` 在条件满足后进入“等待设备接入”；真实任务记录创建/查看/取消；无真实设备派发、无成功假状态。
  - 占位：`#replication`、`#agent` 可达、有挂载点/API 接入位说明、无业务与模拟输出。
- **主要验收标准**
  - 视觉：用户区 4 页 1440×900 截图/尺寸对照满足 Spec §7.1 与 §7.2 条目；页面区块顺序与旧版一致；移动断点不破版。
  - 图谱：53/53 道 `legacy-graph` 渲染 L0–L4，节点/边数与接口一致；缩放/拖拽/复位/全屏/下载/展开收起可用；V2 投影 47/53 独立视图且不混层；无虚假节点。
  - 工艺/执行函数：抽检有 BTBU 与 Midea 有效产物的菜谱，函数名/参数/顺序/警告与 artifact 原文一致；缺失显示“尚未生成”；无旧版模拟执行文本。
  - 执行中心：任务创建/查询/取消写入数据库并可复核；`execution_tasks` 可受控更新且 `recipe_id/device_id/task_id/created_at` 不可变，`execution_task_events` 严格只追加（直接 SQL UPDATE/DELETE 被触发器拒绝；接口层无改删入口）；任何状态更新与对应事件在同一事务内一致（不存在状态与事件不匹配、每个状态变更必有对应事件、无无事件的状态跳变）；`POST .../artifact` 拒绝不存在/不匹配菜谱或设备的 artifact（422）、对 `waiting_device/cancelled` 返回 409、重复提交相同 `artifact_asset_id + artifact_revision` 幂等且不重置确认也不重复追加事件，更换不同 artifact 时 `warnings_acknowledged` 重置为 0 并写对应事件，且 `artifact_loaded`/`artifact_generated` 与实际来源一致；真实生成后若任务关联事务失败，已持久化 artifact 仍存在且未被删除/回滚，任务无新引用、无新事件，可重新关联；`POST .../wait-for-device` 在无真实 artifact 或 `requires_review=1` 但无对应当前 artifact 的确认事件时返回 409，成功时仅 `prepared → waiting_device` 并写 `waiting_device_declared`，界面文案为“等待设备接入”，响应无下发/执行字段；`acknowledge` 写出的 `warnings_acknowledged` 事件载荷含当前 `artifact_asset_id` 与 `artifact_revision` 且不改变状态；重复取消幂等不追加重复事件；取消后 `artifact`/`acknowledge`/`wait-for-device` 均 409；创建任务引用范围外菜谱 403、手动设备档案 422；无任何“已执行/已完成/设备运行中”文案或状态；`POST /api/recipes/{id}/execution` 仍返回 `dispatched:false`。
  - 视频转菜谱：上传/播放/绑定/关联展示真实可用；`convert` 返回 501 且不产生任务；页面无假识别、无旧 mock 案例、无 localStorage。
  - 占位：仅入口/接入位，无业务数据请求；现有 `/api/agent/health`、`/api/agent/tools` 仍可用。

### 4.5 阶段 4：整体交付

**目标**：完成集成、统一验收与证据归档；确保未破坏 V2 现有业务与旧项目。

- **需要修改的文件**
  - `frontend/src/check-interface.mjs`（如路由/类名/接口断言需同步新增能力与占位页）。
  - 既有测试仅做必要的接口断言同步（不降低既有覆盖）。
- **需要新增的文件**
  - `docs/audit/V2-11_ACCEPTANCE_REPORT.md`（逐页视觉对照结论、功能验收、数据真实性审计、已知差异与缺口）。
  - `docs/audit/screenshots/v2-after/*.png`（1440×900 逐页新截图）与 `docs/audit/measure-after.json`（与旧版同选择器尺寸/色值对照）。
  - `tests/test_v2_11_acceptance.py`（单文件汇总：53 白名单、legacy graph、视频上传/绑定/播放、执行任务无假状态、占位接口、范围外关系/目标不变）。
- **前后端接口**
  - 不新增业务接口；对全量既有 + 新增接口做一次契约核对与回归。
- **实际交付结果**
  - 通过验收的完整 V2 前端（8003 提供构建产物）与增量后端；旧项目 `D:/work/cooking-code/CulinaryMaster` 未改动；范围外 211 条数据与全部旧资产保持原样；可回滚（白名单开关、代码回退、仅新增表/追加版本）。
  - 交付文档与证据齐备，包含已知差异（字体回退、视频理解未接入、6 道恢复结果、设备执行资产缺口、无真实派发）。
- **主要验收标准**
  - §6 验收清单全部通过；阶段 1–3 的退出条件逐项复核。
  - `pytest` 全量通过（含边界测试禁止 DELETE 路由）；`frontend/src/check-interface.mjs` 通过；前端可构建并可由 8003 正常加载。
  - 视觉：逐页截图与 Spec 对照表无未解释偏差（>2px 的尺寸须有说明并经确认）。
  - 数据真实性：无 localStorage、无 `/__local-services`、无 mock 识别/遥测/自动执行；范围外资产哈希/数量与实施前一致；页面每个字段可追溯到真实 API/资产。

---

## 5. 数据补齐清单

| 编号 | 数据项 | 现状 | 本轮处理 | 来源/方式 | 不可行时 |
| --- | --- | --- | --- | --- | --- |
| D-01 | 53 道业务范围 | 全库 264 条可见 | 只读白名单过滤，不删不改不归档 | `config/scope_53.json` | 无（配置回滚即恢复全量） |
| D-02 | 6 道标准工艺 | 47/53 有；缺 6 道（§2.2） | 阶段 1 逐道用 V2 真实接口从已有 canonical/refined 生成 process（操作前备份） | `POST /api/recipes/{id}/process`；旧中间产物佐证 | 保持缺失并标 `missing/incomplete` + 原因，不造步骤/版本 |
| D-03 | 6 道 V2 图谱投影 | 47/53 有；缺同上 6 道 | 阶段 1 在 process 成功后调用真实投影 | `POST /api/recipes/{id}/graph/project` | 标缺失；旧版 L0–L4 仍可由原始图谱展示 |
| D-04 | 53 道原始图谱只读接口 | 原文件 53/53 已在资产库归档，但无读取 API | 阶段 1 新增 `GET /api/recipes/{id}/legacy-graph` 只读解析 | 已归档 `structured_graph` legacy artifact | 若某道归档缺失则明确报缺层/缺失，不合成 |
| D-05 | 视频样本与视频库 | 无视频接口/0 行 link；旧版 2 个真实 mp4 | 阶段 2 建立视频服务；复制 2 个真实 mp4 登记为样本并绑定对应 53 道（宫保鸡丁、西红柿炒鸡蛋），其余由真实上传补齐 | 旧 `public/videos/*.mp4`（复制不修改旧项目） | 若不允许复制，视频库空态可上传；验收以自传视频为准 |
| D-06 | 菜品封面图 | V2 无静态图片；旧版 2 张 png | 复制 2 张真实菜品图作为宫保鸡丁/西红柿炒鸡蛋封面 | 旧 `public/images/dishes/*.png` | 其余及失败者在页面显示“暂无图片” |
| D-07 | 设备展示与档案 | `/api/devices` 仅名称/adapter/执行状态；无 CRUD | 阶段 2 补真实派生元数据字段 + `device_profiles` 展示档案覆盖层；新增档案默认 `adapter_available=false`、`dispatch_available=false`，两字段不可经档案接口改为 true（§3.5） | Adapter 真实能力定义 + 新表 | 缺字段显示“未记录”；不虚构能力 |
| D-08 | 执行任务记录 | 无任务表/接口 | 阶段 3 新增最小任务与事件表、接口；事件只追加、状态仅 `prepared/waiting_device/cancelled`、与事件同事务（§3.4） | 新表（只增） | 若 E2 不通过则历史区显示真实空态说明 |
| D-09 | 旧版视频理解/识别数据 | 仅旧前端模拟，无真实后端 | **不恢复**；`convert` 返回 501 | — | 作为扩展位保留，不计入交付能力 |
| D-10 | 范围外 211 条菜谱 | 264−53 | **不处理（不删除/不归档/不修改）** | — | — |

---

## 6. 统一验收标准（汇总，不重复拆任务）

### 6.1 功能与真实性验收

| 编号 | 验收项 | 判定方式 |
| --- | --- | --- |
| A-01 | 53 道范围唯一事实源 | `GET /api/recipes` id 集合、前端所有菜谱选择器选项集合均等于 `config/scope_53.json`；范围外 `recipe_id` 任一路由返回 404；写入/新增路径（`POST /api/recipes`、`POST /api/jobs` 批量导入、`/raw`、`/refined`、`/process`、`/graph/project`、`/execution`、`/soft-delete`、`/restore`、`PATCH`、视频绑定、任务创建）对范围外菜谱或新菜名一律拒绝，**范围外新菜谱不得产生 recipe/revision/blob**；`POST /api/jobs` 可保留 `failed` 状态 job 的审计/失败原因记录（不落菜谱资产），其余接口无副作用（与 §1.4 完全一致） |
| A-02 | 原数据安全 | 实施前后范围外 211 道的 asset/revision/blob 数量与哈希一致；`CulinaryMaster` 无改动；旧版数据库/文件未写；所有新增仅限白名单配置、新表、6 道新 revision |
| A-03 | 五类资产口径正确 | 报告与页面均按 §2 区分：原始图谱 53/53、V2 投影 47/53、标准工艺 47/53、BTBU 有效执行 29/53、Midea 有效执行 20/53；缺失名单与 6 道一致；不混谈工艺与执行覆盖 |
| A-04 | 图谱真实性 | 旧版 L0–L4 仅来自原始图谱并按真实 `tags/phases/abstracts/steps/depends_on` 渲染；V2 投影独立展示；缺失层/缺失投影显式标记；节点/边数与源一致；无虚假层或节点 |
| A-05 | 视频转菜谱真实性 | 上传/播放/绑定真实可用；`capabilities.understand=false / generate_recipe=false`；`convert` 返回 501 不建任务；页面无模拟识别/进度/置信度；文字 Compiler 未被当作视频理解调用 |
| A-06 | 执行中心真实性 | 方案生成走真实 Adapter/Compiler；`execution_tasks` 可受控更新、`execution_task_events` 严格只追加（DB 触发器防改删），状态更新与事件写入同事务且一致；`/artifact` 仅关联/生成真实执行文件并记录 `artifact_loaded`/`artifact_generated`，更换不同 artifact 重置确认、相同 artifact 幂等不重置；`/wait-for-device` 仅在真实 artifact 与针对当前 artifact 的确认事件均满足后进入 `waiting_device`（只表示等待设备接入）；人工确认事件载荷含 `artifact_asset_id + artifact_revision` 且不改状态；真实生成后任务事务失败不删除已持久化 artifact（保留为未关联资产，可重新关联），且绝不出现任务已关联无事件；任务状态仅 `prepared/waiting_device/cancelled`；`dispatched:false` 且无真实派发、无“已执行/完成/运行中”假状态（§3.4） |
| A-09 | 视频关联闭环 | `POST /api/videos/{id}/bind` → `unbind` → 再绑定 → `archive` 全程可用；解绑置 `status='unlinked'` 保留关联行、幂等、无需 DELETE；范围外菜谱绑定 403；归档后不可播放/绑定 |
| A-10 | 设备监控与档案真实性 | 设备库监控区在线/忙碌/维护/温度等遥测项均显示“暂无数据”，接口不返回伪造值（`null` 或缺失）；Adapter 适配状态不冒充在线；能力标识仅展示真实静态注册能力并注明非实时；手动档案由服务端生成唯一 `profile_id`、`source='manual'`、默认 `adapter_available=false`/`dispatch_available=false`，不进入 Adapter 注册表或执行中心设备选择器（§3.5、§3.6） |
| A-07 | 保留 V2 真实能力 | 菜谱 CRUD/软删恢复、审核流、版本与四层资产、批量导入、工艺/图谱/执行生成、`/api/agent/tools`、设置页均回归通过 |
| A-08 | 禁止模拟与破坏性路由 | 代码中无 localStorage 业务存储、无 `/__local-services`、无旧 `simulation`/mock 识别/遥测/自动推进；无 `@app.delete`/`@router.delete` |

### 6.2 视觉一致性验收

- 基准：`docs/audit/screenshots/legacy/*.png` 与 `docs/audit/V2-11_VISUAL_PARITY_SPEC.md`（§1 视觉规范、§10 逐页验收）。
- 必验页面：首页、菜谱库、菜谱详情、视频库、工艺文件库、工艺文件详情、设备库、视频转菜谱、流程查询、工艺查询、执行中心（例外占位页不做视觉验收）。
- 门槛：1440×900、DPR 1 下关键选择器尺寸与 `measure-old.json` 偏差 ≤2px、关键色值 hex 一致、字号/字重/圆角/间距符合旧版、区块相对顺序一致、无横向滚动；V2 保留功能须标注融入位置且不破坏旧版布局；字体不可得时的回退差异提前在验收报告说明。
- 证据：`docs/audit/screenshots/v2-after/*.png`、`docs/audit/measure-after.json`、`docs/audit/V2-11_ACCEPTANCE_REPORT.md`。

---

## 7. 风险、回滚与边界

| 风险 | 影响 | 缓解 |
| --- | --- | --- |
| 53 白名单影响既有全量测试/工具 | 旧测试或内部脚本失败 | 范围守卫集中在 API 层；内部单元测试 fixture 可显式关闭；验收与运行服务始终开启；旧项目不受影响 |
| 6 道工艺恢复失败 | 工艺/投影仍缺 | 失败保持 `missing/incomplete` 并记录原因与缺失字段；旧版 L0–L4 仍可展示；不造数据 |
| 视频能力被误解为“可自动转菜谱” | 验收争议 | E1 先冻结；页面与接口均明确未接入；不设假进度/假任务 |
| 新增任务表/档案表改变范围 | 数据风险 | 仅追加 `CREATE TABLE IF NOT EXISTS`，不改旧表、不迁移旧数据；不新增 DELETE；可整体停用相关路由/界面 |
| 设备档案覆盖与 Adapter 能力混淆 | 误以为可执行新设备 | 档案仅展示层；新增档案 `adapter_available=false`、`dispatch_available=false` 且接口不可改 true；`/api/devices` 能力不变；执行中心只列真实 Adapter 设备（§3.5） |
| 新建/导入绕过白名单产生范围外菜谱 | 新菜谱写库后不可见、占资产 | §1.4 在 `compile` 与 `persist_compile_result` 双层校验；`POST /api/recipes` 与 `POST /api/jobs` 负向用例纳入阶段 1 验收；不新增范围外 id |
| 任务状态与事件不一致或伪造成功态 | 误导验收 | `execution_tasks` 受控更新、事件表 DB 触发器只追加；状态机封闭且与事件同事务；`/artifact`、`/wait-for-device` 做真实数据与状态校验；无成功/执行中状态；“等待设备接入”文案固定（§3.4） |
| 设备监控指标造假或适配状态冒充在线 | 虚假遥测 | 保留旧版监控区结构；无来源指标一律“暂无数据”且接口不返回假值；能力标识仅静态真实；验收检查无固定温度/在线计数（§3.6） |
| 样式抽取与 V2 既有页面冲突 | 未迁移页破损 | `legacy.css` 使用精确/命名空间类名；阶段 2 每完成一页即回归审核/配置等既有页 |
| 旧静态资源复制许可 | 图片/视频缺失 | 未获许可则不复制，保持空态与真实上传能力；验收注明 |

**回滚**：范围过滤由 `config/scope_53.json` + 开关控制，删除配置/关闭开关即恢复全量可见（无 DB 改动）；数据库变更仅新增表（`device_profiles`、`execution_tasks`、`execution_task_events`）与 6 道追加的 process/graph revision（备份可恢复/可忽略）；前端每阶段独立提交，可单独回退阶段；旧项目与范围外资产全程只读。

---

## 8. 本轮不做与交付物

- 本轮只修订方案：**不**修改代码、数据库、配置、运行资产；不复制旧静态资源；不启动/变更服务。
- 本轮交付/保留：
  - `docs/audit/V2-11_VISUAL_PARITY_SPEC.md`（保留，不改）；
  - `docs/audit/V2-11_IMPLEMENTATION_PLAN.md`（本文件，修订版）。
- 实施阶段开始前需 GPT 放行的边界：**E1 视频转菜谱能力边界、E2 执行任务记录表、E3 设备档案覆盖层**（§0.3）。
- 实施后交付：`V2-11_DATA_RECOVERY_REPORT.md`、`V2-11_ACCEPTANCE_REPORT.md`、`screenshots/v2-after/`、`measure-after.json`、接口/任务/范围测试与最终构建产物。
