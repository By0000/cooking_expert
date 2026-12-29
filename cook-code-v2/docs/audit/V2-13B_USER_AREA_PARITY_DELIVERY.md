# V2-13B 用户功能区与执行任务交付报告

2026-12-17 · D:/work/cook-code-v2

四页已接入 V2 接口，真实数据 SSR 与接口验收通过。1440×900 新旧浏览器截图比对为 **NOT VERIFIED**。V2-14 的六道重编译仍受阻，未更改这些菜谱状态。

## 旧版区块与实现

参考 D:/work/cooking-code/CulinaryMaster/src，只读。以下前端文件位于 frontend/src。

|旧版页面和区块|本轮实现|真实来源与行为|
|---|---|---|
|PagesPipeline.Replication · 菜谱视频样本 replica-dish-strip、replica-dish-list|replica.jsx / Replication|GET /api/recipes 与 catalog.js 交集。直接打开默认宫保鸡丁，53 项横向滚动，封面与视频按 ID 匹配|
|视频播放 replica-video-panel、video-meta|replica.jsx、legacy/views.jsx / VideoPlayer|两个 MP4 和浏览器文件对象，loadedmetadata 获取时长，切换或卸载释放对象 URL|
|菜谱处理结果 replica-result-grid、recipe-service-output、refined-output-steps|replica.jsx、user-data.js|原文优先，缺字段使用 canonical。精细化只取 refined 或独立快照。按序号对照原文，不推断时间戳|
|处理说明 parse-status、processing-comparison、下一步|replica.jsx、api.js|POST /api/recipes/{id}/refine，SSE progress、refined_saved、complete/error，GET /refined。保存后自动续跑，待审不自动批准|
|RecipeToGraph · 选择菜谱 r2g-input-grid、上传 / 新建菜谱、批量导入|pipeline-pages.jsx、entry.jsx / RecipeEntryPanel|POST /api/jobs，单份表单和文件读取、复用 RecipeImportPanel 的多文件处理与 Outcome；批量按钮打开导入面板|
|菜谱输入 processing-recipe、生成流程图 processing-progress|legacy/views.jsx / RecipeDisplay、ProgressIndicator|有精细化层时优先使用，缺失时展示普通步骤。按钮读取 /graph/layered，不写 Neo4j|
|图谱生成结果 processing-graph-viewer、r2g-lightbox、processing-output-summary|layered.jsx、legacy/views.jsx / GraphViewer|服务端 SVG，按图内 graph-node 数量统计，缩放、拖动、下载。保留历史 JSON、兼容警告及单独语义图|
|RecipeToProcess · 选择菜谱和设备 r2p-input-grid、工艺输入|pipeline-pages.jsx / RecipeToProcess|GET /api/devices。缺失或过期时 POST /process，GET /process 读取 metadata，再 POST /execution|
|机械臂 processing-file-viewer、processing-call-list|legacy/views.jsx / ProcessFileViewer|execution.calls 顺序原文、警告、audit 异常与折算详情，下载换行分隔文本|
|美的 midea-workflow-viewer、midea-workflow-list|legacy/views.jsx / MideaWorkflowViewer|cooking_workflow 的动作、执行方、确认、参数、函数编号，下载仅含菜名、设备类型、版本、工作流的 JSON|
|工艺文件已保存 processing-output-summary、下一步|pipeline-pages.jsx、main.jsx|HIT/MISS、资产编号和版本，保留 StepLayers 和 SavedDeviceProcesses 折叠视图，向执行中心传递当前选择|
|ProcessExecutionV2 · 任务准备 execution-task-setup|execution.jsx / ExecutionCenter|从 /assets 匹配菜谱、设备和工艺版本。可先创建，也可加载或生成时创建|
|当前任务 dispatch-overview、任务关系 dispatch-flow|execution.jsx|任务状态、文件版本、核对和事件数，未接入设备遥测|
|执行步骤 / 执行文件 dispatch-main-grid、dispatch-steps-table|execution.jsx、user-data.js|GET /api/assets/artifact/{id}?revision= 指定版本，文本和步骤切换。人工确认后可等待或取消|
|任务详情 execution-task-details、日志 execution-task-logs、任务记录 execution-task-history|execution.jsx|任务详情和升序事件来自服务端，点击历史任务重新加载|

## 文件与边界

- 前端入口及公共修改为 frontend/src/main.jsx、components.jsx、api.js、layered.jsx、frontend/check-interface.mjs。新页面与数据组件为 replica.jsx、pipeline-pages.jsx、entry.jsx、execution.jsx、user-data.js、legacy/views.jsx。采用现有 Icon 和内联图标，无新增依赖。
- 新增 legacy/styles.css、unified.css、midea-workflow.css、scoped.css。前两份旧样式限定在 .v13-user，移除外部字体请求。原有 user-redesign.css、external-graph.css、execution.css 与旧仓库一致。frontend/public/videos/ 下复制 kung-pao-chicken.mp4、tomato-eggs.mp4，分别绑定宫保鸡丁和西红柿炒鸡蛋。没有视频解析。
- 后端修改 src/apps/api/main.py、src/cooking/infra/registry/schema.sql，新增 src/cooking/scope.py、config/scope_53.json、src/cooking/execution/{__init__,tasks}.py。新增 tests/unit/test_execution_tasks.py，更新 README.md。保留原有 V2-14 修改，未提交 Git。
- 检索新增页面和移植组件，未引入 localStorage 业务存储、mock/pipeline、模拟进度、置信度或自动推进。智能问答保留占位。没有真实派发、删除接口或管理页面改造。

## 任务后端

GET/POST /api/execution-tasks 为列表和创建，GET /api/execution-tasks/{task_id} 读取详情。以下动作均为该任务下的 POST。execution_tasks 存放当前状态和两类资产版本，execution_task_events 按 event_id 升序追加。首次打开库幂等建表，触发器拒绝更新、删除日志。

|动作|条件与结果|事件|
|---|---|---|
|创建|53 个 ID 以外返回 403 out_of_scope，非法设备 422，工艺缺失或不匹配 409。初态 prepared|created|
|artifact|限 prepared，校验真实版本、菜谱、设备与可用来源。重复关联同版本幂等，更换后重算核对要求并清除确认|artifact_loaded 或 artifact_generated|
|acknowledge|限 prepared 且已加载需核对的有效文件，同版本重复确认幂等|warnings_acknowledged，含文件引用|
|wait-for-device|重新查验有效文件，按需核对，转 waiting_device，重复幂等|waiting_device_declared，含文件引用和 ack_event_id|
|cancel|prepared 或 waiting_device 转 cancelled，重复幂等，保留文件，拒绝后续操作|cancelled|

任务变更与事件同事务。生成文件独立提交，关联失败时可以重新加载。旧工艺版本可关联匹配文件，新生成遵循 V2-14 当前标准工艺校验。dispatch_available 与 device_connected 均为 false。GET /api/devices 返回适配能力，旧 /execution 接口仍返回 dispatched=false。

## 验收记录

- npm --prefix frontend run build 通过。node frontend/check-interface.mjs 静态检查通过。另在 .tmp/parity13 的独立 SQLite 和资产副本运行本地 API，设置 COOKING_CHECK_API=http://127.0.0.1:18813、COOKING_CHECK_GRAPH_COMPAT=1 后再次执行，四页真实数据 SSR、目录 53 项、宫保鸡丁/西红柿炒鸡蛋/冬笋炒肉丝历史 SVG 兼容检查通过。完整列表 264 条可见记录，用户目录只使用白名单。
- Windows 默认 pytest 临时目录 ACL 拒绝访问。PowerShell 设置 $env:PYTHONPATH='src;.tmp' 后执行 py -m pytest -p no:tmpdir -p no:cacheprovider -p pytest_plugin_v214 -q --tb=short。沿用临时插件按 UUID 单独创建 tmp_path。全量 321 passed、7 failed，含 V2-12B SVG/JSON 回归。追加 tests/unit/test_execution_tasks.py 单跑 3 passed，覆盖两类适配器、跨设备与失效版本拒绝、确认重置、等待、取消、只追加触发器、事务回滚和生成后关联失败的恢复。
- 与 V2-14 的 318 passed、7 failed 对照，无新增失败。仍为 tests/boundary/test_imports.py 四项、缺失 secrets.toml.example、冻结七表断言、neo4j 依赖声明。完整日志 .tmp/final13.log。
- 运行库前后 SHA-256 均为 2bf5a6a9ee152ff2ca4afbffe9a0ec422bb241dd0e4187bd8a3b2bcff50b2329。1670 个文件按路径、SHA-256、mtime_ns 排序 JSON 汇总所得 SHA-256 均为 fd8288855b9c7a5d4de2cdf8091f25625d7560f46b8e31eb83d3d47eeef59836。生产库未迁移或写入。

## 尚未验证和后续工作

53 道中缺 refined 45 道，缺 raw 1 道，缺 process 6 道。V2-14 首道标准化连接被拒绝，宫保鸡丁、番茄炒鸡蛋、联调验证鸡肉土豆炖菜20261028B、西红柿炒鸡蛋、酸辣土豆丝、青椒炒肉丝仍需在真实模型可用后重新预检。未将历史精细化内容当作新编译成功。

Chrome 无头启动因 Windows 拒绝访问退出，Edge 窗口读取超时。1440×900 四页新旧截图、视频实际播放、全屏及下载交互为 NOT VERIFIED。已完成源码与 SSR 核对，无法据此确认像素级一致。真实模型端到端生成未验证。没有测试真实设备或 Neo4j 写入。
