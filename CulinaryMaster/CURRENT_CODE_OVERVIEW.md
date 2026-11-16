# 智能烹饪专家系统：当前代码现状

> 更新日期：2026-10-27。本文以当前仓库实际入口和代码为准，记录本地资源管理/模拟任务能力，以及外部 Python 服务的开发环境接入与启动边界。

## 1. 项目定位与运行方式

当前项目是 React + TypeScript + Vite 的前端单页应用，含八个用户可见页面以及一个隐藏的 `modeling` 兼容键。菜谱、设备、工艺记录和任务主要保存于当前浏览器的 localStorage；菜谱精细化与外部工艺/图谱通过开发代理连接独立的 Python 服务。Python 服务代码不在本仓库中；开发模式下可由 Vite 本机启动器启动 5001 和 8003 服务，两个后端均使用 FastAPI + Uvicorn。5001 的依赖和运行时验证仍待完成。执行中心仍是本地模拟，不连接真实设备。

运行命令：

- `npm run dev`：开发服务。
- `npm run build`：先执行 `tsc -b`，再进行 Vite 生产构建。
- `npm run preview`：预览构建后的生产版本。

运行 `npm run dev` 并打开首页后，可使用“一键启动 Python 服务”启动或检查 5001 菜谱细化服务和 8003 工艺/图谱服务。该按钮不能启动提供当前网页的 Vite 前端本身，仅存在于开发模式；Python 依赖需预先安装，生产预览不提供本机进程启动能力。

服务启动相关代码分工如下：`src/services/localServices.ts` 是首页调用的状态/启动/停止客户端；`vite-local-services.cjs` 是仅在 Vite `serve` 阶段启用的本机中间件，负责健康检查和 Python 子进程生命周期；`vite.config.ts` 与 `vite.config.js` 同步注册该中间件并配置 `/api/r2c` → 5001、其他 `/api` → 8003 的开发代理。

`src/main.tsx` 挂载 `src/App.tsx`，导入基础样式 `src/styles.css` 和统一样式 `src/styles/unified.css`。执行中心另导入 `src/styles/execution.css`。

`App` 使用组件状态保存当前页面、预置菜品名称和选中的视频。没有 URL 路由；切换页面不会改变 URL，刷新后回到首页与默认样本“宫保鸡丁”。本地资源和任务记录不因正常刷新而清空，但当前页面和视频选择状态不会持久化。

## 2. 当前页面入口

| 导航 | 当前组件 / 文件 | 实际职责 |
| --- | --- | --- |
| 首页 | `Home` / `src/pages/Home.tsx` | 展示当前资源统计、统一四步业务流程和事件驱动的最近动态；开发模式下可一键启动并查看 5001、8003 Python 后端状态，不提供自动演示开关。 |
| 菜谱库 | `RecipeLibrary` / `src/pages/RecipeLibrary.tsx` | 菜谱列表、详情、搜索、新增、编辑、删除；新增菜谱支持导入 JSON/TXT 并在保存前校对；详情以四宫格展示食材、基础步骤、已保存精细化步骤和烹饪流程图谱。 |
| 视频库 | `VideoLibrary` / `src/pages/VideoLibrary.tsx` | 视频列表、搜索、预览、本地上传、删除、绑定菜谱和进入复刻；原卡片内显示前端模拟解析阶段与进度。 |
| 设备库 | `DeviceLibrary` / `src/pages/DeviceLibrary.tsx` | 登记和编辑设备名称、类型、状态与能力，支持搜索及删除；叠加运行灯和温度模拟，不覆盖登记状态。 |
| 工艺文件库 | `StandardProcessLibrary` / `src/pages/StandardProcessLibrary.tsx` | 展示工艺编号、菜谱、设备、版本、时间及状态；支持搜索、查看、下载、删除和进入执行中心。 |
| 烹饪大师复刻 | `Replication` / `src/pages/PagesPipeline.tsx` | 关联视频与菜谱；按用户操作调用精细化服务，保存结果后可提交外部工艺流水线；保留视频预览、结果放大、全屏与暂停功能。 |
| 智能处理 | `src/pages/IntelligentProcessing.tsx`（历史兼容组件） | 当前不可从侧边导航进入；旧 `modeling` 链接由 `App` 兼容映射到执行中心。 |
| 执行中心 | `ProcessExecutionV2` / `src/pages/ProcessExecutionV2.tsx` | 选择菜谱与设备，加载或生成匹配工艺，创建、开始、取消模拟任务，查看进度、日志和历史记录。 |
| 烹饪问答 | `CookingQA` / `src/pages/CookingQA.tsx` | 基于当前预置样本，通过关键词规则回答食材、步骤、温度、时间和设备问题；不调用模型。 |

`src/components/Layout.tsx` 负责统一导航和环境说明，`src/components/UI.tsx` 提供通用组件。`src/components/WorkflowNav.tsx` 将用户流程统一为“选择菜谱 → 视频与复刻 → 工艺准备 → 执行中心”；外部工艺生成入口位于复刻页，工艺文件库管理生成记录，执行中心还可为未匹配菜谱生成 mock 工艺。

## 3. 数据模型与本地存储

`src/models/` 已定义五类实体，资源关联与任务记录使用稳定 ID：

| 模型 | 定义文件 | 主要字段 |
| --- | --- | --- |
| Recipe | `recipe.ts` | id、name、category、ingredients、steps、refinedSteps、status、createdTime |
| Video | `video.ts` | id、recipeId、title、url、duration |
| Device | `device.ts` | id、name、type、capability、status |
| ProcessFile | `process.ts` | id、recipeId、deviceId、version、commands、status |
| ExecutionTask | `task.ts` | id、recipeId、deviceId、processId、status、logs、时间、名称/版本/指令/步骤快照、completedSteps、nextStepAt |

持久化服务位于 `src/services/`：

| 服务 | localStorage 键 | 补充职责 |
| --- | --- | --- |
| `recipeStore.ts` | `culinary-master:recipes:v1` | 从 pipeline 初始化四份菜谱，保存编辑和精细化结果；StoredRecipe 另含 sourceName 和 image。 |
| `recipeFileImport.ts` | 不另建存储键 | 在浏览器本地解析不超过 2 MB 的 JSON/TXT 菜谱，映射菜名、分类、食材和步骤到新增表单；不向服务器上传文件内容。 |
| `videoStore.ts` | `culinary-master:videos:v1` | 保存视频元数据与菜谱关联；本地 Blob URL 仅在当前文档的内存 Map 中维护。 |
| `deviceStore.ts` | `culinary-master:devices:v1` | 初始化演示设备，校验设备记录，判断状态与接口能力是否允许模拟执行。 |
| `processStore.ts` | `culinary-master:process-files:v1` | 初始化样本工艺，保存生成结果，按菜谱快照、设备和可用状态匹配工艺。 |
| `executionTaskStore.ts` | `culinary-master:execution-tasks:v1` | 创建、开始、取消、推进任务，并保存独立快照及日志。 |
| `useExecutionTasks.ts` | 不另建存储键 | 订阅任务变更事件和浏览器 storage 事件，供首页及执行中心更新任务视图。 |
| `simulation/simulationEventBus.ts` | `culinary-master:simulation-events:v1` | 类型化发布和读取菜谱、视频、复刻、工艺、设备、任务与系统事件；通过自定义事件刷新打开页面。 |
| `simulation/recipeSimulation.ts` | 不另建存储键 | 模拟菜谱分析状态从 processing 推进到 ready。 |
| `simulation/videoSimulation.ts` | 不另建存储键 | 模拟视频加载、动作识别、步骤提取、完成和暂停。 |
| `simulation/deviceTelemetry.ts` | 不另建存储键 | 按时间周期提供空闲、准备、执行中、完成及温度模拟遥测。 |

未保存过相应资源时，服务以预置数据作为初始来源；任务初始为空。默认设备为机械臂A和微蒸烤一体机A，后者初始离线且未声明样本接口能力，不能作为当前样本指令的可执行目标。执行页读取设备库，不再在当前入口硬编码设备选择。

数据仅属于当前浏览器和当前站点 origin；更换主机、端口或浏览器不会自动共享记录。清除站点存储会丢失本地修改与历史任务，没有服务端备份或跨用户同步。

## 4. 保留的 pipeline 样本

`src/mock/pipeline.ts` 直接导入 `src/mock/pipeline/` 的 JSON 和 `*-robot.txt?raw`，组成 `pipelineRecipes`。这些样本仍是初始化、复刻展示及原始工艺的来源；此次阶段开发和最终检查没有改动或删除原始 mock 数据。

| 菜品 | 食材 | 简单 / 精细化步骤 | 图谱阶段 / 抽象步骤 / 具体步骤 | device. 调用行 |
| --- | ---: | ---: | ---: | ---: |
| 宫保鸡丁 | 10 | 9 / 9 | 3 / 5 / 9 | 24 |
| 西红柿炒鸡蛋 | 6 | 8 / 8 | 3 / 5 / 8 | 16 |
| 酸辣土豆肉丝 | 13 | 10 / 10 | 3 / 5 / 10 | 25 |
| 青椒炒肉丝 | 9 | 6 / 6 | 3 / 5 / 6 | 11 |

每道菜保留四类文件：

- `*-standardized.json`：标准化食材和步骤。
- `*-refined.json`：精细化样本，可能附带内部追踪报告。
- `*-graph.json`：阶段、抽象步骤、具体步骤、依赖及输入/输出状态。
- `*-robot.txt`：原有机械臂文本，包含动作调用、名称映射、忽略说明和人工核对警告。

`graphCounts()` 和 `graphStepRows()` 仍可在内部统计、展平样本图谱。重复的原始 step_id 通过 abstractId/step_id 组合为前端定位键，不改写源文件。

`public/videos/` 和 `public/images/dishes/` 保留宫保鸡丁、西红柿炒鸡蛋的两个视频和对应封面；另两份样本只有视频记录，没有可播放媒体，页面明确显示空状态。时长来自浏览器媒体元数据；没有步骤级视频时间戳时不制造时间点。

## 5. 已形成的业务闭环

当前可演示的主流程为：

首页 → 菜谱选择 → 视频预览与关联 → 大师复刻 → 保存精细化菜谱 → 加载或生成匹配工艺 → 选择设备并创建任务 → 模拟执行 → 进度与日志反馈。

### 菜谱、视频与精细化

- 菜谱新增、编辑、搜索和删除在本地资源库完成，pipeline 文件不随编辑变化。
- 视频用 recipeId 关联菜谱，进入复刻前检查关联是否有效。
- 预置菜谱的复刻结果来自本地 refined 样本，不是对上传视频进行 AI 解析；自定义菜谱的模拟结果保留基础步骤。
- 精细化保存按 recipeId 更新 refinedSteps，不覆盖其他已编辑字段。
- 上传视频保存元数据，但不保存文件二进制；刷新后 Blob URL 失效，需重新上传，页面提供明确提示。

### 工艺生成、管理与匹配

- StoredProcessFile 在基础模型上增加 recipeSnapshot、steps、source 和 createdAt。
- 菜谱内容与原始样本一致时可使用完整 robot 文本；菜谱修改或新增后只生成注释式 mock 工艺，不借用旧样本设备指令。
- 匹配工艺要求 recipeId、deviceId、菜谱内容快照相符，状态为 generated 或 published，并具有执行步骤。
- 工艺库和执行中心读取同一份本地记录；查看和下载保留原始警告、忽略说明与名称映射。
- 工艺删除须确认，已创建任务的指令和步骤快照保留。
- 模型包含审核相关状态，但当前没有独立的审核、发布或版本审批工作流；版本号为本地生成逻辑，不是服务端版本治理。

### 模拟执行与反馈

- 任务状态包含 pending、running、completed、failed、cancelled，界面对应等待执行、执行中、已完成、执行失败、已取消。
- 创建和开始任务会核对当前菜谱、设备及匹配工艺；设备必须为 online 且声明 BtbuCookingDeviceAPI 能力。
- 有人工核对警告的文件需要先勾选确认；确认只允许模拟操作，不代表真实设备适配审核通过。
- 同一设备已有运行任务时不能开始另一任务；重复创建同菜谱、设备和工艺的活动任务会复用已有记录。
- 点击“开始模拟执行”后，执行中心会按 `simulationStepMs` 自动推进步骤，直至任务完成；不需要再点击“推进下一步”。
- `nextStepAt` 作为自动模拟计时点持久化；刷新或返回执行中心后会根据该时间点继续补进度，但不存在浏览器关闭期间仍运行的后台服务。
- 日志记录创建、开始、步骤完成、后续步骤开始、完成、取消或失败。运行时设备不可用会将任务置为 failed。
- 历史任务使用创建时的名称、版本、指令和步骤快照；资源删除后仍可查看历史记录。

### 事件驱动的运行感模拟

- `SimulationEventBus` 保存最多 60 条本地模拟事件，并以浏览器自定义事件通知首页、资源库和任务视图刷新。
- 菜谱库进入后会为现有菜谱启动一次前端分析：状态短暂变为 `processing`，随后恢复 `ready`；不调用真实 AI。
- 视频预览会依次显示加载、动作识别、步骤提取和完成；完成时显示固定的模拟动作置信度，关闭预览会取消未完成计时器并记录暂停事件。
- 复刻与工艺生成只增加阶段提示，最终仍调用既有 `saveRefinedSteps` 和 `generateMockProcess`；不会生成新的页面或改变结果结构。
- 设备遥测只叠加展示运行状态与蒸烤温度；设备库中的 `online/offline/busy/maintenance` 仍由用户登记状态决定。
- 当前入口不自动启动演示编排；菜谱、视频和设备的模拟服务只在对应页面或用户操作触发时运行。

## 6. UI 统一与保留代码

当前页面沿用蓝灰色控制台视觉语言，统一标题、导航、卡片、颜色和移动布局。未取得独立的配餐系统设计规范，因此不是按外部规范逐项比对后的视觉验收。

用户导航不再直接展示 DAG、超图、RAG 流程或内部数据结构。原来的建模/智能处理入口已从当前导航移除，旧 `modeling` 链接兼容映射到执行中心；复刻页移除 complete JSON、内部分类轨迹等技术展示；工艺文件中的设备调用和核对警告仍保留，不能为隐藏算法而删掉安全上下文。

以下历史实现仍保留，但不能据其内容描述当前入口能力：

- `src/pages/Pages.tsx` 与 `src/mock/data.ts`。
- `src/pages/PagesReal.tsx` 与 `src/mock/realData.ts`。
- `src/pages/PagesPipeline.tsx` 内的 Dashboard、KnowledgeModeling、旧 ProcessExecution 及分层图谱辅助代码。
- `src/services/api.ts` 的固定 Promise 演示服务，当前页面未使用其作为真实接口。

当前执行入口仅为 ProcessExecutionV2；当前没有独立的智能处理用户入口，执行中心是旧建模链接的兼容去向。

## 7. 已知边界与待建设范围

- 本地存储只是模拟数据库，没有账号权限、服务端同步、备份恢复或多人并发保障。
- 资源与任务已使用 ID 关联，但 App 的部分页面联动仍依赖预置 caseName/sourceName；不是所有模块都已改成通用 recipeId 上下文。
- 自定义菜谱可在视频库关联并进入复刻；精细化结果可保存并提交外部流水线，也可在执行中心选择和生成 mock 工艺；问答页仍以预置样本上下文为主，历史智能处理组件不属于当前可达流程。
- 问答读取 pipeline 样本，不保证反映菜谱库的后续编辑；不具备模型推理或知识服务检索能力。
- 设备“在线”只代表手动登记状态，能力字段也不代表实际适配认证；当前温度和运行灯是模拟遥测，不是微蒸烤专属通信协议或真实遥测。
- 图谱和历史代码仍有 any 等弱类型区域，新模型没有覆盖所有内部样本契约；本地存储读取校验和错误处理也不是统一 schema 系统。
- 样式仍通过 Google Fonts 加载字体，断网或访问受限时使用回退字体，不能保证完全离线字体外观一致。
- 当前没有提交到仓库的自动化测试套件；本次验收使用临时脚本，结束后已清理，后续改动需要重新验证。
- 外部精细化、工艺和图谱接口已完成前端接线与静态契约核对；5001 已迁移为 FastAPI + Uvicorn，需完成服务运行时和依赖验证，因此尚未完成全链路及图数据库端到端验收。审核 UI、真实设备适配与真实执行仍未接入。
- 执行中心及设备状态仍是前端模拟，不会因机械臂候选文件生成成功而代表真实设备适配或已执行。

## 8. 2026-10-09 最终检查结果

本次在构建后的生产预览版本中，使用隔离的无界面 Chrome 配置验证，不接触用户已有浏览器数据：

1. `npm run build` 通过：TypeScript 检查和 Vite 生产构建成功。
2. 当时验收覆盖 9 个路由键（含隐藏的 `modeling` 兼容键）在 1440px、768px、390px 下的页面/尺寸检查；当前用户可见页面为首页加 7 个侧边导航页面，共 8 页。无页面横向溢出，导航标签可见。
3. 完整主流程通过，宫保鸡丁任务实际推进 9 步至完成；刷新后任务 ID、进度和日志保留。
4. 工艺下载、取消删除、确认删除、历史快照、缺失工艺生成及工艺库同步通过。
5. 菜谱新增、搜索、编辑、删除与刷新持久化通过；设备新增、编辑、删除和离线执行限制通过。
6. 自定义菜谱与设备的 mock 工艺生成、任务取消及删除资源后保留历史记录通过。
7. 视频本地上传、绑定、预览、刷新失效提示和删除通过；本地问答建议和输入发送通过。
8. 浏览器无运行异常、本地资源无加载错误；现有外部请求为 Google 字体，不涉及后端或真实设备。
9. `git diff --check` 无空白错误，仅有 LF/CRLF 换行提示；mock 与媒体文件无本轮改动。
10. 临时验收脚本、下载文件及浏览器配置已清理，测试预览服务已停止；未创建 Git 提交。

## 9. 文档与后续维护约定

- `CURRENT_CODE_OVERVIEW.md` 维护当前实现概览，不以历史目标替代已实现能力。
- 需求与阶段清单位于 `修改内容.md`；Phase 0–7 的本轮前端演示建设与最终检查已完成。
- 工作记录统一保存在仓库的 `工作记录/` 文件夹；按日期新增或补充，不再在根目录创建新的 WORKLOG。
- `工作记录/WORKLOG_2026-09-19.md` 是历史记录，不能代替当前入口说明；外部流水线和接口接线记录见 `工作记录/WORKLOG_2026-10-22.md`。
- 后续进入新范围前先确认需求；保留用户未提交改动，不擅自清理历史代码或原始 mock。

## 10. 2026-10-11 导航、命名与视频交互调整

根据首页和业务流程使用反馈，本轮仅调整前端入口与文案，不改变本地数据模型、样本文件或模拟执行规则：

- 首页删除重复的“资源快捷入口”卡片区，只保留统计、统一四步流程和最近动态；菜谱库、视频库等资源仍从左侧导航进入。
- 流程导航统一为“选择菜谱 → 视频与复刻 → 工艺准备 → 执行中心”，第一步直接进入菜谱库，避免点击输入后默认跳到视频库。
- 侧边栏移除独立“智能处理”菜单项。`IntelligentProcessing.tsx` 暂保留历史代码，但不再是当前可达的业务入口；`PageKey` 和 `App` 留有兼容映射，使旧链接转到执行中心而不白屏。
- 复刻结果页移除“查看菜谱库”和“查看智能处理结果”重复按钮，保存精细化菜谱后通过统一流程或左侧导航继续操作。
- 执行相关标题和入口统一使用“执行中心”，覆盖执行页标题、设备库入口和图谱步骤检查器入口；工艺文件库描述同步说明与执行中心共用记录。
- 视频库关联文案明确为“选择此视频对应的菜谱”，强调这是资源绑定，不代表视频已被 AI 自动解析。
- 复刻页视频播放器新增“放大视频”按钮和独立弹窗，支持原生播放控制、自动播放和关闭；原有菜谱结果的放大、浏览器全屏和暂停功能保留。

本轮验证：`npm run build` 通过，TypeScript 检查与 Vite 生产构建成功；`git diff --check` 未发现新增空白错误，仅保留既有换行格式提示。历史页面中的旧建模文字和链接不代表当前入口能力，后续清理需单独确认范围。

## 11. 2026-10-13 运行感增强

新增 `src/services/simulation/` 类型化模拟层。`SimulationEventBus` 将菜谱分析、视频解析、复刻阶段、工艺生成、设备遥测和任务推进写入当前浏览器的事件记录，并通过自定义事件刷新已打开页面。菜谱库自动展示“AI 优化处理中 → 已识别 · 已优化”，视频预览弹窗展示加载、动作识别、步骤提取和模拟置信度，复刻与工艺生成保留原按钮和结果，只增加异步阶段提示。执行中心继续使用 `executionTaskStore` 的 `pending/running/completed`，开始后由页面计时器自动推进；设备库只叠加空闲、执行中、完成、等待及温度模拟遥测，不覆盖登记状态。

首页不再提供 `Demo Mode` 开关，也不会通过定时器串联页面或自动创建任务；运行感事件仍可由用户主动操作产生。最近动态优先显示事件总线产生的实时日志，菜谱、视频、精细化菜谱、工艺文件、设备和任务数量均从现有本地 store 读取并随事件刷新。视频库原卡片内同步显示最近分析阶段和进度，仅在用户主动预览或操作时显示分析阶段；中断分析会明确显示已暂停。设备遥测服务按阶段驱动运行灯及蒸烤温度（25℃、80℃、160℃），并发布设备运行事件；登记的在线/离线状态不变。菜谱详情徽标与列表共用同一 status 文案。

本轮补充验证：`npm run build` 通过（TypeScript 检查、Vite 生产构建，1920 modules transformed）；`git diff --check` 通过，仅保留既有 LF/CRLF 换行提示。日期版本记录见 `工作记录/WORKLOG_2026-10-13.md`。

## 12. 2026-10-16 菜谱流程图谱缩放

菜谱详情四宫格中的“烹饪流程图谱”复用工艺文件库的 `ProcessGraph` 和同一份 `graph.json` 数据，并增加了面向查看的缩放能力：

- `src/pages/RecipeLibrary.tsx` 的 `RecipeGraphPanel` 提供缩小、放大、重置和“放大查看”按钮，缩放范围为 65%–180%，当前百分比会显示在工具栏中。
- 卡片内图谱按缩放比例重新计算 SVG 的实际尺寸；放大后可在图谱视口内横向、纵向滚动，不会挤乱四宫格其他信息。
- “放大查看”使用通用 `Modal` 打开宽版图谱弹窗，弹窗中继续保留缩小、放大和重置控制，适合查看完整节点关系。
- `src/pages/StandardProcessLibrary.tsx` 的 `ProcessGraph` 新增可选 `zoom` 参数，默认值为 `1`，因此工艺文件库原有图谱展示保持不变。
- `src/components/UI.tsx` 的 `Modal` 支持可选 `className`，仅用于为图谱弹窗提供宽版布局；相关工具栏、滚动视口和弹窗样式位于 `src/styles/unified.css`。

本轮验证：`npm run build` 通过（TypeScript 检查、Vite 生产构建，1920 modules transformed）；`git diff --check` 未发现新增空白错误，仅保留既有 LF/CRLF 换行提示。

## 13. 2026-10-19 精细化服务接入与自动演示关闭

- 烹饪大师复刻页的“生成精细化菜谱”由用户主动点击后调用 `cooking-process` Stage 1 菜谱细化 SSE 服务，默认请求路径为 `/api/r2c/process`，开发代理转发至本机 5001 服务的 `/api/process`；可通过 `VITE_RECIPE_REFINEMENT_URL` 覆盖请求路径。
- SSE 的 `start`、`progress`、`complete` 和 `error` 事件由 `src/services/recipeRefinementService.ts` 解析；返回的菜名、食材和精细化步骤在复刻页展示，之后可保存完整精细化结果，或继续提交外部工艺流水线。
- 原有 Demo Mode 自动编排入口已从 `App` 移除，首页不再提供 Demo Mode 开关；刷新或进入系统不会自动跳转菜谱库、视频库、复刻页或执行中心。自动编排文件 `src/services/simulation/demoOrchestrator.ts` 已移除，不再保留自动跳转实现。
- 精细化服务位于工作区同级目录 `../cooking-process/backend/services/recipe`，需要配置 `DASHSCOPE_API_KEY`；当前项目已完成代码接线和生产构建验证，尚未在本机运行 recipe 后端进行端到端 SSE 验证。

## 14. 2026-10-22 外部工艺流水线与动态图谱接入

- `src/services/cookingProcessApi.ts` 通过同源 `/api` 请求外部 cooking Python 服务；`vite.config.ts` 和 `vite.config.js` 保留已有 `/api/r2c` → 5001 代理，并将其余 `/api` 请求代理到 8003。服务地址没有硬编码在 React 业务组件中。
- 烹饪大师复刻页仅在用户触发并完成精细化后，才把保存的菜名、食材和步骤提交至 `/api/auto-recipe/run`。待人工审核、流水线失败、工艺生成成功分别保存为工艺库记录；成功结果再请求机械臂候选文件与图谱导入。
- 流水线已产出结构化 JSON，但机械臂预览或执行步骤映射失败时，会保存失败阶段、错误和外部输出文件名/菜品 ID；若图谱导入成功，工艺详情仍能凭菜品 ID 查询并展示图谱。
- 菜谱详情用 Python 服务返回的 SVG 图谱；工艺文件详情通过 `/api/graph/dishes` 取得初始节点，并调用 `/api/graph/expand/{node_id}` 逐层加载阶段、抽象步骤、具体步骤及状态。无服务、无数据、空图和单次展开错误均在对应模块内提示。
- 从工艺库进入执行中心会定位用户选中的具体工艺版本；任务创建和开始均再次校验该版本与当前菜谱快照。执行中心仍只运行本地模拟，不会调用真实设备。
- 视频到简单菜谱的 `parseVideoToRecipe` 仅作为预留客户端契约，当前没有在页面流程调用；烹饪问答未接入外部对话。LLM 密钥不放入 React，Python 服务未启动，图数据库与外部服务尚未联调。

本轮验证：`npx tsc -b --pretty false` 通过；`npm run build` 通过（Vite 生产构建，1923 modules transformed）；`git diff --check` 通过，仅出现既有 LF/CRLF 格式提示。没有启动外部 Python 服务、连接数据库或向设备发送指令。

### 接口总览

前端服务封装集中在 `src/services/recipeRefinementService.ts` 与 `src/services/cookingProcessApi.ts`。开发环境代理配置在 `vite.config.ts` 和同步配置 `vite.config.js`：

| 前端路径 | 代理目标 | 协议用途 |
| --- | --- | --- |
| `/api/r2c/*` | `http://127.0.0.1:5001/api/*`（转发时去掉 `/api/r2c` 前缀） | cooking-process 菜谱精细化 SSE 服务。可通过 `VITE_RECIPE_REFINEMENT_URL` 覆盖前端请求路径。 |
| 其他 `/api/*` | `http://127.0.0.1:8003/api/*` | cooking Python 服务，包括 Auto_Recipe 流水线、机械臂候选文件生成和图谱读写。 |

下表列出当前页面实际使用的接口及主要数据契约。除精细化请求为 SSE 外，其他接口使用 JSON 请求/响应。

| 方法与路径 | 用途 | 请求要点 | 主要返回 / 页面处理 |
| --- | --- | --- | --- |
| `POST /api/r2c/process` | 根据复刻结果生成精细化菜谱 | `{ recipe: { name, ingredients, steps }, model_type, model_name, temperature }` | SSE `start`、`progress`、`complete`、`error`；完成结果先展示，点击保存或提交流水线时写入本地菜谱记录。 |
| `POST /api/auto-recipe/run` | 把已保存的精细化菜谱送入 Auto_Recipe | `{ source: "content", input_type: "structured_json", content: { name, ingredients, steps } }` | `status` 为 `ok`、`pending_review` 或 `failed`；成功时含 `output_filename` 和 `final_json`，待审/失败时返回对应文件及原因信息。 |
| `POST /api/auto-recipe/robot-preview` | 从结构化输出生成机械臂候选动作文件内容 | `{ filename }` | `filename`、`dish`、`calls`、`warnings`、`text`；这是候选文件预览，不是向设备发送指令。 |
| `POST /api/auto-recipe/import-graph` | 把结构化菜谱导入图数据库 | `{ filename }` | 菜品 ID、名称、阶段/抽象/步骤数量及 `skipped_abstract_groups`；前端保存导入状态与提示。 |
| `GET /api/graph/layered/{dish_id}` | 读取单个菜谱的分层 SVG | 路径参数为图数据库菜品 ID | `{ dish_id, name, svg }`；菜谱详情以 SVG 显示并提供缩放/放大查看。 |
| `GET /api/graph/dishes?dish_id={dish_id}` | 读取动态图谱起始节点和边 | `dish_id` 指定单菜品；服务端允许省略该参数取总览 | `{ nodes, edges }`；工艺详情用菜品节点和标签作为起始层。 |
| `GET /api/graph/expand/{node_id}` | 读取当前图谱节点的下一层 | 路径参数为图数据库节点 ID | `{ nodes, edges }`；点击菜品、阶段、抽象步骤或具体步骤时逐层获取后续节点/关系。 |

Python 服务还提供以下接口，但当前没有从本项目页面调用：

| 方法与路径 | 服务端用途 | 当前状态 |
| --- | --- | --- |
| `GET /api/auto-recipe/overview` | 输入、输出、审核和失败队列概览 | 工艺库使用浏览器本地记录，不读取此概览。 |
| `GET /api/auto-recipe/outputs/{filename}` | 按文件名读取结构化 JSON | 客户端已定义方法；当前流水线成功响应直接携带 `final_json`，因此未额外请求。 |
| `GET /api/auto-recipe/reviews/{dish_id}` | 查询人工审核记录 | 待审核状态会存入本地工艺记录，但审核详情页尚未建设。 |
| `POST /api/auto-recipe/reviews/{dish_id}/save`、`POST /api/auto-recipe/reviews/{dish_id}/approve`、`POST /api/auto-recipe/resume-review` | 修改/批准审核结果并恢复审核流水线 | 服务端提供；前端尚未接入审核操作。 |
| `GET /api/graph/layered` | 读取所有菜品的 SVG 图谱总览 | 当前菜谱详情按单个菜品读取，不调用总览接口。 |
| `POST /api/query`、`POST /api/neo4j/check`、`POST /api/neo4j/switch` | 服务端 Cypher 查询与 Neo4j 连接管理 | 当前前端不直接使用；连接凭据应仅由 Python 服务端管理。 |
| `GET /api/config`、`GET /api/neo4j/status`、`GET /api/health` | 查看服务配置摘要、图数据库连接摘要及健康状态 | 尚未接入前端服务状态页；config/status 响应的敏感字段需先修正，详见下方凭据边界。 |

视频解析目前不是已接入的 Python API：`cookingProcessApi.ts` 仅预留 `POST /api/video/parse` multipart 契约（字段 `recipe_id`、`video`），当前服务端没有对应路由，页面也不调用。烹饪问答没有新增外部对话请求。

### 请求生命周期与凭据边界

- 复刻页收到精细化服务的 `complete` 结果后，用户提交流水线时会先保存当前结果，再从菜谱 store 重读，避免将旧精细化数据提交给外部流水线。
- `/api/auto-recipe/run` 成功后，机械臂预览与图谱导入并行请求；各自结果独立处理。图谱导入失败时保留工艺及错误；机械臂预览或执行步骤转换失败时保存失败记录和外部输出引用。
- `requestJson` 统一处理 JSON、非 JSON 错误响应、HTTP 错误和服务连接失败；可取消的图谱/输出请求使用 `AbortSignal`。精细化服务按 SSE 事件解析，并支持用户取消。
- 前端业务请求只携带菜谱数据和外部输出文件名等业务字段，不把 LLM 凭据、Neo4j 密码写入 React 或浏览器存储。但静态检查外部 `cooking/server.py` 时发现：`GET /api/config` 当前返回 LLM key 前缀，`GET /api/neo4j/status` 响应包含 Neo4j password 字段；前端尚未调用这两个接口。Python 服务端应先完全省略/脱敏这些秘密字段，并确认管理接口的访问控制后，才能考虑向 UI 暴露或将相关服务暴露给不可信网络；部分掩码仍属于敏感信息，不应作为公开配置返回。
- 接口契约由前端代码和外部 `cooking/server.py` 静态核对；本轮未启动 5001/8003 服务或图数据库，故不代表真实运行时响应、网络连通、鉴权或数据库写入已验收。

## 15. 2026-10-22 新增菜谱文件导入

- 菜谱库新增菜谱弹窗支持选择 JSON 或 TXT 文件；文件大小限制为 2 MB，并在浏览器本地读取，不会上传到服务端。
- JSON 支持菜名、分类、食材和步骤等常见字段；TXT 按菜名、食材、步骤分段解析。导入内容先填入表单，可继续编辑和检查后再保存。
- 文件格式不支持或内容无法识别时在表单内显示错误；手动录入方式保留。编辑已有菜谱时仍使用原编辑表单。
- 验证：`npm run build` 通过（TypeScript 检查及 Vite 生产构建，1924 modules transformed）；`git diff --check` 通过。未增加文件解析后端接口。

## 16. 2026-10-23 首页一键启动后端服务

- 首页增加 Python 服务启动按钮与端口状态，启动本项目前端依赖的 5001 菜谱细化服务和 8003 工艺/图谱服务；Vite 前端本身在打开页面前已启动。
- 新增开发模式本机启动器，仅允许 loopback 本机请求，负责检查服务、启动尚未运行的后端，并在 Vite 退出时停止由其启动的进程。该控制接口不是生产构建的一部分。
- API 开发代理目标固定为 `127.0.0.1`，与本机服务绑定地址一致。
- 服务目录默认相对于项目邻居 `cooking-process` 和 `20260707-cooking-v3/cooking`；可通过 `CULINARY_RECIPE_SERVICE_DIR`、`CULINARY_PIPELINE_SERVICE_DIR` 覆盖路径，`CULINARY_PYTHON_EXECUTABLE` 覆盖解释器。服务依赖需预先安装；菜谱细化仍需服务端设置 `DASHSCOPE_API_KEY`。
- 本地接口启动不等于图数据库就绪：8003 的健康检查可能显示 Neo4j degraded；设备执行依然是模拟。
- 验证：此前 `npm run build` 通过（1925 modules transformed）；`git diff --check` 无新增空白错误，仅有仓库换行格式提示。5001 已从 Flask 切换到 FastAPI + Uvicorn；当前轮正在补齐依赖、独立启动脚本和运行时验证。此前已验证 8003 可启动并停止验证进程。
- 使用边界：先运行 `npm run dev` 打开前端，再点击首页按钮；按钮只启动两个 Python 后端，不会安装依赖、启动 Vite 前端、启动 Neo4j 或连接真实设备。

## 17. 2026-10-27 工作区路径统一

- 当前工作区根目录为 `D:\work\cooking-code`，`CulinaryMaster`、`cooking-process` 和 `20260707-cooking-v3` 为三个同级目录。
- 本地服务启动器从 `CulinaryMaster` 向上一级定位工作区根目录，再查找 `cooking-process/backend/services/recipe` 和 `20260707-cooking-v3/cooking`；不再依赖此前分散在 `D:\work` 下的旧绝对路径。
- 三个目录整体迁移时默认路径仍然有效；只有改变三者的相对目录关系时，才需要设置 `CULINARY_RECIPE_SERVICE_DIR` 或 `CULINARY_PIPELINE_SERVICE_DIR`。

## 18. 2026-11-08 用户端/管理端隔离改造阶段记录

- 第 1 步新增 `src/navigation/contract.ts`，定义页面所属区域、跨端判定和导航守卫；`legacyPageKeyMap` 改为 `Record<PageKey, AppPageKey>`。新增 `test:navigation` 契约测试，覆盖跨端拒绝、首页/同端放行、页面归属及全部 9 个遗留键。
- 第 2 步新增共享 `src/components/RecipeEntryPanel.tsx`，集中处理菜谱批量导入、文件导入、录入/编辑表单、食材解析与保存；管理端菜谱库接入该组件，继续使用原有新增、编辑、删除和批量导入文案。菜谱持久化通过 `loadRecipes()` / `saveRecipes()`。
- 第 3 步新增 `src/areas/UserArea.tsx` 和 `src/areas/AdminArea.tsx`，分别承载用户端 5 页、管理端 4 页及对应 Layout。`src/App.tsx` 收敛至当前区域、首页和两个 Area 分支；导航回调仍由 App 提供并传入 Area。Area 容器常驻以保留原顶层区域状态，仅激活区域挂载页面与 Layout。
- 验证：`npm run test:navigation` 通过，输出 `5 navigation contract checks passed`；`npx tsc -b` 通过；第 1、2、3 步各自执行的 `npm run build` 均通过。第 2 步 `RecipeLibrary` 改动为 16 行新增、70 行删除。
- 验收边界：尚未进行浏览器中的人工点击验收（用户端/管理端 9 页菜单互跳及菜谱批量导入、新增、编辑、删除路径）；当前环境未安装 Playwright/Puppeteer。开发服务器曾启动于 `http://127.0.0.1:5173/`，可用于后续手工验收。
