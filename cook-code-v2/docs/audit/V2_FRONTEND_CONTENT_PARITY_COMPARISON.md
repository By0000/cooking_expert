# cooking-code 与 cook-code-v2 前端内容对比及需求提炼

> 文档性质：只读对比分析 + 需求提炼。**未修改任何源码、数据库或配置**；不执行任何开发任务。
> 日期：2026-12-17
> 对比范围：
> - 旧项目 `D:/work/cooking-code`：主前端 `CulinaryMaster`（React+TS+localStorage）、旧 8003 原生工作台 `20260707-cooking-v3/cooking/static`、旧数据 `20260707-cooking-v3/Auto_Recipe/data` 与 `菜谱执行函数整理/`
> - 新项目 `D:/work/cook-code-v2`：`frontend`（React+JS，含 2026-12-17 第一轮恢复提交 `189fc16`）、后端只读接口 `http://127.0.0.1:8003`、只读注册库 `var/graph-demo/registry.sqlite3`
> - 参考文档：`V2_FRONTEND_RESTORATION_PLAN.md`、`V2-11_PHASE1_RUNTIME_ACCEPTANCE.md`、`V2-11_FRONTEND_RESTORATION_DELIVERY.md`
>
> 证据说明：所有 V2 现状来自当前源码与只读 HTTP GET / SQLite 查询（2026-12-17 13:30 左右实测）；旧版为源码推导（旧服务未运行，无截图）。V2 的浏览器真实交互仍为 NOT VERIFIED（见交付文档）。

---

## 0. 结论速览

1. **旧版 4 个资源库的"默认内容"很小**：菜谱库 4 道预置样本（宫保鸡丁、西红柿炒鸡蛋、酸辣土豆肉丝、青椒炒肉丝）、视频库 4 条（2 个可播 mp4 + 2 个无视频占位）、工艺文件库 4 份（机械臂、已生成 v1.0.0）、设备库 2 台（BTBU烹饪机械臂-01、美的微蒸烤一体机-01）。全部数据在浏览器 localStorage 或本地 mock。
2. **"53 道菜谱"来自旧工程的图谱数据**：`20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_*_graph.json` 共 53 份（与 `data/output/dish_*_graph.json` 53 份同名），是旧版 Neo4j / 图浏览 / 分层总览看到的菜谱集合。
3. **V2 当前数据现状（实测 `GET /api/recipes?include_deleted=true` 共 266 条）**：`valid` 47 + `legacy` 217 + 已删除 2。**53 道中：47 道有效、6 道为 legacy（缺工艺层）**；53 道之外还有 213 条（210 个数字编号 legacy、端到端联调测试菜 1、验收测试菜 1、`recipe-青椒炒肉丝-…` 1）。53 道四层覆盖：标准 53/53、原始 52/53、工艺 47/53、细化仅 8/53。
4. **V2 前端已在 2026-12-17 第一轮恢复中补齐了较多展示**：通用 Modal/ConfirmDialog/Breadcrumb、图谱查看器 `GraphViewer`（缩放/拖拽/全屏/下载）与 `LayerGraph`（通用实体关系图，非旧版 L0–L4 分层）、`ProcessFileViewer`（BTBU calls/警告/原文）、`MideaWorkflowViewer`（工作流参数）、`StepLayers`（四层步骤）、`RefineComparison`、`RecipeDetail` 图谱面板，以及执行结果步骤表/警告核对。**但仍缺**：视频库与视频转菜谱页、视频资产接口；工艺文件库的跨菜谱列表/搜索/状态（发布/归档）/版本切换/动态 L0–L4 图谱；设备库的旧版字段/状态/能力标识/新增编辑删除/监视条；执行中心的真实任务工作台；菜谱库的统计卡/封面/N 种食材 N 步摘要/分类下拉；53 道数据本身也不完整。
5. **核心矛盾必须先定口径**：旧版不少"内容"是模拟（视频分析进度与 96%/92%/94% 置信度、设备运行状态与温度、执行中心 3 秒自动推进、AI 优化处理中）。要"显示一致"与 V2 已确立的"不伪造真实"原则冲突，需决定是"替换为真实/未开放标注"还是"仅作参考展示保留"（本报告建议前者，见 §1.3 Q3）。

---

## 1. 需求提炼

### 1.1 原话拆解

| 用户原话 | 含义 | 落地要求 |
|---|---|---|
| "逐个对比 cooking-code 和 cook-code-v2 的实现情况" | 要按模块/页面逐项对比，不是概述 | 本文 §5、§6、§7 逐项对比表 + 差异清单 §8 |
| "前端内容和旧版前端内容一致" | 页面结构、字段、文案、展示项以旧版为准 | 四个资源库 + 用户功能区按旧版逐项验收 |
| "包括菜谱库，视频库，工艺文件库和设备库中的内容和显示都一致" | 管理端 4 个库都要有，且显示旧版内容 | 菜谱库、视频库、工艺文件库、设备库逐项恢复（§5） |
| "用户功能区的内容也一致" | 旧版用户区 5 个功能：视频转菜谱、流程查询（菜谱转流程图）、工艺查询（菜谱转工艺）、智能问答、执行中心 | 5 页内容/显示与旧版对齐（§6） |
| "只保留 cooking-code 中所显示的 53 道菜谱" | 菜品主数据只保留旧工程的 53 道，不给用户看其他菜谱 | 数据范围为 53 道（附录 A）；清理/隐藏其余 213 条；补齐缺失的 6 道有效化（§4） |

### 1.2 提炼后的需求（R1–R8）

| 编号 | 需求 | 优先级 | 可测验收口径 |
|---|---|---|---|
| **R1** | **菜谱主数据限定为旧工程 53 道菜谱** | P0 | 菜谱库列表总数 = 53；所有 `recipePicker` 下拉 = 53；`GET /api/recipes`（用户可见）不含 53 之外菜谱；附录 A 名单逐一存在且可打开详情 |
| **R2** | **菜谱库内容与显示对齐旧版**：统计区、工具栏、卡片、详情、导入/新增、编辑/删除、图谱与对比 | P0 | 53 张卡片均显示旧版字段：封面/占位、分类、菜名、"N 种食材 · N 步"、状态、ID、编辑/删除；详情含食材表、步骤、精细化对比、图谱；旧版模拟状态替换为真实字段（或明示未开放） |
| **R3** | **恢复视频库**：上传、列表卡片、绑定菜谱、预览弹窗；默认内容与旧版 4 条一致 | P0 | 页面存在且默认展示 4 条旧样本（宫保鸡丁 mp4、西红柿炒鸡蛋 mp4、酸辣土豆肉丝/青椒炒肉丝无视频占位）；可上传视频并绑定 53 道中的菜谱；无模拟置信度/进度（或经批准标注参考数据） |
| **R4** | **恢复工艺文件库**：跨菜谱文件列表 + 搜索 + 状态生命周期 + 详情（版本/步骤/设备查看器/动态图谱） | P0 | 列表可按菜谱/设备/版本搜索；状态可展示（已生成/已发布/已归档/待审核/草稿/失败 —— 需后端状态）；详情含 meta、版本管理（加载旧版）、工艺步骤、BTBU/Midea 查看器、工艺图谱 |
| **R5** | **设备库内容与显示对齐旧版**：2 台旧版设备的名称/类型/类别/状态/能力标识，新增/编辑/删除，统计监视条 | P1 | 显示旧版 2 台设备（BTBU烹饪机械臂-01、美的微蒸烤一体机-01）字段；可编辑能力与登记状态；无真实连通性时不显示模拟运行态/温度（"在线"仅登记状态，并注明） |
| **R6** | **用户功能区 5 页内容对齐旧版**：视频转菜谱、流程查询、工艺查询、智能问答、执行中心 | P0 | 见 §6 各页逐项验收；页面入口、布局、展示区块、操作按钮与旧版一一对应；不可用能力须明示"未开放/待后端"，不伪造 |
| **R7** | **视觉与信息组织对齐旧版**：首页双栏 + 6 资源卡 + 任务/动态；三区（首页/用户功能/管理功能）导航；管理端统计条/卡片列表/详情；用户端工作流导航 | P1 | 逐页走查旧版元素清单（§5/§6）缺失项为 0（或经确认豁免） |
| **R8** | **数据补齐与真实性红线**：53 道补齐缺失层；不恢复 localStorage 数据源/旧 5001/5002/5003/模拟识别/模拟遥测/模拟执行推进 | P0 | 53 道全部可进入有效（valid）状态且工艺可用；无 localStorage 业务数据；无伪造"运行中/已识别/在线" |

### 1.3 必须确认的口径（Q1–Q7）

| 编号 | 待确认问题 | 本报告默认口径（供决策） |
|---|---|---|
| Q1 | "53 道菜谱"是否就是 `Auto_Recipe/data/graph_data/json/dish_*_graph.json` 的 53 个？ | **是**（53 个文件，名单见附录 A；与 `data/output` 53 份同名） |
| Q2 | 旧版 4 个库默认内容只有 4/4/4/2 条（种子），与"53 道"不是同一集合。视频库、工艺文件库的内容是"只保留旧版 4 条"，还是按 53 道各配一条？ | 菜谱 = 53 道；视频库 = 旧版 4 条样本（其中 2 条有 mp4），可额外上传绑定；工艺文件库 = 53 道 × 设备生成的工艺文件（当前 V2 已有 47 道工艺）；设备库 = 旧版 2 台 |
| Q3 | 旧版里的模拟展示（视频"准备分析/识别中 N%/三项置信度"、设备运行状态与温度、执行中心自动推进、菜谱"AI 优化处理中"）是否要求一并还原？ | **建议不还原为"真实"**：保留界面结构但显示"未开放/参考数据"或不显示；若必须保留数字，需明确标注"演示数据"且不写入业务状态 |
| Q4 | "一致"是否允许 V2 保留新增有效功能（人工审核、系统配置、四层资产、版本记录、批量导入）。 | 保留（F 类），作为旧版未有的补充；不删除现有真实能力；不新增需移除的页面 |
| Q5 | 非 53 条数据如何处置：物理删除、软删除，还是归档隐藏？ | 建议**先备份 → 软删除/归档隐藏（保留可恢复）**；经确认后再决定是否物理清理；禁止直接不可逆删除 |
| Q6 | 53 道中：6 道 legacy（缺工艺）、45 道缺细化层、1 道缺原始层。是否接受缺失层显示"尚未保存"，还是要求补全？ | 至少 6 道 legacy 需补工艺成为有效（否则无法进入工艺/执行）；细化层 45 道若要求与旧版详情一致则需补（LLM 重编或旧数据回填，成本高，需确认） |
| Q7 | 用户功能区中"视频转菜谱、执行中心开始/取消任务"依赖当前不存在的能力（视频资产/解析、执行任务持久化）。第一阶段能否接受"页面恢复 + 能力标注未开放"？ | 建议分两阶段：先界面/只读内容一致（明示未开放），后补后端能力；不得以模拟数据填充 |

---

## 2. 对比方法与证据

| 项目 | 本轮做法 | 边界 |
|---|---|---|
| 旧版前端内容 | 源码读取：`CulinaryMaster/src/pages/**`、`components/**`、`services/**`、`mock/**`、`public/**` | 未启动旧版，无截图；文案取自源码字符串 |
| 旧版 53 道 | 文件系统清点 `Auto_Recipe/data/**`、`菜谱执行函数整理/**` | 只读 |
| V2 前端现状 | 当前源码（含 `189fc16`：`graph.jsx`/`process.jsx`/`recipe-diff.jsx`/`main.jsx`/`recipes.jsx`）与交付文档 | 未运行浏览器；交互未实测 |
| V2 数据现状 | 只读 HTTP：`GET /api/recipes?include_deleted=true`、`/api/devices`、`/api/recipes/{id}/graph`、`/api/recipes/{id}/process`、`/api/assets/artifact/...`；只读 SQLite 查询 `registry.sqlite3` | 未执行任何写操作 |

---

## 3. 总体实现对比

| 维度 | cooking-code（旧） | cook-code-v2（新，截至 2026-12-17） | 差距 |
|---|---|---|---|
| 前端工程 | `CulinaryMaster`：React 18 + TypeScript + Vite + lucide-react；另有旧 8003 原生工作台 | `frontend`：React 18 + JSX + Vite，无 lucide（手写 Icon），无 CDN | V2 工程单一、无第二套工作台（符合架构原则） |
| 页面组织 | 三区：首页 + 用户区 5 页 + 管理区 4 页（状态切换，无路由） | hash 路由 11 页：用户区 `compile/graph/process/agent/execution` + 管理区 `recipes/reviews/files/devices/settings` | V2 无「视频转菜谱」「视频库」；多「人工审核」「系统配置」；`files` 只是按菜谱看版本 |
| 数据来源 | localStorage（菜谱/视频/工艺/设备/任务）+ 8003（图谱 SVG/生成）+ 5001（refine SSE） | 8003 REST + SSE：资产库 SQLite + Blob；无 localStorage 业务数据 | 旧版很多内容是本地种子/模拟，V2 是真实资产；对齐"旧显示"必须补数据或接受差异 |
| 菜谱主数据 | 默认 4 道（mock）；"53 道"在旧图谱数据/Neo4j | 266 条（含删）：53 道中 47 valid + 6 legacy；另有 213 条非 53 | 范围不符；需 53 道补齐 + 其余隐藏/清理 |
| 菜谱字段 | 名称、分类、食材（名称/用量/单位/类别）、步骤、细化步骤、封面图、来源名、图谱标签、状态 | 四层 `raw/refined/canonical/process`、元数据、标签、revision、asset_state、freshness、editable、reviews | V2 资产语义更强；缺封面/摘要字段；旧版"精细化步骤"只 8/53 有 |
| 图谱 | 服务端 SVG（Neo4j `/api/graph/layered*`、`/api/graph/dishes`、`/api/graph/expand`），L0–L4 分层，可动态展开 | 本地投影 `GET /api/recipes/{id}/graph`（节点/关系）+ POST `graph/project`；前端通用关系图，按实体类型分组；只有节点都带 `layer/level` 才分层（当前多数无） | 旧版 L0–L4 分层与动态展开未恢复；语义层级数据缺（DB 类） |
| 工艺数据 | `StoredProcessFile`：commands/steps/warnings/workflowSteps/status/version（本地） | 标准工艺：`root_function` 函数树（V1.2）+ 设备执行资产 `artifact:dish_*:{btbu_robot|midea_steam_roast}`（calls/warnings 或 cooking_workflow/warnings） | V2 后端数据已够查看器展示；缺工艺状态/版本列表/跨菜谱列表接口 |
| 执行 | 本地模拟任务（创建/开始/3s 推进/取消/日志/历史） | 仅生成执行产物（`POST /api/recipes/{id}/execution`，`dispatched:false`）；无任务表/接口 | 旧版任务是模拟（E）；V2 无真实任务模型（D） |
| 视频 | 本地视频库（4 条种子，2 个 mp4）+ 视频转菜谱页 | **完全没有**：无页面、无 API、`video_recipe_link` 0 行 | 整块缺失（D + 前端新增） |
| 设备 | localStorage 2 台（带名称/类型/类别/状态/能力/模拟运行态） | `GET /api/devices` 2 个适配器：`btbu_robot` 北工商炒菜机器人、`midea_steam_roast` 美的蒸烤设备（adapter/execution/requires_recipe_validation/dispatch_available） | 名称/字段/展示不同；无 CRUD；无监视条；旧模拟态不恢复 |
| 审核 | 8003 自动化内"人工审核"（无拒绝、无历史） | V2 `reviews` 完整状态机、拒绝、重试、历史 | V2 更强（保留） |

**页面映射**：

| 旧版页面（文件） | V2 对应（文件/位置） | 状态 |
|---|---|---|
| 首页 `pages/Home/index.tsx` | `home`（`main.jsx` L200–204） | 部分：双栏/入口/状态/4 统计；缺旧版 6 资源卡、服务启动、任务日志卡 |
| 视频转菜谱 `pages/User/VideoToRecipe/index.tsx` | **无对应**（`compile` 是录入菜谱，不等价） | 缺失 |
| 流程查询 `pages/User/RecipeToGraph/index.tsx` | `graph`（`main.jsx` L216 + `graph.jsx`） | 部分：有通用关系图与缩放/全屏/下载；缺 L0–L4 分层、就地生成/输入 |
| 工艺查询 `pages/User/RecipeToProcess/index.tsx` | `process`（`main.jsx` L215 + `process.jsx`） | 较接近：StepLayers + ProcessTree + 设备执行资产查看器；缺设备选择/生成入口与状态指标 |
| 智能问答 `pages/CookingQA.tsx` | `agent`（`main.jsx` L211） | 已超旧版（真实 Agent）；侧栏卡/快捷问题基本对齐 |
| 执行中心 `pages/ProcessExecutionV2.tsx` | `execution`（`main.jsx` L217） | 部分：有执行产物展示/步骤表/警告核对；无旧版任务准备/进度/日志/历史 |
| 菜谱库 `pages/Admin/RecipeLibrary/index.tsx` | `recipes`（`recipes.jsx`） | 较强但显示字段不全（统计/封面/摘要/分类下拉） |
| 视频库 `pages/Admin/VideoLibrary/index.tsx` | **无对应** | 缺失 |
| 工艺文件库 `pages/Admin/ProcessLibrary/index.tsx` | `files`（`main.jsx` L218） | 部分：按菜谱展示工艺资产与版本表；缺列表/搜索/状态动作/版本加载/动态图谱 |
| 设备库 `pages/Admin/DeviceLibrary/index.tsx` | `devices`（`main.jsx` L219） | 部分：2 台适配器卡片；缺旧字段/监视条/编辑 |
| （无） | `reviews`（V2 新增人工审核） | 保留（F） |
| （无） | `settings`（V2 新增系统配置；写明"设备派发、视频识别与遥测尚未开放"） | 保留（F） |

---

## 4. 数据范围对比：53 道菜谱 vs V2 现有

### 4.1 旧工程里的菜谱相关数据集

| 数据集 | 位置 | 数量 | 说明 |
|---|---|---|---|
| **53 道图谱/结构化菜谱**（用户所指） | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_*_graph.json`（`data/output/dish_*_graph.json` 同名 53 份） | **53** | 每份含 `dish{name,dish_id}`、`ingredients`、`tags`、`phases`、`abstracts`、`steps` |
| 旧版 CulinaryMaster 预置样本 | `CulinaryMaster/src/mock/pipeline/*` | 4 | 宫保鸡丁、西红柿炒鸡蛋、酸辣土豆肉丝、青椒炒肉丝（均在 53 内）；含 refined/standardized/graph/robot 文本 |
| 机械臂 30 道 + 美的 17 道 | `菜谱执行函数整理/机械臂菜谱文件_30道.json`、`美的菜谱文件_17道.json` | 30 + 17（去重 47） | 全部属于 53；缺 6 道：宫保鸡丁、番茄炒鸡蛋、联调验证鸡肉土豆炖菜 20261028B、西红柿炒鸡蛋、酸辣土豆丝、韭菜花炒肉 |
| 原始菜谱库 `cooking_data` | `data/cooking_data/` | 210 | 数字编号；V2 中作为 `legacy` 数字菜谱迁入（无四层/工艺） |
| 53 道的 SVG/工艺 MD | `Auto_Recipe/data/graph_data/svg/*.svg`、`process/*.md` | 5 + 5 | 宫保鸡丁、番茄炒鸡蛋、联调验证…B、青椒炒肉丝、韭菜花炒肉 |
| 53 道的设备执行文件 | `Auto_Recipe/data/device_execution/{btbu,midea}` | btbu 4 文件 / midea 2 文件（2 道菜：酸辣土豆丝、青椒炒肉丝） | 仅 2 道有设备执行样例 |
| 中间产物 | `Auto_Recipe/data/intermediate/dish_*` | 9 个目录（8 个属于 53） | 仅 8–9 道有 raw/refined/structured/final |
| 人工审核样例 | `Auto_Recipe/data/review` | 4 | 旧 8003 审核演示 |
| 标准工艺样例 | `Auto_Recipe/data/standard_process` | 3 个目录（exec_酸辣土豆丝、exec_青椒肉丝等） | — |

### 4.2 V2 当前数据盘点（实测 2026-12-17）

- `GET /api/recipes?include_deleted=true` → **266** 条：`valid` 47、`legacy` 217、`deleted` 2。
- 其中属于 **53 道**的：**47 valid + 6 legacy = 53**（53 道全部在库，无未入库）。
  - 6 道 legacy（`raw+refined+canonical`，缺 `process`）：**宫保鸡丁、番茄炒鸡蛋、联调验证鸡肉土豆炖菜 20261028B、西红柿炒鸡蛋、酸辣土豆丝、青椒炒肉丝**。
- 53 道之外：**213 条**
  - 210 条数字编号 legacy（来自 `cooking_data`）；
  - 1 条 `dish_端到端联调测试菜 20261028 土豆胡萝卜炖鸡`（legacy，不在 53）；
  - 1 条已软删验收测试菜 `dish_运行验收专用 20261217 清炒西葫芦`；
  - 1 条已软删 `recipe-青椒炒肉丝-1794665913035`。
- 53 道四层覆盖（来源：列表 `layers` 标志）：

| 层 | 覆盖数 | 说明 |
|---|---|---|
| `canonical` 标准层 | 53/53 | 全部有 |
| `raw` 原始层 | 52/53 | 唯一缺：**冬笋炒肉丝** |
| `process` 工艺层 | 47/53 | 缺 6 道（即 6 道 legacy） |
| `refined` 细化层 | **8/53** | 6 道 legacy（宫保鸡丁、番茄炒鸡蛋、联调验证…B、西红柿炒鸡蛋、酸辣土豆丝、青椒炒肉丝）+ 酸辣土豆肉丝 + 韭菜花炒肉 |

- 组合分布：`raw+canonical+process` 44 道；`raw+refined+canonical+process` 2 道；`canonical+process` 1 道（冬笋炒肉丝）；`raw+refined+canonical` 6 道（legacy）。
- 关联资产：`process` 资产 48（含测试菜谱）；`artifact` 1306（含大量 legacy 数字菜谱产物）；`graph_projections` 49；`video_recipe_link` **0**；`reviews` 0；`recipe_metadata` 2（均为软删标记）。

### 4.3 与"只保留 53 道"的差距

| 项 | 现状 | 达到需求需要做什么 |
|---|---|---|
| 菜谱总数 | 266 条（含删）；可见 264 条 | 隐藏/移除 53 之外的 213 条 |
| 53 道全部有效 | 47 有效 + 6 legacy 缺工艺 | 为 6 道生成/导入有效 `process`（实现 `valid`/新鲜度 `current`，并生成图谱投影） |
| 工艺文件库内容 | 47 道有 `process` + 2 类设备 `artifact` | 补 6 道工艺；如需与旧版"每道×设备"一致，确认设备范围（2 台）与工艺条数 |
| 菜谱详情展示 | 44 道仅 原始/标准/工艺（无细化）；1 道无原始 | 若对照旧版详情需"精细化步骤"，需补 45 道细化层；否则页面显示"此历史层尚未保存" |
| 图谱数据 | 本地投影（节点 label 为 Recipe/Ingredient/Action/State/…，大多无 layer） | 旧版 L0–L4 分层与动态展开需后端补分层数据或恢复旧图谱语义（或前端按 V2 图数据重排但语义不完全等价） |
| 视频 | 无 | 新增视频资产 API + 页面；默认 4 条旧样本（其中 2 条 mp4 位于旧工程 `CulinaryMaster/public/videos/`） |
| 设备 | 2 个适配器（V2 名称） | 字段/名称对齐旧版；CRUD 需后端 |

> **数据修改风险提示**：清理非 53 条、补 6 道工艺、回填细化层属于写库操作，本轮未执行；必须先做数据库与资产备份并经 GPT/用户明确授权，优先采用软删除/归档而非物理删除。

---

## 5. 四个资源库逐项对比

### 5.1 菜谱库

**旧版显示清单**（`CulinaryMaster/src/pages/Admin/RecipeLibrary/index.tsx`）：

| 区块 | 旧版内容与显示 |
|---|---|
| 页头 | 标题「菜谱库」、说明「管理标准化菜谱资源；修改内容保存在当前浏览器。」、eyebrow `RECIPE LIBRARY / 05`；按钮「批量导入」「新增菜谱」 |
| 统计面板 | 5 张卡：总菜谱数 / 已就绪 / 草稿 / 分类数 / 已精细化 |
| 工具条 | 左：「全部菜谱 / {分类}菜谱 N/M 条」+ 说明「可按知识图谱 L1 菜系标签筛选」；右：菜系分类下拉、搜索框「搜索菜谱名称或分类」 |
| 卡片 | 封面图或「暂无图片」+ 分类角标；菜名 + 箭头；「N 种食材 · N 步」；状态行（已识别 · 已优化 / 草稿 / AI 优化处理中… / 分析异常）；`ID: …`；「编辑」「删除」 |
| 空态/提示 | 空态「尝试其他关键词，或新增一条菜谱」；`recipe-library-notice` 操作提示 |
| 新增/编辑 | `RecipeEditor` 弹窗：新建时顶部「从文件导入菜谱 支持 JSON 或 TXT（最大 2 MB）」+「选择文件」；字段：菜谱名称、分类、食材清单（每行 名称 数量 单位）、烹饪步骤；批量导入（多文件 `.json/.txt`，失败计数） |
| 详情 | 返回栏；标题 + Badge；Hero（封面 + 「RECIPE RESOURCE」+ 食材/基础步骤/精细化步骤/工艺步骤 facts）；操作「编辑」「删除」；左食材表（名称/用量+单位/分类 调味料或食材）、右步骤（基础与精细化）；`RecipeGraphPanel`（服务端 SVG + 缩放/重置/放大查看 Modal，注「SVG 由 Python 服务端根据图数据库实时生成」） |
| 删除 | `ConfirmDialog`（注明仅浏览器本地） |

**V2 当前显示**（`frontend/src/recipes.jsx`、`graph.jsx`、`recipe-diff.jsx`）：

| 区块 | V2 当前内容与显示 | 与旧版差异 |
|---|---|---|
| 页头 | 卡片标题「菜谱管理」，说明「生命周期与工艺新鲜度分别筛选，历史版本始终保留。」；按钮「新增菜谱」（跳转到 `compile` 页） | 无 eyebrow；新增不是弹窗而是跳转录入页 |
| 统计面板 | **无** | 缺 5 张统计卡 |
| 工具条 | `filter-bar`：搜索「菜名或编号」、分类输入框「全部分类」、标签输入框「全部标签」、生命周期下拉（全部/有效/历史待核验/已删除）、工艺新鲜度下拉（全部/当前有效/需要更新/尚未核验）、"显示已删除"复选框、刷新；下方「共 N 份匹配菜谱」 | 分类是输入框而非下拉；多标签/生命周期/新鲜度筛选；无"N/M 条"和 L1 菜系筛选说明 |
| 卡片 | 菜名、`分类 · 第 N 版`、Badge `asset_state`、Badge/freshness、tags、按钮「逻辑删除」或「恢复菜谱」 | 无封面图、无「N 种食材 · N 步」、无状态行「已识别·已优化」、无 ID、无「编辑」按钮 |
| 导入 | `RecipeImportPanel`（"批量导入并编译"）：`.json/.txt/.md` ≤2MB，逐文件 job + 统计（成功/待审核/冲突/失败）+ 表格（文件/状态/结果与原因）+ `Outcome` | V2 更强（支持 `.md`、逐文件状态、后端审核）；位置在页面下方（旧版在头部按钮） |
| 新增/编辑 | `RecipeEditorModal`（详情内「编辑原始菜谱 / 编辑细化菜谱」）：raw 可选 structured_json/text/markdown；`Outcome` +「关闭并刷新 / 编译并保存新版本」；新建菜谱走 `compile` 表单 | 旧版是"表单字段编辑"；V2 是 JSON/文本编辑 + 编译任务，无旧版"从文件导入到表单"（V2 用批量导入替代） |
| 详情 | 「菜谱详情与四层内容」：result-strip（Badge、第 N 版、工艺新鲜度、编辑原始/细化、重新查询）；软删/非 `dish_`/不可编辑提示；分类与管理标签编辑（PATCH）；只读编译器标签；四层 tab（原始/细化/标准/工艺，缺失标注「· 缺失」）；`LayerDocument`（recipe 层为菜名/分类/食材四列表/编号步骤卡；process 层为 `ProcessTree`）；细化 tab 下 `RefineComparison`（真实 `_refine_report` 或并列文本）；「下载完整四层内容」；关联审核按钮；「历史资产与版本记录」；`RecipeGraphPanel`（通用关系图 + 更新本地图谱 + 节点/关系明细） | 无 Hero/封面/facts；食材表多了"单位"列；步骤为编号卡；图谱为 V2 本地关系图而非旧版服务端分层 SVG；四层/版本/审核为 V2 增强；删除只在列表卡片上 |
| 删除确认 | 共享 `ConfirmDialog`（"逻辑删除菜谱 / 移入回收站"） | 已对齐旧版交互方式（V2 为软删，可恢复） |
| 空态/错误 | 「没有匹配菜谱 / 可调整条件，或显示已删除菜谱进行恢复。」；错误中文提示 | 基本对齐 |

**结论**：V2 在数据能力（四层、筛选、软删恢复、导入、编辑、版本、审核）**强于旧版**；"显示一致"主要缺 **统计卡、封面、卡片摘要（食材/步骤数、状态行、ID）、分类下拉、Hero facts、旧版状态语义**。数据层需 53 道范围与层补齐（§4）。

### 5.2 视频库

**旧版显示清单**（`CulinaryMaster/src/pages/Admin/VideoLibrary/index.tsx`、`services/videoStore.ts`）：

| 区块 | 旧版内容与显示 |
|---|---|
| 页头 | 标题「视频库」、说明「管理视频样本并选择它对应的菜谱；本地上传仅在当前浏览器会话中预览。」；按钮「上传视频」（`input accept="video/*"`） |
| 工具条 | 「视频资产 N 条」+ 搜索「搜索视频或菜谱」 |
| 默认内容 | 4 条（`seedVideos()`，来自 4 个 mock 样本）：宫保鸡丁（`/videos/kung-pao-chicken.mp4`，时长 05:25，封面 `/images/dishes/kung-pao-chicken.png`，绑定宫保鸡丁）；西红柿炒鸡蛋（`tomato-eggs.mp4`，03:40，封面，绑定西红柿炒鸡蛋）；酸辣土豆肉丝（无视频文件→假 url，时长 —）；青椒炒肉丝（无视频文件） |
| 卡片 | 视频缩略图/播放图标或占位；标题 + 徽标「样本」/「本地」；时长或「时长待读取/未提供时长」；绑定文案「已绑定：X」/「未绑定有效菜谱」；分析进度条 `video-card-analysis`；绑定菜谱 `select`（「选择 X 对应的菜谱」）；「重新上传」、删除按钮；无视频时显示「该样本没有可播放视频」 |
| 预览弹窗 | 标题「预览 {title}」；视频播放器或「请重新上传本地视频 / 无可播放视频」；`video-analysis-status`（准备分析 / 识别中 N%）；完成后 `video-detection-grid` 三项置信度（切肉 96%、调味 92%、翻炒 94%）；声明「本地预览，不触发真实算法解析」「参考工程视频资产；分析结果为参考数据」 |
| 删除 | `ConfirmDialog` |

**V2 当前**：无视频库页面、无视频上传/存储/绑定 API、`video_recipe_link` 0 行；`settings` 页仅写「设备派发、视频识别与遥测尚未开放」。旧工程可复用素材：`CulinaryMaster/public/videos/kung-pao-chicken.mp4`、`tomato-eggs.mp4`；`public/images/dishes/kung-pao-chicken.png`、`tomato-eggs.png`。

**结论**：整块缺失。需要新增前端页面 + 后端视频资产（上传/列表/详情/删除/绑定菜谱/静态文件访问，见差异 G-10）。旧版"模拟分析进度/置信度"不应作为真实能力恢复（Q3）。

### 5.3 工艺文件库

**旧版显示清单**（`CulinaryMaster/src/pages/Admin/ProcessLibrary/index.tsx`、`services/processStore.ts`）：

| 区块 | 旧版内容与显示 |
|---|---|
| 页头 | 标题「工艺文件库」、说明「统一管理菜谱与设备关联的工艺版本，查看步骤、下载文件并维护状态。」 |
| 工具条 | 搜索「搜索菜谱/设备/版本」 |
| 列表 | 表格列：文件编号 / 菜谱 / 设备 / 版本 / 创建时间 / 状态 / 操作（查看·下载·删除）；状态：草稿、待审核、流水线失败、已生成、已发布、已归档；默认种子 4 份（机械臂 `device-arm-a`，v1.0.0，`generated`） |
| 详情 | 返回栏；meta 4 项（来源菜谱/关联设备/工艺版本/当前状态）；操作：下载、generated→「发布版本」、published→「归档版本」、删除；`review` 显示 reviewIssues；`failed` 显示 pipelineError + stage；「版本管理」卡（同一菜谱与设备的历次工艺版本、当前高亮、「加载版本」按钮）；「工艺步骤」`process-refined-list`（序号 + 名称）；设备分支：`steam_roast` →「美的微蒸烤工作流」`MideaWorkflowViewer` + 设备执行文件 `<pre>`（「微蒸烤设备预览原文；不向设备发送指令」）；`robot` →「设备执行文件」`<pre>`（「保留人工核对警告与忽略说明；不向设备发送指令」） |
| 工艺图谱 | `ProcessGraphCard`：`DynamicProcessGraph` 动态图谱（`getGraphDishes` + `expandGraphNode`，L0 菜品 → L1 标签 → L2 阶段 → L3 抽象步骤 → L4 具体步骤，节点点击展开/收起「+」「−」，箭头连线、层标签、图例），无外部图谱 ID 时提示未导入；旧静态 `ProcessGraph`（mock L0–L4 `kg-*` 图例） |
| 提示 | 操作成功/失败提示（发布成功可进入执行中心、已归档、删除仅浏览器本地）等 |

**V2 当前显示**（`main.jsx` L215/L218、`process.jsx`）：

| 区块 | V2 当前内容与显示 | 与旧版差异 |
|---|---|---|
| 入口 | 顶部 `context-bar` 菜谱选择器；标题「工艺文件库」，说明「选择菜谱，查看对应的标准工艺和已保存版本。」 | 无跨菜谱文件列表与搜索，必须逐菜谱查看 |
| 「标准工艺文件」卡 | `processContent`：结果条（菜名、Badge、查询或更新工艺、下载工艺文件、前往执行中心）；`StepLayers` 四层步骤结构（阶段/抽象步骤/具体步骤 + 动作/时间/依赖/状态转换）；折叠「通用标准工艺树视图」`ProcessTree`；折叠「关联工艺图谱」`GraphResult`（计数 + 通用关系图）；`SavedDeviceProcesses`「已保存的设备执行资产」（版本下拉、`DeviceProcessViewer`：警告核对、BTBU 调用卡+原文 / Midea 工作流参数卡、执行文件原文） | 设备查看器已有，但没有旧版"文件编号/版本/创建时间/状态/发布/归档/删除/版本管理/加载版本"；没有动态 L0–L4 图谱；没有以菜谱为行的工艺列表 |
| 「资产版本记录」卡 | 按钮「查询版本」→ 表（资产类型/状态/版本与文件 + 「下载资产」） | 只能下载版本，无版本切换查看、无版本管理卡 |
| 空态 | 「暂无已保存的当前设备工艺 / 标准工艺不等于设备执行文件。需要时可在执行中心显式生成；历史参考可在版本记录中下载。」 | 诚实标注，但旧版所需的 53 道工艺文件在此不齐（6 道无工艺） |

**结论**：V2 已有真实工艺查看器，但"工艺文件库"作为**库**（跨菜谱列表、状态、版本管理）未恢复，且后端缺工艺列表/状态写接口与图谱分层展开接口。

### 5.4 设备库

**旧版显示清单**（`CulinaryMaster/src/pages/Admin/DeviceLibrary/index.tsx`、`services/deviceStore.ts`）：

| 区块 | 旧版内容与显示 |
|---|---|
| 页头 | 标题「设备库」、说明「维护设备名称、类型、状态和能力；数据仅保存于当前浏览器，不连接真实设备。」；按钮「新增设备」 |
| 工具条 | 「设备资产 · N 台」+「在线 N 台（手动设置的状态）」+ 搜索 |
| 监视面板 `.device-monitor` | 4 格：在线 / 忙碌 / 维护 / 能力标识数；note 说明状态为登记配置不代表真实连通性 |
| 默认 2 台 | `device-arm-a` **BTBU烹饪机械臂-01**（类型 烹饪机械臂，deviceType `robot`，状态 在线，能力：取料、翻炒、装盘、`BtbuCookingDeviceAPI`）；`device-oven-a` **美的微蒸烤一体机-01**（类型 微蒸烤一体机，deviceType `steam_roast`，能力：蒸制、烘烤、保温、`MideaSteamRoastAPI`） |
| 卡片 | 图标；名称；`类型 · 设备类别`；状态 Badge（在线/离线/忙碌/维护中）；模拟运行状态（准备/执行中/完成/等待）；蒸烤温度模拟；能力 tags；ID；「编辑」「删除」 |
| 新增/编辑 | 弹窗表单：设备名称、类型（如：机械臂B）、设备类别、设备状态、设备能力（textarea，如 取料、翻炒、装盘） |
| 删除 | `ConfirmDialog` |

**V2 当前**（`main.jsx` L219、`GET /api/devices` 实测）：

```json
{"devices":{"btbu_robot":{"name":"北工商炒菜机器人","adapter":"btbu","execution":"adapter_available","requires_recipe_validation":true,"dispatch_available":false},"midea_steam_roast":{"name":"美的蒸烤设备","adapter":"midea","execution":"adapter_available","requires_recipe_validation":true,"dispatch_available":false}},"dispatch_available":false}
```

V2 页面显示 2 张卡片：图标、Badge「适配能力已接入」、名称、简介、facts（工艺生成 已支持 / 菜谱适配 逐项校验 / 真实设备 未连接）、「前往执行中心」；底部 notice「这里只显示已有设备适配器，不代表真实设备在线。不支持的操作和物料需要在生成结果中逐项确认。」无新增/编辑/删除、无监视统计、无能力 tags、无状态字段（在线/离线等）。

**结论**：V2 有 2 台真实适配器但**名称、字段、展示与旧版不一致**，且无 CRUD（后端 `GET /api/devices` 只读、内置 2 项）。要"内容一致"至少需展示旧版 2 台的名称/类型/能力列表与登记状态；新增编辑需后端接口（D）；旧版模拟运行态/温度不恢复（E，见 Q3）。

---

## 6. 用户功能区逐项对比

### 6.1 首页（补充对比）

| 区块 | 旧版 | V2 现状 | 差距 |
|---|---|---|---|
| Hero | 标题/副文案 + 主 CTA + 「一键启动服务」按钮 + 服务明细 `<details>`（5001/8003/7687 状态） | 双栏 hero + 「开始智能问答」+ 三步工作流程卡 + 模式提示 | 无"一键启动服务"（旧为 dev Vite 插件，不建议恢复，E） |
| 入口 | 01 用户功能 / 02 管理功能（状态切换） | 同（`go('compile')` / `go('recipes')`） | 基本一致 |
| 资源统计 | 6 卡：菜谱、视频、精细化菜谱、工艺文件、设备、任务（来源 localStorage） | 4 卡：已保存菜谱、有效菜谱资产、设备适配能力、本次已结束任务 | 缺视频数、精细化菜谱数、工艺文件数；"本次已结束任务"仅本页会话 |
| 动态/日志 | `TaskLogCard` 最近任务日志（localStorage） | 「最近处理结果」：本页真实 SSE 结果最多 5 条（不持久化） | 旧为本地模拟；V2 诚实但无历史接口 |
| 状态条 | 本地服务/智能问答/知识图谱/执行能力 4 格（混合推导） | 本地服务/智能问答/知识图谱/真实设备 | 基本对齐；V2 更诚实 |

### 6.2 视频转菜谱（旧）vs V2 无对应页

| 对照项 | 旧版 | V2 现状 | 差距/要求 |
|---|---|---|---|
| 页面 | `VideoToRecipe`：顶部 4 案例条（NO. 序号/分类/封面/视频状态）→ 左视频面板（播放/上传/放大/时长/步骤数）→ 右结果（工具条：放大/全屏/暂停继续；「简单菜谱 / 精细化菜谱」tab）→ 底部「生成精细化菜谱」「保存精细化菜谱」「生成外部工艺文件」；已有结果时显示 `ResultComparison`；`WorkflowNavigation` 下一步 | 无此页；`compile` 是文本表单 + `RecipeImportPanel` + `StepLayers`，面向"录入菜谱" | 需恢复页面及其内容：视频样本区、菜谱结果 tab、精细化对比、保存/生成工艺；视频→菜谱解析旧版本就是占位（`parseVideoToRecipe` 抛错），不得伪造；真实"精细化"可由 V2 编译/编辑 refined 提供（需确认数据来源） |
| 数据 | 4 案例 mock；精细化来自 5001 SSE（`/api/r2c/process`） | V2 无 5001；有 `/api/recipes/{id}/refined`（提交 refined）与编译 job 会产出 refined | 需产品确认：视频素材与 53 道菜谱如何对应（Q2） |

### 6.3 流程查询（旧 `RecipeToGraph`）vs V2 `graph`

| 对照项 | 旧版 | V2 当前 | 差距/要求 |
|---|---|---|---|
| 输入 | 左输入面板：选菜谱 / 上传 / 新建 / 批量导入；菜谱摘要（已精细化/使用标准步骤）；「生成流程图」+ 进度；右 `RecipeDisplay` | 顶部 `context-bar` 选菜谱；页面只有「更新本地图谱」按钮 | 缺输入面板与"生成流程图"业务链（旧：runAutoRecipe→importAutoRecipeGraph→getLayeredGraphSvg）；V2 为资产本地投影 |
| 图谱 | 服务端分层 SVG（L0–L4）；`GraphViewer`：缩放 ±10%（0.5–2）、全屏弹窗滚轮 0.5–5、拖拽、复位、下载 SVG、Esc | `GraphResult`：计数/分组卡 + 前 40 行表格；`LayerGraph`：SVG 通用关系图（按实体类型分组，节点≤120，截断提示），缩放 0.3–3、拖拽、全屏、复位、下载 SVG、节点/关系明细、完整 JSON | **未恢复旧版 L0–L4 分层展示**（后端图数据多数节点无层字段）；缩放/拖拽/全屏/下载已具备 |
| 数据 | `/api/graph/layered`、`/api/graph/dishes`、`/api/graph/expand`、Neo4j | `GET /api/recipes/{id}/graph`、`POST .../graph/project`；实测 `dish_酸辣土豆肉丝`：80 节点、104 关系，label 为 Recipe/Ingredient/Action/State/Tool/Hyperedge/StandardFunction | 需后端补分层/展开（或接受通用关系图并调整需求） |

### 6.4 工艺查询（旧 `RecipeToProcess`）vs V2 `process`

| 对照项 | 旧版 | V2 当前 | 差距/要求 |
|---|---|---|---|
| 输入 | 选菜谱 + 选设备 + `RecipeDisplay` + 「生成工艺文件」 | `context-bar` 选菜谱；无设备选择；「查询或更新工艺」按钮只重建标准工艺 | 缺"选设备 + 生成设备工艺"入口（设备工艺目前只能在执行中心"生成或复用执行工艺"生成） |
| 展示 | `ProcessFileViewer`（robot：标题/下载/警告/步骤 actions/命令原文）或 `MideaWorkflowViewer`（step_id·action/executor/requires_confirmation/instruction/参数 dl 模式温度时长备注）；「PROCESS STATUS」指标（版本/步骤/状态） | `StepLayers` 四层步骤结构；「通用标准工艺树视图」；「关联工艺图谱」；「已保存的设备执行资产」：版本下拉 + `DeviceProcessViewer`（警告核对、BTBU 调用卡 + 中文动作 + 原文、Midea 工作流参数卡 + 缺失显示"未记录"、原文折叠） | 设备分支查看器已恢复且数据真实（BTBU calls 21 条、警告 9 条；Midea cooking_workflow 9 步等实测样例）；缺设备选择/生成入口、缺 "PROCESS STATUS" 指标条、下载格式以 JSON 资产为主（旧 robot 为 .txt） |
| 下载 | robot .txt；midea .json | 「下载工艺文件」下载 `/api/recipes/{id}/process` JSON；设备资产查看器有「下载工艺文件」（`result.url` 资产 JSON） | 格式差异，可按需求调整 |

### 6.5 智能问答（旧 `CookingQA`）vs V2 `agent`

| 对照项 | 旧版 | V2 当前 | 差距/要求 |
|---|---|---|---|
| 引擎 | 本地规则（明确 Badge「本地规则 · 非 AI 服务」），读 `mock/pipeline.ts` 4 道样本，650ms 打字延迟 | 真实 Agent `POST /api/agent/jobs`，SSE 工具进度、trace 工具结果、mode Badge、`AgentResult` | 保留 V2 真实 Agent（不得退回本地规则）；旧版规则问答内容不需恢复 |
| 布局 | 左聊天卡（欢迎/消息/3 个快捷问题/输入）；右 3 卡：当前菜谱统计、知识来源 3 行、可提问范围 tags | 左聊天卡（欢迎、消息、AgentResult、工具调用进度 details、2 个快捷问题「查询已有菜谱」「查询设备」、输入）；右 3 卡：当前菜谱（选择器 + 食材/步骤/阶段）、回答依据（4 行：真实保存的菜谱/标准工艺与版本/设备适配结果/菜谱知识图谱）、使用说明（6 个 scope tags） | 结构基本一致；快捷问题少 1 个且非菜谱定制；可对齐（低优先） |
| 诚实标注 | 「本地规则 · 非 AI 服务」 | 按 LLM mode 显示（规则演示/模型） | 保留 |

### 6.6 执行中心（旧 `ProcessExecutionV2`）vs V2 `execution`

| 对照项 | 旧版（明确为本地模拟） | V2 当前（真实产物，无任务） | 差距/要求 |
|---|---|---|---|
| 任务准备 | 选菜谱/设备/工艺版本/匹配工艺文件状态；「加载已有工艺文件」「生成工艺文件」（4 阶段 850ms 模拟进度）「创建执行任务」「准备新任务」 | 左卡「设备与工艺」：目标设备 select（北工商炒菜机器人/美的蒸烤设备）、说明、facts（当前菜谱/资产状态/真实设备指令未开放）、「生成或复用执行工艺」 | 缺任务准备区、版本选择、匹配状态；"生成进度"旧为模拟，不应恢复 |
| 总览/任务关系 | 当前任务卡进度条 + 任务关系图（菜谱→工艺文件→设备） | 无 | 缺；需真实任务数据才可显示 |
| 步骤区 | tab「执行步骤」（step/操作/动作/设备/状态 current 高亮）+ tab「执行文件」`<pre>`；人工核对勾选 `execution-warning-ack`；「开始执行」「取消任务」 | `ExecutionResult`：状态条（设备指令未下发）、需要人工检查提示、步骤表（序号/操作与动作/设备与执行方式/人工确认）、`DeviceProcessViewer`（警告核对、BTBU/Midea 视图、执行文件原文） | V2 已恢复步骤表/原文/警告核对；无"开始/取消"（正确，后端无任务）；旧「current 高亮/已完成/执行中」无对应 |
| 详情/日志/历史 | 任务详情卡（编号/菜谱ID/设备ID/工艺ID/登记能力/创建时间）+ 执行日志卡 + 任务记录历史（localStorage） | 无 | 缺；需后端任务模型（D）才能真实实现 |
| 状态标注 | Badge「本地任务 · 无真实设备通信」（但会本地推进为"执行中/完成"） | 「设备指令未下发」「dispatched:false」，无伪状态 | 保留 V2 诚实边界；如要旧版工作台完整内容 → 先建真实任务后端（DB-4） |

**结论（用户区）**：`agent` 已对齐且更强；`graph`/`process`/`execution` 已恢复主要查看器但缺旧版输入/操作区与部分字段；`VideoToRecipe` 完全缺失；`execution` 任务工作台依赖后端/产品口径。

---

## 7. 实现映射（旧文件 → V2 现状）

| 旧文件/组件 | V2 对应 | 状态 |
|---|---|---|
| `CulinaryMaster/src/pages/Home/*`、`styles/home-redesign.css` | `main.jsx` home 段、`style.css` `home-shell` | 视觉/结构大部分已恢复；统计口径不同 |
| `pages/User/VideoToRecipe/index.tsx`、`pages/PagesPipeline.tsx:86-321`、`components/Processing/ResultComparison.tsx` | 无（`recipes.jsx` 有 `RefineComparison`，`main.jsx` 有 `compile`） | 页面缺；对比组件已存在可复用 |
| `pages/User/RecipeToGraph/index.tsx`、`components/Processing/GraphViewer.tsx` | `main.jsx` L216 + `graph.jsx`（`GraphViewer`/`LayerGraph`/`RecipeGraphPanel`） | 查看器恢复；缺旧版分层/输入/生成链 |
| `pages/User/RecipeToProcess/index.tsx`、`ProcessFileViewer.tsx`、`MideaWorkflowViewer.tsx` | `process.jsx`（`ProcessFileViewer`/`MideaWorkflowViewer`/`DeviceProcessViewer`/`SavedDeviceProcesses`/`StepLayers`）+ `main.jsx` process 段 | 查看器恢复；缺设备选择/生成入口/状态指标 |
| `pages/CookingQA.tsx` | `main.jsx` agent 段（真实 Agent） | 已超旧版 |
| `pages/ProcessExecutionV2.tsx`、`services/executionTaskStore.ts` | `main.jsx` execution 段 + `components.jsx` `ExecutionResult` + `process.jsx` | 产物展示恢复；任务系统未恢复（依赖后端） |
| `pages/Admin/RecipeLibrary/index.tsx`、`RecipeEntryPanel.tsx` | `recipes.jsx`（`RecipeLibrary`/`RecipeDetail`/`LayerDocument`/`RecipeEditorModal`/`RecipeImportPanel`）+ `graph.jsx` `RecipeGraphPanel` + `recipe-diff.jsx` | 能力更强；显示字段部分缺（§5.1） |
| `pages/Admin/VideoLibrary/index.tsx`、`services/videoStore.ts` | 无 | 缺失 |
| `pages/Admin/ProcessLibrary/index.tsx` | `main.jsx` files 段 + `process.jsx` | 仅详情查看器与版本下载；缺列表/状态/版本切换/动态图谱 |
| `pages/Admin/DeviceLibrary/index.tsx`、`services/deviceStore.ts` | `main.jsx` devices 段 + `GET /api/devices` | 字段/名称不一致，无 CRUD |
| `components/UI.tsx`、`ConfirmDialog.tsx`、`Breadcrumb.tsx` | `components.jsx`（`Modal`/`ConfirmDialog`/`Breadcrumb`/`Button`/`Progress`/`StatCard`/`Empty`…） | 已恢复（第一轮 T1） |
| `styles/user-redesign.css`、`admin-redesign.css`、`midea-workflow.css`、`home-redesign.css` | `style.css`（第一轮加入 109 行样式） | 已部分移植；未逐像素核对 |

---

## 8. 差异清单（G-01…，按需求优先级）

| 编号 | 所属 | 差异（旧版 → V2 现状） | 类型 | 优先级 |
|---|---|---|---|---|
| G-01 | 数据 | 53 道中 6 道缺工艺（legacy）：宫保鸡丁、番茄炒鸡蛋、联调验证鸡肉土豆炖菜20261028B、西红柿炒鸡蛋、酸辣土豆丝、青椒炒肉丝 | 数据补齐（需编/导） | P0 |
| G-02 | 数据 | 53 道之外 213 条仍可见/在库（210 数字 legacy、端到端联调测试菜、2 条已删） | 数据范围（隐藏/清理） | P0 |
| G-03 | 数据 | 53 道细化层仅 8/53、原始层 52/53 | 数据补齐或接受缺失提示 | P1（需确认 Q6） |
| G-04 | 菜谱库 | 缺 5 张统计卡（总菜谱数/已就绪/草稿/分类数/已精细化） | 前端（需接口/统计） | P1 |
| G-05 | 菜谱库 | 卡片缺封面/占位、分类角标、"N 种食材 · N 步"、状态行、ID、编辑按钮；分类筛选为输入框非下拉 | 前端 + 列表摘要字段（后端） | P1 |
| G-06 | 菜谱库 | 详情缺 Hero（封面 + facts：食材/基础步骤/精细化步骤/工艺步骤）；新增走 `compile` 页而非旧版弹窗表单 + 文件导入 | 前端（可选对齐） | P2 |
| G-07 | 菜谱库 | 四层详情无封面图（后端无 image 字段） | 后端/可不做 | P2 |
| G-08 | 视频库 | 整页缺失；无视频上传/存储/列表/绑定/预览 | 前端新增 + 后端新增 | P0 |
| G-09 | 视频库 | 默认 4 条旧样本（2 个 mp4 + 2 个无视频占位）不在 V2 | 数据/静态资源迁移 | P0 |
| G-10 | 视频库 | 旧版模拟分析进度/置信度 96%/92%/94% | 不恢复为真实（E，Q3） | — |
| G-11 | 工艺文件库 | 无跨菜谱列表 + 搜索 + 文件编号/版本/创建时间/状态列 | 前端 + 后端列表接口 | P0 |
| G-12 | 工艺文件库 | 无状态生命周期（草稿/待审核/失败/已生成/已发布/已归档）与发布/归档/删除动作 | 后端状态机 + 前端 | P0 |
| G-13 | 工艺文件库 | 版本管理卡缺失（同菜谱+设备历史版本、加载版本）；V2 仅"资产版本记录"下载 | 后端按版本读取 + 前端 | P1 |
| G-14 | 工艺文件库 | 工艺图谱为通用关系图，缺旧版 L0–L4 分层与节点动态展开 | 后端分层/expand 数据 + 前端 | P1 |
| G-15 | 设备库 | 设备名称/字段与旧版不一致（北工商炒菜机器人 vs BTBU烹饪机械臂-01 等）；缺类型/设备类别/状态/能力 tags/ID；无监视条（在线/忙碌/维护/能力标识数） | 前端 + 后端字段 | P1 |
| G-16 | 设备库 | 无新增/编辑/删除设备；后端 `GET /api/devices` 只读内置 2 项 | 后端 CRUD + 前端弹窗 | P1 |
| G-17 | 设备库 | 旧版模拟运行状态/温度/遥测 | 不恢复（E，Q3） | — |
| G-18 | 用户区 | 视频转菜谱页完全缺失（4 案例条、视频面板、简单/精细化 tab、对比、保存/生成工艺） | 前端新增（依赖视频/细化能力） | P0 |
| G-19 | 用户区 | 流程查询缺输入面板/菜谱摘要/「生成流程图」业务链；图谱未按 L0–L4 分层，仅通用关系图 | 前端 + 后端（图谱） | P1 |
| G-20 | 用户区 | 工艺查询缺设备选择 +「生成工艺文件」入口、缺 PROCESS STATUS 指标条；设备工艺需去执行中心生成 | 前端（+ 可选后端） | P1 |
| G-21 | 用户区 | 执行中心缺任务准备/匹配状态/总览/任务关系/详情/日志/历史；旧版为本地模拟（不能照搬） | 后端任务模型 + 前端 | P1（需后端） |
| G-22 | 用户区 | 智能问答快捷问题 2 个（旧 3 个且按菜谱生成）；其余侧栏/布局已对齐 | 前端小改 | P2 |
| G-23 | 首页 | 资源统计 4 卡（旧 6 卡：缺视频/精细化菜谱/工艺文件）；无任务日志卡（V2 仅本页会话最近结果）；无一键启动服务（dev 插件，E） | 前端 + 后端聚合/历史 | P1/P2 |
| G-24 | 全局 | `check-interface.mjs` 已覆盖新增组件与真实数据断言；缺视频库/工艺列表/设备字段等新页面断言（实施时同步） | 前端 | 随任务 |
| G-25 | 图谱数据 | V2 图谱节点多数无 `layer/level`，按实体类型分组，不能形成旧版 L0–L4 | 后端数据补层 | P1 |
| G-26 | 设备/工艺命名 | 旧设备 ID `device-arm-a`/`device-oven-a` vs V2 `btbu_robot`/`midea_steam_roast`；旧工艺/执行文件引用旧 ID | 数据映射/展示名 | P1 |

---

## 9. 达到需求的工作范围（方案级，不含代码）

### 9.1 数据层（必须先确认 Q1/Q5/Q6）

1. **范围定格**：以 53 个 `dish_*` 名单为唯一业务菜谱集（附录 A）；其余 213 条先备份 → 软删/归档隐藏；列表中默认不出现，`recipePicker` 只列 53 道。
2. **补齐 6 道**：处理 6 个 `legacy` 的工艺层（修复依赖自环/重新编译/导入旧 `standard_process`/旧图谱与工艺文件），使其成为 `valid`（含图谱投影与设备执行资产）。
3. **层级补齐（按 Q6）**：为 45 道缺细化层的菜谱决定"接受缺失提示"或"LLM 重编/旧数据回填"；冬笋炒肉丝缺 raw 视需要补。
4. **视频资产**：新建视频存储与元数据（可从旧 `public/videos` 2 个 mp4 + 2 张封面起步；旧样本 4 条；可再关联 53 道）。
5. **设备**：设备主数据补名称/类型/设备类别/状态/能力列表（2 台旧版命名），提供 CRUD 与"登记状态 ≠ 真实在线"的口径。
6. **工艺状态**：为工艺版本补状态字段（草稿/待审核/失败/已生成/已发布/已归档）及发布/归档/删除动作与审计。
7. **图谱分层**：如需 L0–L4，为投影补充层字段或提供分层/展开接口；否则与需求方确认接受通用关系图。

### 9.2 前端层（按库/页）

| 范围 | 工作 |
|---|---|
| 菜谱库 | 补统计卡、卡片封面/摘要/状态行/ID/编辑入口、分类下拉；详情补 Hero/facts；保留四层/对比/图谱/版本/审核/导入/软删全部 F 类 |
| 视频库（新增页） | 旧版布局：上传、计数/搜索、4 条样本卡片（缩略/时长/绑定/重新上传/删除/分析区改"未开放"）、预览弹窗（视频播放 + "本地预览，不触发真实算法解析"） |
| 工艺文件库 | 改造 `files`：加跨菜谱列表/搜索/状态列/动作；详情保留现查看器，加 meta/版本管理/加载版本；接入分层图谱 |
| 设备库 | 补旧版 2 台字段/能力/状态/监视条/新增编辑删除弹窗；保留"不代表真实设备在线"声明 |
| 视频转菜谱（新增页） | 旧版布局：4 案例条（按 53 数据/旧样本）、视频面板、简单/精细化 tab、对比、保存菜谱/生成工艺；解析按钮标注"未开放"或仅参考素材 |
| 流程查询 | 补输入面板/摘要/生成按钮（或明确由图谱接口生成）；图谱区接 L0–L4 或维持通用图并调整预期 |
| 工艺查询 | 补设备选择 + 生成设备工艺入口 + 状态指标条 |
| 执行中心 | 若后端任务模型就绪：恢复任务准备/进度/步骤/日志/历史；否则保持现状并标注"任务工作台待后端" |
| 首页 | 资源卡补视频/精细化/工艺文件（若数据可得）；任务动态视后端历史接口 |
| 智能问答 | 补第 3 个快捷问题/按菜谱生成快捷问题（可选） |

### 9.3 后端层（如要求"内容一致"必须）

| 能力 | 现状 | 需要新增/扩展 |
|---|---|---|
| 视频 | 无 | 视频上传/列表/详情/删除/绑定菜谱/访问文件；`video_recipe_link` 已建表但 0 行 |
| 工艺文件库 | 无列表/状态接口 | 工艺列表（跨菜谱）、状态机动作、审计、版本读取 |
| 设备 | 只读 2 项 | 设备 CRUD、字段扩展（名称/类型/状态/能力/设备类别）、校验引用 |
| 执行任务 | 无 | 任务表/状态机/日志/历史/取消（保持 `dispatched:false` 直至真实适配器） |
| 图谱 | 投影已有，缺层/展开 | 分层字段/expand/SVG 或确认不要求 |
| 列表摘要/封面 | `list_recipes` 无摘要/封面 | 增 `ingredient_count`/`step_count`/`image`（若需卡片摘要与封面） |
| 主要提取范围 | — | 以 53 道为唯一录入/展示数据集（迁移/清理脚本需备份与审批） |

---

## 附录 A：53 道菜谱清单及 V2 当前状态（2026-12-17 实测）

> 来源：`D:/work/cooking-code/20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_*_graph.json`（53 个，字母序）。
> 「已有层」来自 `GET /api/recipes?include_deleted=true` 的 `layers`；「历史待核验（缺工艺）」即 V2 `asset_state=legacy` 且无 `process`。

| # | 菜名 | recipe_id | V2 状态 | V2 已有层 | 旧版额外数据 |
|---|---|---|---|---|---|
| 1 | 冬笋炒肉丝 | dish_冬笋炒肉丝 | 有效 | 标准/工艺 | — |
| 2 | 南瓜粉蒸排骨 | dish_南瓜粉蒸排骨 | 有效 | 原始/标准/工艺 | — |
| 3 | 发酵酸奶 | dish_发酵酸奶 | 有效 | 原始/标准/工艺 | — |
| 4 | 吉祥如意八宝饭 | dish_吉祥如意八宝饭 | 有效 | 原始/标准/工艺 | — |
| 5 | 和风柚子酱烧鲷鱼 | dish_和风柚子酱烧鲷鱼 | 有效 | 原始/标准/工艺 | — |
| 6 | 地三鲜 | dish_地三鲜 | 有效 | 原始/标准/工艺 | — |
| 7 | 宫保鸡丁 | dish_宫保鸡丁 | 历史待核验（缺工艺） | 原始/细化/标准 | 旧版4样本、旧版SVG、旧版工艺MD、旧版中间产物 |
| 8 | 川味烤鱼 | dish_川味烤鱼 | 有效 | 原始/标准/工艺 | — |
| 9 | 干煸豆角 | dish_干煸豆角 | 有效 | 原始/标准/工艺 | — |
| 10 | 干豆角炒腊肉 | dish_干豆角炒腊肉 | 有效 | 原始/标准/工艺 | — |
| 11 | 意大利水果派 | dish_意大利水果派 | 有效 | 原始/标准/工艺 | — |
| 12 | 手撕包菜 | dish_手撕包菜 | 有效 | 原始/标准/工艺 | — |
| 13 | 枸杞百合蒸鸡 | dish_枸杞百合蒸鸡 | 有效 | 原始/标准/工艺 | — |
| 14 | 桃胶雪燕糖水 | dish_桃胶雪燕糖水 | 有效 | 原始/标准/工艺 | — |
| 15 | 泡椒猪皮 | dish_泡椒猪皮 | 有效 | 原始/标准/工艺 | — |
| 16 | 洋葱炒肉片 | dish_洋葱炒肉片 | 有效 | 原始/标准/工艺 | — |
| 17 | 清炒小菜 | dish_清炒小菜 | 有效 | 原始/标准/工艺 | — |
| 18 | 清炒山药 | dish_清炒山药 | 有效 | 原始/标准/工艺 | — |
| 19 | 清炒时蔬 | dish_清炒时蔬 | 有效 | 原始/标准/工艺 | — |
| 20 | 清炒油麦菜 | dish_清炒油麦菜 | 有效 | 原始/标准/工艺 | — |
| 21 | 清炒西兰花 | dish_清炒西兰花 | 有效 | 原始/标准/工艺 | — |
| 22 | 港式菠萝包 | dish_港式菠萝包 | 有效 | 原始/标准/工艺 | — |
| 23 | 烤秋刀鱼 | dish_烤秋刀鱼 | 有效 | 原始/标准/工艺 | — |
| 24 | 焗口蘑配鱼子酱 | dish_焗口蘑配鱼子酱 | 有效 | 原始/标准/工艺 | — |
| 25 | 番茄炒鸡蛋 | dish_番茄炒鸡蛋 | 历史待核验（缺工艺） | 原始/细化/标准 | 旧版SVG、旧版工艺MD、旧版中间产物 |
| 26 | 白灼生菜 | dish_白灼生菜 | 有效 | 原始/标准/工艺 | — |
| 27 | 笋尖炒肉 | dish_笋尖炒肉 | 有效 | 原始/标准/工艺 | — |
| 28 | 糟卤鸭 | dish_糟卤鸭 | 有效 | 原始/标准/工艺 | — |
| 29 | 联调验证鸡肉土豆炖菜20261028B | dish_联调验证鸡肉土豆炖菜20261028B | 历史待核验（缺工艺） | 原始/细化/标准 | 旧版SVG、旧版工艺MD、旧版中间产物 |
| 30 | 脆皮乳鸽 | dish_脆皮乳鸽 | 有效 | 原始/标准/工艺 | — |
| 31 | 芝士虾仁披萨 | dish_芝士虾仁披萨 | 有效 | 原始/标准/工艺 | — |
| 32 | 花旗参炖鸡汤 | dish_花旗参炖鸡汤 | 有效 | 原始/标准/工艺 | — |
| 33 | 芹菜炒肉丝 | dish_芹菜炒肉丝 | 有效 | 原始/标准/工艺 | — |
| 34 | 苹果烤猪排 | dish_苹果烤猪排 | 有效 | 原始/标准/工艺 | — |
| 35 | 茭白丝炒肉丝 | dish_茭白丝炒肉丝 | 有效 | 原始/标准/工艺 | — |
| 36 | 荷兰豆炒腊肉 | dish_荷兰豆炒腊肉 | 有效 | 原始/标准/工艺 | — |
| 37 | 蒜苗炒腊肉 | dish_蒜苗炒腊肉 | 有效 | 原始/标准/工艺 | — |
| 38 | 蒜蓉上海青 | dish_蒜蓉上海青 | 有效 | 原始/标准/工艺 | — |
| 39 | 蒜蓉空心菜 | dish_蒜蓉空心菜 | 有效 | 原始/标准/工艺 | — |
| 40 | 蒜蓉西兰花 | dish_蒜蓉西兰花 | 有效 | 原始/标准/工艺 | — |
| 41 | 蚝油包生菜 | dish_蚝油包生菜 | 有效 | 原始/标准/工艺 | — |
| 42 | 西红柿炒土豆片 | dish_西红柿炒土豆片 | 有效 | 原始/标准/工艺 | — |
| 43 | 西红柿炒鸡蛋 | dish_西红柿炒鸡蛋 | 历史待核验（缺工艺） | 原始/细化/标准 | 旧版4样本、旧版中间产物 |
| 44 | 酱爆茄子 | dish_酱爆茄子 | 有效 | 原始/标准/工艺 | — |
| 45 | 酸辣土豆丝 | dish_酸辣土豆丝 | 历史待核验（缺工艺） | 原始/细化/标准 | 旧版中间产物、旧版设备执行文件 |
| 46 | 酸辣土豆肉丝 | dish_酸辣土豆肉丝 | 有效 | 原始/细化/标准/工艺 | 旧版4样本、旧版中间产物 |
| 47 | 醋溜图土豆丝 | dish_醋溜图土豆丝 | 有效 | 原始/标准/工艺 | — |
| 48 | 青椒炒土豆片 | dish_青椒炒土豆片 | 有效 | 原始/标准/工艺 | — |
| 49 | 青椒炒肉丝 | dish_青椒炒肉丝 | 历史待核验（缺工艺） | 原始/细化/标准 | 旧版4样本、旧版SVG、旧版工艺MD、旧版中间产物、旧版设备执行文件 |
| 50 | 韭菜花炒肉 | dish_韭菜花炒肉 | 有效 | 原始/细化/标准/工艺 | 旧版SVG、旧版工艺MD、旧版中间产物 |
| 51 | 鱼香茄子 | dish_鱼香茄子 | 有效 | 原始/标准/工艺 | — |
| 52 | 鸡头米浓汤烩羊肚菌 | dish_鸡头米浓汤烩羊肚菌 | 有效 | 原始/标准/工艺 | — |
| 53 | 黑木耳炒山药 | dish_黑木耳炒山药 | 有效 | 原始/标准/工艺 | — |

**统计**：有效 47（其中 44 原始/标准/工艺、2 原始/细化/标准/工艺、1 标准/工艺）；历史待核验 6（均 原始/细化/标准，缺工艺）；未入库 0。

## 附录 B：旧版四个库的默认种子内容（localStorage）

| 库 | 种子数量 | 明细 | 位置 |
|---|---|---|---|
| 菜谱库 | 4 | 宫保鸡丁（10 食材/9 步；细化 10/9；川菜 · 咸鲜微辣；封面 `kung-pao-chicken.png`）；西红柿炒鸡蛋（6/8；细化 6/8；家常菜；封面 `tomato-eggs.png`）；酸辣土豆肉丝（13/10；细化 13/10；家常菜 · 酸辣）；青椒炒肉丝（9/6；细化 9/6；家常菜） | `mock/pipeline.ts`、`services/recipeStore.ts:41` |
| 视频库 | 4 | 宫保鸡丁（`/videos/kung-pao-chicken.mp4`，05:25，封面）；西红柿炒鸡蛋（`tomato-eggs.mp4`，03:40，封面）；酸辣土豆肉丝（无视频，时长 —）；青椒炒肉丝（无视频，时长 —） | `services/videoStore.ts`、`public/videos`、`public/images/dishes` |
| 工艺文件库 | 4 | 每道预置菜谱 × 机械臂（`device-arm-a`），版本 v1.0.0，状态 `generated`，来源 sample，createdAt 2026-09-17 | `services/processStore.ts:56` |
| 设备库 | 2 | BTBU烹饪机械臂-01（`device-arm-a`，烹饪机械臂/robot/online，能力 取料、翻炒、装盘、BtbuCookingDeviceAPI）；美的微蒸烤一体机-01（`device-oven-a`，微蒸烤一体机/steam_roast/online，能力 蒸制、烘烤、保温、MideaSteamRoastAPI） | `services/deviceStore.ts` |
| 首页 | 6 资源卡 | 菜谱、视频、精细化菜谱、工艺文件、设备、任务 | `pages/Home/useHomeData.ts` |

## 附录 C：本轮只读检查记录（摘要）

| 检查 | 结果 |
|---|---|
| 旧 53 道文件计数 | `graph_data/json/dish_*_graph.json` = 53；`data/output/*.json` = 53；两者同名集合一致 |
| 旧精选文件 | `机械臂菜谱文件_30道.json`（30）+ `美的菜谱文件_17道.json`（17）去重 47，全部在 53 内 |
| V2 可见菜谱 | `GET /api/recipes` = 264（valid 47 + legacy 217）；`include_deleted=true` = 266（valid 47、legacy 217、deleted 2） |
| 53 道状态 | 47 valid + 6 legacy；6 legacy = 宫保鸡丁、番茄炒鸡蛋、联调验证鸡肉土豆炖菜20261028B、西红柿炒鸡蛋、酸辣土豆丝、青椒炒肉丝 |
| 53 道层覆盖 | raw 52、refined 8、canonical 53、process 47 |
| V2 设备 | 2 个适配器：`btbu_robot`（北工商炒菜机器人）、`midea_steam_roast`（美的蒸烤设备）；`dispatch_available:false` |
| V2 视频 | `video_recipe_link` 0 行；无视频路由/页面 |
| V2 图谱样例 | `dish_酸辣土豆肉丝`：80 节点、104 关系，label 为 Recipe/Ingredient/Action/State/Tool/Hyperedge/StandardFunction |
| V2 工艺/执行样例 | `/process` 返回 V1.2 `root_function` 树（stage/abstract/leaf）；`artifact:dish_酸辣土豆肉丝:btbu_robot`：calls 21、warnings 9、unsupported 7、lead_time_changes 5；`artifact:…:midea_steam_roast`：cooking_workflow 9 步、warnings 1 |
| 旧版页面清单 | 用户区 5 页、管理区 4 页、首页；旧 8003 工作台 4 tab（不属本次 4 库 + 用户区范围） |
| 未做事项 | 未修改任何代码/数据；未执行删除/迁移/重编；未启动浏览器；旧版无截图 |

---

**文档结束**。请确认 §1.3 的 Q1–Q7（尤其 Q2/Q3/Q5/Q6），确认后可据此生成给 Codex 的分阶段实施任务与验收清单。
