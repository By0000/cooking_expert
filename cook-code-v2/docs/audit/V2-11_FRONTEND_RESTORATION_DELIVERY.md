# V2-11 前端恢复第一轮交付

日期：2026-12-17。依据：`docs/audit/V2_FRONTEND_RESTORATION_PLAN.md` 与本轮方案 C 指令。

## 1. Git 与范围

- 开工 HEAD：`2c40f025c02d0358431fd7b819f255b25b8474e0`。
- 本轮实现提交：`189fc16b222687cc80d2ffe933f104107e603820`。
- 本报告单独提交；交付文档提交 SHA 可用 `git log -1 --format=%H -- docs/audit/V2-11_FRONTEND_RESTORATION_DELIVERY.md` 查询，最终答复同时提供该 SHA。
- 仅修改下列九个前端文件及本报告。没有修改 V2 后端、数据库、Golden、设备算法或旧工程；没有增加依赖或框架。
- 已有 `README.md`、`config/graph.toml`、`config/llm.toml`、`secrets.toml.example` 删除，以及 `.workbuddy/` 和原有四份未跟踪审查/方案文件保持原样，均未纳入提交。开工与收尾的这四项已跟踪修改 diff 比较一致。
- 未暂存配置、密钥、数据库、运行资产、备份、构建产物与本地验收缓存。工作区并非 clean，剩余改动属于开工前状态。

## 2. 修改文件与旧组件对应

旧版参考目录只读：`D:/work/cooking-code/CulinaryMaster`；原生工作台只读：`D:/work/cooking-code/20260707-cooking-v3/cooking/static`。

| V2 文件 | 旧版参考 | 本轮结果 |
| --- | --- | --- |
| `frontend/src/components.jsx` | UI、ConfirmDialog、Breadcrumb | 扩展既有图标；统一 Button、Modal、ConfirmDialog、Breadcrumb、Progress、StatCard、EmptyState；保留 Card、Badge、Icon |
| `frontend/src/graph.jsx`（新增） | GraphViewer、RecipeGraphPanel、DynamicProcessGraph、graphDisplay | SVG 通用关系图、缩放百分比、拖拽、滚轮、全屏弹窗、复位、下载、图例、关系明细和截断提示 |
| `frontend/src/recipe-diff.jsx`（新增） | RecipeDisplay、ResultComparison | 真实细化报告对照；没有报告时并列展示，明确不按步骤位置推断变化 |
| `frontend/src/recipes.jsx` | RecipeDisplay、RecipeLibrary | 标题/分类、食材四列表、编号步骤卡、细化对照、详情图谱；原生删除确认改为共享确认框，编辑使用共享 Modal |
| `frontend/src/process.jsx`（新增） | ProcessFileViewer、MideaWorkflowViewer、原生 app.js 的 renderAutoFinal | 两类设备专用查看器、执行步骤表、警告核对、真实执行文件版本选择、StepLayers |
| `frontend/src/main.jsx` | Home、ProcessExecutionV2 | 增量接入以上组件、主页真实会话结果、资源卡、导航面包屑；保留现有页面与业务调用 |
| `frontend/src/presentation.js` | 旧版中文业务展示设计 | 补充动作、模式、关系、角色、细化类别的中文映射 |
| `frontend/src/style.css` | home-redesign、midea-workflow 及对应组件样式 | 奶油暖橙首页、设备卡、层级流程、对照、图谱、共享弹窗与移动端规则 |
| `frontend/check-interface.mjs` | 保留 V2 原验收脚本 | 保留原页面/审核检查，增加新组件、真实数据与诚实降级断言 |

以上是选择性继承与 V2 数据适配，不是移植旧 API、模拟任务或 localStorage 数据源。

## 3. 主要页面恢复

| 范围 | 实现与边界 | 验收 |
| --- | --- | --- |
| T1 通用 UI | Modal 关闭按钮、Esc、遮罩、焦点约束与还原；提交期间禁止关闭；菜谱逻辑删除使用 ConfirmDialog，并在弹窗中保留错误提示 | 静态渲染 PASS；实际键鼠操作 NOT VERIFIED |
| T2 图谱 | 流程查询、菜谱详情和工艺详情接入；按精确的节点身份和边端点绘图；最多展示 120 节点，报告省略数量，保留完整 JSON | 真实图谱渲染和布局断言 PASS；拖拽/缩放/下载实际点击 NOT VERIFIED |
| T3 菜谱 | 食材名称、用量、单位、类别及编号步骤；细化报告明确保留/新增/变化。无报告时只确认完全相同文本，未匹配步骤不标删除 | 真实报告和无报告组件检查 PASS |
| T4 工艺/文件 | 标准工艺页和文件页读取真实设备执行资产版本；BTBU 调用卡、原文、不支持动作；Midea 明确步骤、动作、执行者、人工确认、说明和实际参数；保留 ProcessTree | 两设备真实资产可读、渲染 PASS；版本选择实际点击 NOT VERIFIED |
| T5 执行结果 | 执行中心和 Agent 结果保留真实状态、reason、warnings、requires_review；增加步骤表、文件原文、下载和逐项警告核对 | 渲染 PASS；明确“设备指令未下发”，没有自动执行或模拟任务 |
| T6 四层结构 | 工艺页与编译结果页接入阶段→抽象步骤→具体步骤，显示真实动作/时间/依赖/状态；匹配菜谱的保存工艺读回后展示 | 冬笋 V1.2 工艺渲染 PASS；缺字段提示检查 PASS |
| 首页 | 保持双栏、用户/管理入口和既有导航；真实资源统计、服务状态、当页 SSE 收到的最近五条处理结果 | 静态渲染 PASS；无虚构任务历史 |

11 个页面入口、用户/管理分区、工作流导航保留。四层资产、服务端筛选、编辑、元数据、软删除/恢复、批量导入、历史版本、审核入口、SSE 和 Agent 业务调用保留。`reviews.jsx` 没有改动。首页有效菜谱统计改为 `asset_state=valid`，不以 HIT 作为生命周期；失败任务不自动显示 100% 进度。

## 4. 实际字段适配

- 图谱 GET 返回 `nodes[{label,key,properties}]` 和 `relationships[{type,from,to,properties}]`。按 `[label,key]` 匹配端点，保留关系角色明细。POST 投影返回 `{status,projection,projection_ref}`，更新按钮适配同步 JSON 返回；本轮验收没有调用该 POST。
- 实测图谱只有部分 StandardFunction 节点提供明确 `level`，不能作为整图 L0–L4 分层依据。因此当前数据使用按真实实体类型分组的通用关系图。只有所有节点均提供可信 `layer/level` 时才启用层级布局。
- `/api/devices` 提供 `devices[device_id].adapter`；优先据此判断 BTBU/Midea，兼容文件自身明确 `device_type`。不根据设备名称推断类型；未知类型显示通用内容和原文。
- BTBU 使用真实 `calls`、`warnings`、`unsupported`；没有逐调用人工确认标记时明确显示未提供。
- Midea 使用真实 `cooking_workflow` 的 `step_id/action/executor/requires_confirmation/instruction` 和 `parameters.mode/temperature_c/duration_seconds/note`。缺失参数显示“未记录”，不制造默认参数。
- Standard Process V1.2 的 `root_function.children` 明确包含 stage、abstract、leaf；leaf 的 `params.actions/times/depends_on`、`inputs/outputs` 可直接展示。不存在完整结构时明确提示。
- 宫保鸡丁真实 refined 含 `_refine_report`；仅采用可以对应现有精细化步骤的报告项。报告原步骤可能属于标准化阶段，页面明确说明，不宣称与 Raw 逐条匹配。函数文本、步骤编号、JSON 和原始对照文本保持原文，不强制删除英文单位。
- 警告勾选仅为组件临时状态；不写 localStorage、不写审核记录、不改变可派发性。

## 5. 必要检查结果

| 检查 | 结果 | 证据 |
| --- | --- | --- |
| `node check-interface.mjs` | PASS | 11 个入口及管理/审核原检查，新组件渲染、图谱端点/层级/截断/转义、设备类型与缺失参数、对照规则；真实 API 样本渲染均通过 |
| `npm run build` | PASS | Vite 生产构建成功，无新增依赖 |
| 现有服务首页和构建文件 | PASS | `http://127.0.0.1:8003/` 及新构建 JS/CSS HTTP 200 |
| 真实历史菜谱 API | PASS | 列表 266 条；冬笋详情、食材、Standard Process、历史资产版本读取成功 |
| 真实图谱 API | PASS | `dish_冬笋炒肉丝`：68 节点、88 关系；没有触发重新投影 |
| 真实设备资产 API | PASS | 冬笋 BTBU、美的两份既有执行资产读取及渲染成功；未调用生成/派发 |
| 真实细化对照 | PASS | 宫保鸡丁真实 `_refine_report` 读取与渲染成功 |
| 数据保护 | PASS | `var/graph-demo/registry.sqlite3` 前后 SHA-256 一致：`0893644759a009616c3a9524ee5efc55be3ab32f3679dcf0217a9f1ef9cafd7a` |
| 暂存范围与空白检查 | PASS | 明确逐文件暂存；`git diff --cached --check` 通过；无后端、审核状态机或用户配置入提交 |
| 浏览器真实交互与视觉 | NOT VERIFIED | 工具枚举返回 `The browser access host is unavailable`，未绕行调整浏览器环境，未声称已完成实际点击 |

接口脚本首次暴露原检查将真实细化原文中的 `ml/g/s` 误判为未翻译界面；已为原始数据区域明确标记，只对 UI 文案执行中文检查，保留真实单位。最终检查通过。本地日志：`.tmp/frontend-restoration/interface.log`、`build.log`，原始 API 样本和开工快照在同目录，不入 Git。

未执行 Python 套件、Golden Replay、迁移、真实 LLM、Neo4j 同步或设备操作；没有重做 Phase 1 事务和并发验收。

## 6. 尚缺数据与后续边界

- 当前图谱缺整图可信层级，完整 L0–L4 布局仅能有条件展示；通用关系图已可用。远程节点动态展开缺对应接口，本轮不做。
- 缺失 Raw/Refined 等历史层明确提示，不自动补造。无细化报告时没有可信新增/删除结论。没有实际封面、视频、任务数据时不补图、不增加统计卡。
- BTBU 缺逐调用确认标记，Midea 部分参数可能缺失，均明确降级。执行文件版本不等于工艺发布/归档状态；不增加此状态机。
- 后端没有持久执行任务历史，本次主页仅展示会话内真实收到的 SSE 结果；刷新后清空，不冒充设备执行记录。
- 视频、真实派发、遥测、执行任务持久化、发布归档/版本切换、知识库导出、Cypher、Agent 动态表单均按指令延后。

## 7. 负责人简短补验清单

在现有 `http://127.0.0.1:8003/` 强制刷新后：

1. 首页进入用户/管理工作区，切换 11 个页面，检查窄屏导航及布局。
2. 冬笋详情打开图谱，点击放大/缩小、拖拽、滚轮、全屏、复位、下载；检查图例、明细及无图谱空态。
3. 宫保鸡丁切换四层与精细化对照，展开历史版本；使用隔离测试菜谱打开编辑及删除确认，验证 Esc、遮罩、取消和关闭，不操作正式资产。
4. 工艺页/文件页选择冬笋的两个设备文件，检查 BTBU 调用、美的参数、原文、下载；勾选警告后确认未出现已审核或已下发状态。
5. 使用既有隔离场景补验批量导入、审核跳转与 SSE 编译结果结构；本轮未用真实模型重复编译来验证这些旧流程。

结论：本轮展示能力和真实数据适配已实现，必要前端检查、构建与 HTTP 冒烟通过；浏览器交互和实际视觉验收待补。停止在前端恢复第一轮，等待 GPT 审查，不进入后端扩展。
