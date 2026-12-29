# CookingSystem 双系统设备命名专项报告

2026-12-27 · 本地隔离验收

两端使用同一个设备目录。当前设备工艺共 52 条，展示名变更未增加设备或工艺。未写入原业务库，未重生成业务工艺，未调用真实模型或派发指令。

## 旧名称与处理

下表路径以仓库根或表内子项目为起点。完整兼容词表见 [命名规范](DEVICE-NAMING.md)，包含候选兼容词，不表示每个词都曾出现在库中。

|旧名或问题|位置及场景|正式名称及处理|
|---|---|---|
|BTBU Robot、Midea Steam Roast、OpenFire Household|cook-database/src/utils/data.js 总览、筛选、列表及详情，cook-code-v2/frontend/src/knowledge-base.jsx 选择器|分别为 BTBU机械臂、美的微蒸烤一体机、家庭明火炒菜机。删除前端常量，加载后端目录|
|北工商炒菜机器人、北工商、BTBU、北工商机械臂、机械臂工艺|cook-code-v2 的 src/cooking/agent/service.py、frontend/src/presentation.js、process.jsx、README.md，管理端 RecordDetail.jsx 校验说明|BTBU机械臂。设备卡片、提示、查看器标题、下载名和历史任务使用响应字段|
|美的蒸烤设备、美的、美的微蒸烤工作流、微蒸烤工艺|同一 Agent 目录、presentation.js、process.jsx、legacy/views.jsx、README.md|美的微蒸烤一体机。工作流类型与显示名分开|
|BTBU微蒸烤菜谱集合|两个 midea_recipe.schema.json 的 title|美的微蒸烤一体机菜谱集合。仅修改说明标题|
|OpenFire、明火、家庭明火炒菜机的硬编码和转义文字|Agent、process.jsx、两份校验器、openfire_rules.py|家庭明火炒菜机。校验错误和展示使用目录，对话兼容旧称|
|BTBU 机器人、Midea 蒸烤箱|cook-code-v2/docs/codex-kb/reference/cooking-kb.html 静态说明原型|更新为 BTBU机械臂、美的微蒸烤一体机，保留旧称检索|
|BTBU、Midea、OpenFire|架构说明、接口文档、使用指南、适配器的用户提示|按相应 ID 更新为正式名称，保留技术标识|
|详情未带设备 ID、未知设备|cook-data-core/src/cook_data_core/service.py 的详情摘要、管理端统计|优先读取自然键，补充 display_name。未知 ID 保留并明确提示，不归并|

## 机制与范围

- 共享模块为 `cook-data-core/src/cook_data_core/devices.py`。专家端复用 GET /api/devices，管理端新增同路径只读接口，两者委托给 device_response。兼容 name，别名不随默认目录返回。
- 列表、详情、图谱、任务和版本摘要增加展示元数据，设备工具的系统提示使用目录。适配器选取仍依据 ID。模型工具枚举、参数、执行函数和原始导出不变。历史导入支持旧设备类型和名称，不据此推断菜谱归属。
- 管理端设备列宽 190 px，筛选器最小宽度 175 px，设备名避免换行。图谱、回收站及关联资产显示正式名称。原始 JSON、版本差异和调用原文保持可追溯。
- 内部保留 btbu、midea、openfire、robot、steam_roast、OF_、稳定 ID、Schema URI、适配器类名和测试夹具。历史快照、审计报告、原始任务记录、基准文件和既有截图索引原样保留。技术注释与测试描述可含协议名。未替换一般烹饪用语中的“明火”等字样。

## 数据核对与回退

启动前的原服务使用 cook-code-v2/var/graph-demo。只读打开 SQLite，使用 backup 复制至 cook-code-v2/.tmp/device-naming，复制 assets。仅为两个后端子进程设置测试路径，未修改正式配置或启动脚本。原库计数在内存副本内初始化现有业务范围表后独立统计，隔离库使用相同范围。原库和副本业务范围均为 53 道，无设备归档。

|设备|当前原库|当前验收库|完整注册表原库 → 验收库|设备修订数|
|---|---:|---:|---:|---:|
|BTBU机械臂|30|30|31 → 31|61|
|美的微蒸烤一体机|20|20|21 → 21|21|
|家庭明火炒菜机|2|2|3 → 3|3|
|未知设备 device-arm-a|0|0|1 → 1|1|
|合计|52|52|56 → 56|86|

完整注册表包括业务范围外记录和带 source_variant 的历史资产。device-arm-a 是历史变体。统计排除 structured_graph 和无设备标识的资产。对比 assets 1506 行、revisions 1536 行、edges 154 行、graph_projections 49 行、execution_tasks 2 行，逐表排序后摘要一致。两库完整性检查和外键检查通过。1585 个 JSON 的相对路径和 SHA-256 一致，86 份设备修订文件都可定位。原始 JSON 存在协议类型及 ID，未发现需要改写的 device_name 或 deviceName。

只读预览预计写入 0 行、0 份文件。脚本无 apply 模式。若需回退，恢复本轮涉及的代码与前端发布包并重启服务，不回滚或覆盖数据库，不重建图谱。工作区存在任务前未提交文件，回退时仅撤销本轮差异，禁止整库重置。

## 验收

从项目根目录运行以下检查。浏览器脚本使用已安装的 Chrome，会刷新本报告引用的截图。

```powershell
python scripts/check_device_naming.py --api --dry-run cook-code-v2/var/graph-demo --compare cook-code-v2/.tmp/device-naming
node cook-database/tests/device-naming.cjs
```

- 专项扫描、别名搜索、两后端目录、隔离路径、三设备筛选、全部 52 条当前工艺的详情及非空图谱、未知设备检查均通过。两个系统分别在 5173/8003 和 5174/8004 独立提供服务。Chrome 实测设备库、总览、两端三种筛选与图谱以及专家端英文旧名检索。
- 专家端 compiler_legacy、test_openfire_execution、test_execution_tasks、test_device_execution_schema、test_agent_integration 共 133 项通过。使用离线模型替身。COOKING_LEGACY_ROOT 指向隔离目录 fixtures，将 20260707-cooking-v3/Auto_Recipe/storage/robot_function_mapper.py 与仓库 golden/baseline 的 standard_process、process_reference、btbu、midea 样本按原测试路径放入隔离目录。两道旧工艺的翻译与调用对照均通过。
- 共享核心 pytest 4 项、管理前端 npm test 8 项通过。两套 npm run build 均通过，产物输出到隔离目录 build-frontend 与 build-cook-database。管理端有大于 500 kB 的分包警告。
- **未通过的独立旧检查**。启用 COOKING_CHECK_LIBRARIES 的专家前端 check-interface.mjs 在第 175 行要求工作区有 dish_腐竹炒肉片。注册表有该资产，原库和副本的业务范围均不包含它，/api/recipes 也未返回它。未改动范围、断言或历史记录，后续旧检查未执行。专项浏览器检查与接口检查另行通过。
- **未核验范围**。本机配置的 Neo4j 端口 7687 无监听，未读取在线节点、未写入图数据库。已核查 projector.py 的标签集合，无专用 Device 标签，49 个本地投影均为 pending，来源修订与内容一致。真实模型输出、硬件执行以及所有可能的历史自由文本未穷举。静态扫描和页面抽测不保证未来外部内容无旧称。

## 实际运行截图

### 专家系统设备库

![专家系统](device-naming/expert.png)

### 知识库数据总览

![知识库系统](device-naming/database.png)

|设备|专家系统|知识库管理系统|
|---|---|---|
|BTBU机械臂|[筛选及图谱](device-naming/expert-btbu_robot.png)|[详情及图谱](device-naming/database-btbu_robot.png)|
|美的微蒸烤一体机|[筛选及图谱](device-naming/expert-midea_steam_roast.png)|[详情及图谱](device-naming/database-midea_steam_roast.png)|
|家庭明火炒菜机|[筛选及图谱](device-naming/expert-openfire_household.png)|[详情及图谱](device-naming/database-openfire_household.png)|

## 本轮修改清单

按执行前文件内容摘要核对，另列新增文件。排除临时隔离副本、构建产物和日志。

- `cook-code-v2/README.md`
- `cook-code-v2/docs/codex-kb/API.md`
- `cook-code-v2/docs/codex-kb/CONTRACT.md`
- `cook-code-v2/docs/codex-kb/TASKS.md`
- `cook-code-v2/docs/codex-kb/reference/cooking-kb-design.md`
- `cook-code-v2/docs/integration/FRONTEND_BACKEND_HANDOVER.md`
- `cook-code-v2/frontend/check-interface.mjs`
- `cook-code-v2/frontend/src/components.jsx`
- `cook-code-v2/frontend/src/execution.jsx`
- `cook-code-v2/frontend/src/knowledge-base.jsx`
- `cook-code-v2/frontend/src/legacy-pages.jsx`
- `cook-code-v2/frontend/src/legacy/views.jsx`
- `cook-code-v2/frontend/src/main.jsx`
- `cook-code-v2/frontend/src/pipeline-pages.jsx`
- `cook-code-v2/frontend/src/presentation.js`
- `cook-code-v2/frontend/src/process.jsx`
- `cook-code-v2/src/apps/api/main.py`
- `cook-code-v2/src/cooking/agent/service.py`
- `cook-code-v2/src/cooking/devices/identity.py`
- `cook-code-v2/src/cooking/devices/openfire_rules.py`
- `cook-code-v2/src/cooking/devices/schemas.py`
- `cook-code-v2/src/cooking/devices/schemas/midea_recipe.schema.json`
- `cook-code-v2/src/cooking/devices/service.py`
- `cook-code-v2/src/cooking/execution/tasks.py`
- `cook-code-v2/src/cooking/infra/legacy_migration.py`
- `cook-data-core/src/cook_data_core/contracts/devices.py`
- `cook-data-core/src/cook_data_core/contracts/schemas/midea_recipe.schema.json`
- `cook-data-core/src/cook_data_core/devices.py`
- `cook-data-core/src/cook_data_core/editing.py`
- `cook-data-core/src/cook_data_core/service.py`
- `cook-data-core/tests/test_device_names.py`
- `cook-database/README.md`
- `cook-database/backend/main.py`
- `cook-database/docs/API.md`
- `cook-database/docs/BACKEND-GAPS.md`
- `cook-database/src/App.jsx`
- `cook-database/src/pages/Dashboard.jsx`
- `cook-database/src/pages/RecordDetail.jsx`
- `cook-database/src/pages/Records.jsx`
- `cook-database/src/pages/RecycleBin.jsx`
- `cook-database/src/styles/main.css`
- `cook-database/src/utils/data.js`
- `cook-database/tests/device-naming.cjs`
- `docs/CODEX-COOKINGSYSTEM.md`
- `docs/CURRENT-ARCHITECTURE.md`
- `docs/DEVICE-NAMING-REPORT.md`
- `docs/DEVICE-NAMING.md`
- `docs/device-naming/database-btbu_robot.png`
- `docs/device-naming/database-midea_steam_roast.png`
- `docs/device-naming/database-openfire_household.png`
- `docs/device-naming/database.png`
- `docs/device-naming/expert-btbu_robot.png`
- `docs/device-naming/expert-midea_steam_roast.png`
- `docs/device-naming/expert-openfire_household.png`
- `docs/device-naming/expert.png`
- `scripts/check_device_naming.py`
