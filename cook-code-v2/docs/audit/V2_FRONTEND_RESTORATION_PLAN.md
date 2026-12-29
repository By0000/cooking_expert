# V2-11 前端恢复专项：旧版前端功能显示与交互设计完整审查报告

> 文档编号：V2-11-FE-REVIEW（供 GPT 评审决策，Codex 实施前必读）
> 审查日期：2026-12-16
> 审查角色：前端技术分析师 / 产品交互分析师 / GPT 的代码审查助手
> 审查对象：
> - 旧版主前端：`D:/work/cooking-code/CulinaryMaster`（React 18 + TypeScript + Vite + lucide-react，localStorage 数据层）
> - 旧版原生工作台：`D:/work/cooking-code/20260707-cooking-v3/cooking/static`（原生 HTML/JS，8003 服务提供）
> - 新版前端：`D:/work/cook-code-v2/frontend`（React 18 + JSX + Vite，无 TypeScript，含 V2-11 Phase 1 新增页面）
> - 新版后端参考：`D:/work/cook-code-v2/src/apps/api/main.py`、`src/cooking/recipes/service.py`、`src/cooking/reviews/service.py`
>
> **工作边界声明（本轮严格遵守）**：
> 1. 本轮只读分析，**未修改任何旧项目、新项目源码、配置、数据库**（`git status --short` 中所有修改/未跟踪项均在本轮开始前已存在）。
> 2. 未执行 Codex 开发任务，未进入下一阶段，未做大规模测试，未安装任何依赖，未读取或输出旧项目密钥。
> 3. 交付本报告后即停止，等待 GPT 审阅、确定最终前端恢复方案并下达正式开发指令。

---

## 0. 证据等级与方法说明（回应"视觉证据要求"）

| 证据类型 | 本轮状态 | 说明 |
|---|---|---|
| 实际浏览器截图（旧版） | **无** | 旧版需 Vite dev 5173 + 本地 5001（recipe 服务）+ 旧 8003。实测：`127.0.0.1:5173` 无 dev server（HTTP 502）；`127.0.0.1:8003` 当前被 **V2 后端**占用（`/api/health` 返回 V2 `{"status":"ok","version":"2.9.0",...}`，旧版 `/api/health/live` 返回 404）；5001 未运行。按约束"不为截图安装依赖或重新配置旧项目"，**未尝试启动旧版**。 |
| 实际浏览器截图（V2） | 无 | V2 8003 在运行；按 `docs/audit/V2-11_PHASE1_RUNTIME_ACCEPTANCE.md`（2026-12-17），8003 已提供构建后的 React 页面（无需 Vite dev），但该报告记录 browser/computer-use 无法抓取页面状态，页面视觉与浏览器交互仍为 NOT VERIFIED；本轮也未启动浏览器，不新增运行时改动。 |
| 运行验收参考 | 已读 `V2-11_PHASE1_RUNTIME_ACCEPTANCE.md` | 该报告记录：8003 提供 `frontend/dist` 页面、API/受控 HTTP 业务闭环 PASS、真实模型一次编译 PASS、`check-interface.mjs` 通过 19 项静态检查 + 3 项真实 HTTP 资产渲染；另有 SSE 错误信息保留与编辑弹窗跳转两处修复（需后端重启生效）。这些结论作为本报告"V2 现状"的补充，不等同于浏览器验收。 |
| 源码推导 | **全部结论均基于源码** | 旧版 `App.tsx`/`areas/*`/`pages/*`/`components/*`/`services/*`/`styles/*`、旧 8003 `index.html`/`app.js`/`graph_state.js`、V2 `frontend/src/*`、V2 后端路由 `main.py` 逐文件实际读取。 |
| 无法确认项 | 列入第 20 章 | 旧 `styles.css` 未见全量逐行内容（187KB，仅对关键选择器 grep 及头部变量读取）；旧 8003 `graph_state.js` 内部实现仅知导出与职责；旧版实际浏览器渲染观感（间距、字重、动画）未经截图验证。 |

**证据标注约定**：
- `[S]` = 源码直接确认（文件+行号）。
- `[S?]` = 源码部分确认（文件存在、职责明确，但未逐行通读细节）。
- `[U]` = 无法确认，需浏览器实测或更深入读取。

**路径缩写**（报告中表内使用，均为绝对路径的短写）：

| 缩写 | 绝对路径 |
|---|---|
| `OLD/` | `D:/work/cooking-code/CulinaryMaster/` |
| `OLD/src/` | `D:/work/cooking-code/CulinaryMaster/src/` |
| `STATIC/` | `D:/work/cooking-code/20260707-cooking-v3/cooking/static/` |
| `V2/` | `D:/work/cook-code-v2/` |
| `V2FE/` | `D:/work/cook-code-v2/frontend/` |
| `V2FE/src/` | `D:/work/cook-code-v2/frontend/src/` |
| `API` | `D:/work/cook-code-v2/src/apps/api/main.py` |

**分类符号（用户要求的 A–F）**：

| 代码 | 含义 |
|---|---|
| **A** | 可直接继承旧版组件/样式（TS→JS 轻量移植或已有等价物） |
| **B** | 继承旧版布局/样式，但数据层需替换为 V2 接口 |
| **C** | 继承旧版交互模式，需按 V2 架构（SSE job / 统一 API / React JS）重实现 |
| **D** | V2 后端缺能力（需新增后端接口/服务，列入待恢复清单，不得静默删除旧功能） |
| **E** | 旧版模拟/占位/已淘汰（localStorage 种子模拟、模拟遥测、模拟执行进度、旧 5002/5003），不应恢复为真实能力 |
| **F** | V2 新增有效功能（Phase 1 等），必须保留并整合 |

---

## 1. 旧版前端总体架构

### 1.1 技术栈与入口 `[S]`

| 层面 | 旧版实现 | 证据 |
|---|---|---|
| 构建 | Vite + `@vitejs/plugin-react`，dev 端口 5173 | `OLD/vite.config.ts`（或 `.js`） |
| 框架 | React 18 + TypeScript（`.tsx`），无路由库（状态切换 section/page） | `OLD/package.json`、`OLD/src/App.tsx` |
| 图标 | `lucide-react` | `OLD/package.json`、各页面 JSX |
| 数据层 | `localStorage`（`culinary-master:recipes:v1` / `process-files:v1` / `devices:v1` / 任务等）+ 少量后端 API（5001 / 8003） | `OLD/src/services/recipeStore.ts` 等 |
| 开发代理 | `/api/r2c` → `127.0.0.1:5001`（重写为 `/api`），`/api` → `127.0.0.1:8003` | `OLD/vite.config.ts` |
| 本地服务启动器 | Vite 插件 `createLocalServicePlugin()`，拦截 `/__local-services/status|start|stop`，管理 5001 `uvicorn app:app`、8003 `uvicorn server:app`、Neo4j 7687 探测 | `OLD/vite-local-services.cjs`；`OLD/src/services/localServices.ts` |

### 1.2 三段式布局架构：`home` / `user` / `admin` `[S]`

```
App.tsx
├─ currentSection === 'home'  → <MainLayout><Home/></MainLayout>
├─ <UserArea ref={userAreaRef} active={currentSection==='user'} />   （常驻挂载，CSS 控制显示）
└─ <AdminArea ref={adminAreaRef} active={currentSection==='admin'} /> （常驻挂载，CSS 控制显示）
        Home 通过 onNavigate('user'|'admin') 切换 section
        Home 通过 ref.chooseCase / selectVideo / openPage 跨区跳转（forwardRef + useImperativeHandle）
```

- `MainLayout`：顶部品牌栏（无侧栏），`main-content-full` 全宽内容。
- `UserLayout`：侧栏 238px，5 个导航项（视频转菜谱 / 流程查询 / 工艺查询 / 智能问答 / 执行中心）+ 固定写死的服务状态行 + 面包屑；无"返回首页"以外的二级导航。
- `AdminLayout`：侧栏 238px，4 个导航项（菜谱库 / 视频库 / 工艺文件库 / 设备库）+ 面包屑。
- 导航守卫：`navigation/areaNav.ts`、`navigation/contract.ts` 中 `guardNavigation` 禁止 user↔admin 跨端直接跳转；`legacyPageKeyMap` 把旧 `PageKey` 映射到新分区键。
- 有效页面由各 Area 内 `currentUserPage` / `currentAdminPage` 状态渲染，**不使用 URL 路由**。

### 1.3 用户端页面状态与跨页参数传递 `[S]`

`UserArea.tsx` 维护：
- `currentUserPage`（默认 `'video-to-recipe'`）
- `caseName: RecipeCaseName`（`'宫保鸡丁' | '西红柿炒鸡蛋' | '酸辣土豆肉丝' | '青椒炒肉丝'`）
- `selectedVideo`
- `executionTarget { recipeId, deviceId, processId }`
- 5 页通过回调串联：`VideoToRecipe --onNext--> RecipeToGraph --onRecipeSaved--> RecipeToProcess --onProcessSaved--> ProcessExecutionV2`，`CookingQA` 独立（读取当前案例/当前菜谱上下文）。

### 1.4 数据来源分层（真实 / 本地 / 模拟），这是本报告贯穿全文的关键标尺 `[S]`

| 数据类别 | 旧版实际来源 | 性质判断 |
|---|---|---|
| 菜谱、精细化菜谱 | `recipeStore.ts` → localStorage（种子来自 `mock/pipeline.ts` 4 道案例） | **浏览器本地数据**（非真实业务库）；部分字段来自 5001/8003（refine SSE、外部图谱 ID） |
| 工艺文件 | `processStore.ts` → localStorage；由 `processPipelineService.generatePipelineProcess` 调 8003/5001 真实生成后保存，**移除了旧 `generateMockProcess` 模拟生成**（函数仍在但有效链路走真实 API） | 混合：生成过程真实，存储本地 |
| 设备 | `deviceStore.ts` → localStorage，`seedDevices` 2 台（robot / steam_roast），含 `ROBOT_API_CAPABILITY='BtbuCookingDeviceAPI'`、`MIDEA_API_CAPABILITY='MideaSteamRoastAPI'` | **登记配置**，在线状态为手动设置/模拟，不代表真实连通 |
| 视频库 | `videoStore.ts` → localStorage，上传视频存 Blob（objectURL 或本地存储） | 浏览器本地数据；**无真实视频解析**（`cookingProcessApi.parseVideoToRecipe` 固定抛错"视频解析接口尚未由后端实现"） |
| 流程图/图谱（RecipeToGraph/Admin RecipeGraphPanel） | `getLayeredGraphSvg` / `getGraphDishes` / `expandGraphNode`（8003 `/api/graph/layered*`、`/api/graph/dishes`、`/api/graph/expand/*`）→ Neo4j | **真实后端（Neo4j）**，需 8003 graph 路由 |
| 执行任务 | `executionTaskStore.ts` → localStorage；`startExecutionTask` 后 `nextStepAt = now + 3000ms` 自动推进步骤，失败模拟 | **纯本地模拟执行**（明确 Badge "本地任务 · 无真实设备通信"），不向设备发指令 |
| 设备遥测/视频分析/菜谱 AI 分析 | `simulation/` 事件总线（`simulationEventBus`、`deviceTelemetry`、`videoSimulation`、`recipeSimulation`） | **模拟**；`VideoLibrary` 分析进度 350ms 递增、识别置信度 96%/92%/94% 为硬编码模拟并注明"参考数据" |
| 本地服务状态 | `GET /__local-services/status`、`POST /__local-services/start`（Vite dev 插件） | 开发环境便利能力，生产构建不存在 |
| 智能问答 | `CookingQA.tsx` 本地规则匹配（读 `mock/pipeline.ts` 的 `pipelineRecipes[caseName]`，关键词分类、650ms 打字延迟） | **本地规则，非 AI 服务**（页面自身 Badge 标注 "本地规则 · 非 AI 服务"） |

### 1.5 构建与运行时配置要点 `[S]`

- `vite.config.ts`：`createLocalServicePlugin()` 仅在 dev 生效；生产构建不含 `/__local-services`。
- `styles.css` 首行 `@import` Google Fonts（DM Mono / Manrope），离线环境会静默降级，恢复时应避免外链依赖。
- `styles.css` 声明 `body{min-width:1100px}`（仅桌面适配，无移动端）。
- 旧 8003 原生工作台存在独立第二套前端（`STATIC/index.html` 直接由后端挂载），与 `CulinaryMaster` 无共享组件，仅共享后端 API。

### 1.6 历史/非有效代码 `[S]`

`App.tsx` 实际只引用 `Home/index.tsx`、`UserArea`、`AdminArea`。下列文件**不被有效入口引用**（属旧历史迭代残留，恢复时应排除或仅作参考，不纳入 A–F 有效恢复范围）：
- `OLD/src/pages/Pages.tsx`、`PagesReal.tsx`、`IntelligentProcessing.tsx`、`pages/Home.tsx`（旧版 HomeDashboard）、`components/Layout.tsx` + `WorkflowNav.tsx`（旧布局；`Layout.tsx` 不被引用，但 `UI.tsx` 中 WorkflowNav 类样式被 `unified.css` 使用）、旧 `Services/api.ts`。
- 旧 8003 `STATIC/debug_graph.html`、`test_syntax.html` 为调试页（不属有效工作台）。

---

## 2. 旧版视觉设计体系

### 2.1 三套视觉主题（按区域切换 CSS 作用域） `[S]`

| 区域 | 样式文件 | 主色 | 背景 | 特征 |
|---|---|---|---|---|
| 全局/基础 | `OLD/src/styles.css`（127KB）+ `unified.css` | `--navy:#10284f` / `--blue:#1b5cff`（unified: navy `#173655`, blue `#245bc0`） | `--soft:#f7f9fc`，`body` 径向渐变 | 字体 `DM Mono`（数字/标签等宽）+ `Manrope`（正文） |
| 首页 | `home-redesign.css` | 暖橙 `#d85a30`，墨色 `#292524` | 奶油底 `#faf8f4`；辅色桃 `#faece7`、鼠尾草 `#eaf3de` | 大标题 `clamp(35px,5vw,64px)`、`letter-spacing:-.07em`；卡片圆角 18px；双栏 Hero + 日志卡 |
| 用户端 | `user-redesign.css`（作用域 `.user-area-page`） | `--ua-primary:#d85a30` | 奶油底 | 顶栏/侧栏/卡片 18px 圆角，暖色延续首页 |
| 管理端 | `admin-redesign.css`（作用域 `.admin-area-page`） | `#2563eb` | 浅蓝底 `#f5f8fc` | 卡片 hover 上浮；`.admin-stats-panel` 自动适配列；`.device-monitor` 监视卡 |

基础变量（`styles.css :root`，经 grep）：`--navy:#10284f; --blue:#1b5cff; --line:#dce4ef; --muted:#6e7e95; --soft:#f7f9fc; --green:#168560; --orange:#c97913; --red:#ce4e52; --shadow:0 8px 24px rgba(27,52,90,.05)`；`unified.css :root` 重定义 `--navy:#173655; --blue:#245bc0; --radius:12px` 等，品牌蓝由 `#1b5cff` 过渡为 `#245bc0`。

### 2.2 布局骨架 `[S]`

| 元素 | 规格 | 来源 |
|---|---|---|
| 顶栏 | 高 72px，左侧品牌标（Icon + 系统名），右侧状态区 | `styles.css`、`MainLayout.tsx` |
| 侧栏 | 宽 238px（V2 为 220px；旧 unified 为 220px 逻辑） | `UserLayout.tsx`、`AdminLayout.tsx` |
| 主内容 | `padding: 100px 32px 40px`，宽度 `calc(100% - 220px)` | `user-redesign.css` / `unified.css` |
| 最小宽度 | `body{min-width:1100px}` | `styles.css` |
| 响应式 | 断点 1600 / 1200 / 900 / 760 / 480 | `home-redesign.css` 等 |

### 2.3 组件视觉规则 `[S]`

| 类别 | 规则 |
|---|---|
| 卡片 | 白底、1px `--line` 边框、圆角 12–18px（全局 `--radius:12px`，首页/用户端 18px）、轻阴影 `0 8px 24px rgba(27,52,90,.05)`；管理端 hover 上浮 |
| 按钮 | 哪 4 种变体：`primary`（主色填充白字）、`secondary`（白底描边）、`ghost`（无底）、`danger`（红）；带可选 `icon`（lucide）；`Badge` tone：neutral/success/warning/danger/blue |
| 表格 | 细线分隔、表头小号灰色全大写/等宽、行 hover 浅底 |
| 标签/徽标 | 圆角胶囊 `Badge`，状态色语义：绿=success/ready，橙=warning/pending，红=danger/failed，蓝=blue；分类角标为小号胶囊 |
| 弹窗/抽屉 | `Modal`（`backdrop` 点击关闭、`header h3 + X`、`body`、`foot`）；`ConfirmDialog`（`role=alertdialog`，variant danger/warning/info）；`RecipeEditor` 为 Modal；`RecipeGraphModal` 单独类名 `recipe-graph-modal` |
| 图标 | 全部 `lucide-react`（Chevron、Play、Video、Upload、Download、Edit、Trash、Plus、Search、RefreshCw、ChefHat 等），线宽统一 |
| 加载/错误/空态 | `LoadingSkeleton`（card/table/detail 三形态）、`EmptyState`（title/text/action）、`ErrorBoundary`（类组件兜底）、`Progress`/`ProgressIndicator` |
| 步骤/流程可视化 | 卡片内 `01`、`02` 大序号 + 等宽小标签；`WorkflowNav` / `.business-workflow` 4 格横向流程导航；`process-node` 树用 `details/summary` 递归 |
| 统一图标+文字对齐 | `PageHeader`：`eyebrow`（等宽小字，如 `RECIPE LIBRARY / 05`）+ `h1` + `p` + 右侧 `header-actions` |
| 非文本装饰 | 首页 `.home-hero-v2` 双栏（左文案 + 右任务日志卡）、`.home-number-card.peach/.sage`、`.home-resource-grid` 3 列 6 卡、`.home-status-strip` 4 格 |

### 2.4 与 V2 视觉对照要点（后文第 7 章展开） `[S]`

- V2 `style.css` 延续了旧版三主题思路：`:root` `--primary:#245bc0; --ink:#173655; --muted:#75859a; --line:#dce5ef`；`.home-shell`（奶油底 hero/portal/stat）；`.user-workspace`（`--primary:#d85a30`）；`.admin-workspace`（`--primary:#2563eb`）。
- 但 V2 检索不到任何 SVG 图谱样式变量、无 `graph-node` / `layered-graph` 类（Phase 1 的 `RecipeGraphPanel` 通过把旧样式注入 SVG 文本实现，见第 9 章）。

---

## 3. 旧版全部有效页面功能显示地图

### 3.1 首页（`MainLayout + Home`） `[S]`

**路由入口**：`App.tsx` `currentSection==='home'`；任何区域侧栏/面包屑可返回。

| 区块 | 内容 | 数据来源 | 性质 |
|---|---|---|---|
| Hero | 标题、副文案（含"从一道菜…"叙事）、主 CTA | 静态文案 | 静态 |
| 一键启动服务 | `HeroSection` 中按钮（调 `startLocalServices()` POST `/__local-services/start`）；`<details>` 服务明细（5001/8003/7687 状态与端口） | `useHomeData.getLocalServices()/startLocalServices()` | 开发环境插件（真实但仅 dev） |
| 任务日志卡 `TaskLogCard` | 最新执行任务日志/动态 | `useExecutionTasks()`（localStorage） | 本地数据 |
| "选择工作区域" `NumberCard` | 01 用户功能 → `onNavigate('user')`；02 管理功能 → `onNavigate('admin')` | 静态 + 回调 | 静态入口 |
| 资源统计 `ResourceGrid`（6 卡） | 菜谱数量、视频数量、精细化菜谱、工艺文件、设备数量、任务数量 | `loadRecipes/loadVideos/loadDevices/loadProcesses/useExecutionTasks`（localStorage） | 浏览器本地数据 |
| 状态条 `StatusStrip`（4 格） | 本地服务、智能问答、知识图谱、执行能力等状态 | 混合：服务状态来自 dev 插件；其余为 JS 推导的本地状态 | 混合 |
| 说明 note | 数据口径说明 | 静态 | 静态 |

### 3.2 用户端 5 页

#### (1) 视频转菜谱（`pages/User/VideoToRecipe/index.tsx`） `[S]`

| 区块 | 内容 | 数据来源 / 性质 |
|---|---|---|
| 选视频 | `loadVideos()` 下拉/选择已有视频 | localStorage（浏览器本地数据） |
| 工作区 `Replication`（复用 `PagesPipeline.tsx` 86-321，`showExternalPipeline=false`） | **顶部 `.replica-dish-strip`** 4 个案例卡（NO. 序号、分类、封面/视频状态）；**左 `.replica-video-panel`**：视频播放（`VideoPlayer`）+ 上传本地视频 + 视频放大按钮 + `.video-meta`（时长、步骤数）；**右 `.replica-result-wrap`**：工具条（放大/全屏 `requestFullscreen`/暂停继续）、`.result-tabs` "简单菜谱 / 精细化菜谱" | 案例为 `mock/pipeline.ts` 静态；视频为本地 |
| 简单菜谱 tab | 左 `.replica-recipe-index`（食材 chips + 统计） + 右 `.replica-step-column`（步骤卡 01,02…） | 本地/静态 |
| 精细化菜谱 tab | `.service-output-head` + `.service-output-metrics` 3 指标 + `.service-output-grid`：左 `output-recipe-fields`（名称/食材用量）、右 `output-step-field`（细化步骤，标记"已细化/保留原步骤"，原步骤 `<del>` 删除线对比）；`refineRows` 依据 `_refine_report.original` 对比 | 登录/真实 5001 SSE `refineRecipe`（`/api/r2c/process`，阶段 formatting/classifying/predicting/step_complete 映射 1-4） |
| 操作区 | "生成精细化菜谱" → SSE 细化；"保存精细化菜谱" → `saveRefinedRecipe`；"生成外部工艺文件" → `generatePipelineProcess` → `saveProcesses` | 真实 API + 本地保存 |
| 已有结果 | 若菜谱已有 `refinedSteps` 渲染 `ResultComparison`（精细化前后对比组件） | 本地 |
| 放大弹层 | `replica-modal-backdrop` 放大视图；`videoExpanded` 视频放大层 | UI |
| 下一步 | `WorkflowNavigation` → 进入流程查询 | UI |
| 限制 | 视频本身仅作参考/上传展示；`parseVideoToRecipe` 固定抛错，**无真实视频→菜谱解析** | 占位（E） |

#### (2) 流程查询（`pages/User/RecipeToGraph/index.tsx`） `[S]`

| 区块 | 内容 | 数据来源 / 性质 |
|---|---|---|
| 输入面板 | `RecipeEntryPanel` 包裹：`processing-control-panel r2g-input-card` 选菜谱（`loadRecipes`）+ 上传/新建 + 批量导入按钮；菜谱摘要（"已精细化 / 使用标准步骤"）+ "生成流程图" + `ProgressIndicator` | 本地菜谱 |
| 右侧 `RecipeDisplay` "菜谱输入" | 当前菜谱的食材表/步骤展示 | 本地 |
| 生成链路 | `generateGraph`: `runAutoRecipe` → `importAutoRecipeGraph` → `getLayeredGraphSvg`（8003 真实 API） | **真实后端 + Neo4j** |
| `GraphViewer` | SVG 显示；缩放 ±10%（0.5–2）；全屏放大 lightbox（`createPortal` 到 body）：滚轮缩放 0.5–5（原生非被动监听）+ 鼠标拖拽平移 + 复位 + 下载 SVG（Blob）+ Esc 关闭 + body overflow hidden | 真实 SVG 来自服务端，交互为前端 |
| 结果摘要 | 下方"图谱生成结果" `processing-output-summary` 指标（节点/边/层等） | 真实返回 |
| 下一步 | `WorkflowNavigation` → 工艺查询 | UI |
| 失败/降级 | 若未导入外部图谱则提示（`externalDishId` 缺失），不显示假图 | 真实态 |

#### (3) 工艺查询（`pages/User/RecipeToProcess/index.tsx`） `[S]`

| 区块 | 内容 | 数据来源 / 性质 |
|---|---|---|
| 输入区 | 选菜谱 + 选设备（`loadDevices`，2 台）+ `RecipeDisplay` | 本地 |
| 生成 | "生成工艺文件" → `generatePipelineProcess(recipe, device, version)` → `processStore` | 真实 8003 生成 + 本地保存 |
| 展示（设备分支） | `robot`：`ProcessFileViewer`——标题、下载按钮（.txt）、人工核对 `warnings` 列表、步骤卡含 `actions`、命令原文 `<pre>`；`steam_roast`：`MideaWorkflowViewer`——步骤 `step_id · action`、executor、requires_confirmation、instruction、参数 dl（模式/温度/时长/备注，`midea-workflow.css`） | 真实生成结果 |
| 状态指标 | "PROCESS STATUS"（版本/步骤数/状态） | 本地 store |
| 下载 | `robot` 下载 .txt，否则 .json | 真实文件文本 |
| 不支持动作 | 生成时记录警告（unsupported material / duration defaulted / temperature missing 等），由 `presentation.warningText` 类逻辑转中文展示 | 真实警告 |
| 下一步 | 进入执行中心（`executionTarget` 传递 recipeId/deviceId/processId） | UI |

#### (4) 智能问答（`pages/CookingQA.tsx`） `[S]`

| 区块 | 内容 | 数据来源 / 性质 |
|---|---|---|
| 头部 | Badge "本地规则 · 非 AI 服务" | 标注 |
| 左 `cooking-chat-card` | 消息流（欢迎+问答气泡，650ms 打字延迟）；`cooking-suggestions` 3 个快捷问题；`composer` 输入框+发送 | 本地规则 `answerQuestion`，按关键词（食材/温度/时间/步骤/设备）从 `mock/pipeline.ts` 的 `pipelineRecipes[caseName]` 检索 | 
| 右 `cooking-qa-side` 3 卡 | 当前菜谱统计、知识来源 3 行、可提问范围 tags | 本地 |

#### (5) 执行中心（`pages/ProcessExecutionV2.tsx`，244 行） `[S]`

| 区块 | 内容 | 数据来源 / 性质 |
|---|---|---|
| 头部 | `PageHeader` Badge "本地任务 · 无真实设备通信" | 明确标注 |
| 任务准备卡 | 选菜谱 / 设备 / 工艺版本 / 匹配工艺文件状态；"加载已有工艺文件"、"生成工艺文件"（4 阶段 setTimeout 850ms 进度条模拟）、"创建执行任务"、"准备新任务" | 本地 store + `executionTaskStore.createExecutionTask` 校验 |
| 总览 `dispatch-overview` | 当前任务卡进度条 + `dispatch-flow-card` 任务关系（菜谱→工艺文件→设备执行） | 本地 |
| 左 `dispatch-steps-card` | tab "执行步骤"（表：step / 操作 / 动作 / 设备 / 状态 current 高亮）；tab "执行文件"（`<pre>` 原文）；人工核对警告勾选框 `execution-warning-ack`；"开始执行" / "取消任务" | 本地 |
| 右 任务详情卡 + 执行日志卡 | 任务编号、菜谱 ID、设备 ID、工艺 ID、登记能力、创建时间；执行日志 | 本地 |
| 底部任务记录历史 | 历史任务列表 | 本地 |
| 推进逻辑 | `startExecutionTask` 置 running，`nextStepAt=now+3000ms`，`advanceExecutionTask` 每 3s 推进一步；`cancelExecutionTask` 取消；失败中止 | **纯前端模拟（E）** |
| 模拟副作用 | `simulation/simulationEventBus` 发出 `deviceTelemetry` / `videoSimulation` / `recipeSimulation` 事件驱动其它页面（如设备状态）刷新 | 模拟（E） |

### 3.3 管理端 4 页

#### (1) 菜谱库（`pages/Admin/RecipeLibrary/index.tsx`，143 行） `[S]`

| 区块 | 内容 | 数据来源 / 性质 |
|---|---|---|
| 头部 | `PageHeader` eyebrow `RECIPE LIBRARY / 05`；操作区：批量导入按钮（`RecipeEntryPanel` 注入）+ 新增菜谱按钮 | UI |
| 统计面板 `.admin-stats-panel` | 5 卡：总菜谱数、已就绪、草稿、分类数、已精细化 | 本地 |
| 工具条 `.recipe-library-toolbar` | 左"全部菜谱 / XX菜谱 N/M 条" + 说明"可按知识图谱 L1 菜系标签筛选"；右菜系分类下拉 + 搜索框 | 本地 |
| 列表 `.recipe-library-grid` | 卡片：封面图/占位"暂无图片"+ 分类角标；标题 + Chevron；"N 种食材 · N 步"；状态行（"已识别·已优化 / 草稿 / AI 优化处理中… / 分析异常"）+ `ID: …`；底部"编辑 / 删除" | 本地 |
| 空态 / 提示 | 空态卡；`recipe-library-notice` 短时提示 | UI |
| 删除确认 | `ConfirmDialog`（文案注明仅浏览器本地） | UI |
| 导入 | `RecipeEntryPanel`：`RecipeEditor` Modal（新建顶部 `recipe-import-panel` 虚线框"从文件导入菜谱 支持 JSON 或 TXT（最大 2 MB）"+"选择文件"；字段：菜谱名称、分类、食材清单 textarea（每行一项 名称 数量 单位）、烹饪步骤 textarea）；`handleBatchImport` 循环 `readRecipeFile`（`.json`/`.txt` ≤2MB，**不支持 .md**）解析，成功全部保存并回调 `onBatchImported` | 本地 localStorage |
| 详情 `RecipeDetail` | `.recipe-detail-back` 返回栏；PageHeader 标题 + Badge；`.recipe-detail-hero` 封面+摘要（"RECIPE RESOURCE"、食材数/基础步骤/精细化步骤/工艺步骤 facts）；`recipe-detail-actions` 编辑/删除；`.recipe-detail-grid`：左食材表（名称/用量+单位/分类 调味料或食材）、右步骤（基础与精细化）；`RecipeGraphPanel`（见下）；若有 `refinedSteps` 显示对比 | 本地 |
| `RecipeGraphPanel` | `getLayeredGraphSvg(dishId)` 取服务端 SVG → 提取 `<svg>` → 若缺 `<style>` 注入 `.layered-graph/.layer-label/.edge/.graph-node/.dish-node/.tag-node/.phase-node/.abstract-node/.step-node/.state-node/.node-text` 样式 → Blob URL `<img>` 展示；工具：缩小/百分比/放大/重置/放大查看（Modal `recipe-graph-modal` 含工具条缩放）；说明"SVG 由 Python 服务端根据图数据库实时生成" | **真实后端 + Neo4j（只读展示）** |

#### (2) 视频库（`pages/Admin/VideoLibrary/index.tsx`，91 行） `[S]`

| 区块 | 内容 | 数据来源 / 性质 |
|---|---|---|
| 头部 | 上传视频按钮（`label` 包 `<input type=file accept=video/*>`） | UI |
| 工具条 | "视频资产 N 条" + 搜索 | 本地 |
| 列表 | 卡片：缩略 video（或占位 + Play 图标）、标题 + "样本/本地"徽标、时长 + 绑定菜谱文字、模拟分析进度 `video-card-analysis`、绑定菜谱 select `video-bind`、"重新上传"、删除按钮 | localStorage + **模拟分析进度**（350ms 递增，硬编码） |
| 预览 Modal | video 播放或"提示重新上传"；`video-analysis-status`（"准备分析 / 识别中 N%"，完成时显示 `video-detection-grid` 三项模拟置信度：切肉 96% / 调味 92% / 翻炒 94%）；声明"本地预览，不触发真实算法解析" / "分析结果为参考数据" | 模拟（E） |
| 删除 | ConfirmDialog | UI |

#### (3) 工艺文件库（`pages/Admin/ProcessLibrary/index.tsx`，261 行，导出 `StandardProcessLibrary as ProcessLibrary`） `[S]`

| 区块 | 内容 | 数据来源 / 性质 |
|---|---|---|
| 列表视图 | `.process-library-toolbar`（搜索菜谱/设备/版本）+ 表格列：文件编号 / 菜谱 / 设备 / 版本 / 创建时间 / 状态 / 操作（查看・下载・删除）。状态文案：generated 已生成 / published 已发布 / archived 已归档 / review 待审核 / failed 流水线失败 / draft 草稿 | localStorage |
| 详情视图 | `.process-detail-back`；`.process-detail-meta` 4 项（来源菜谱/关联设备/工艺版本/当前状态）；`.process-detail-actions`（下载、generated→"发布版本"、published→"归档版本"、删除）；review 时提示 reviewIssues；failed 时提示 pipelineError + stage | 本地 store（状态流转本地，非服务端） |
| `ProcessGraphCard` → `DynamicProcessGraph` | 调 `getGraphDishes(dishId)` 初始化 `filterProcessGraphNodes/Edges`；`expandGraphNode` 逐节点展开（`expanded` / `expansionCache` / `collapseGraphBranch` / `mergeGraphNodes` / `mergeGraphEdges`）；`layout` 按 L0..L4 分层排布 SVG；节点可点击展开/收起（`+`/`−`）；带 `<marker>` 箭头曲线、层标签线；提示"仅显示 L0-L4 · 点击节点展开，再次点击收回 · 已加载 N 个节点"；若 `externalDishId` 缺失则提示未导入 | **真实后端 + Neo4j 动态查询** |
| `ProcessGraph`（219-234 行，静态备用） | `buildProcessGraph(graph)` 从 mock graph 生成 L0–L4 分层 SVG（`kg-*` 类名）+ 颜色图例；有 `externalDishId` 时走 Dynamic | 旧 mock 静态（备用，E） |
| 版本管理卡 | 同菜谱+设备的历史版本列表，active 高亮，"加载版本"按钮 | 本地 store |
| 步骤卡 `process-refined-list` | 序号 + 名称 | 本地 |
| 设备执行展示 | `steam_roast` → `MideaWorkflowViewer` + 设备执行文件 `<pre>`；其它设备 → 设备执行文件 `<pre>`（提示"保留人工核对警告与忽略说明；不向设备发送指令"） | 本地 |

#### (4) 设备库（`pages/Admin/DeviceLibrary/index.tsx`，83 行） `[S]`

| 区块 | 内容 | 数据来源 / 性质 |
|---|---|---|
| 头部 | PageHeader + "新增设备"按钮 | UI |
| 工具条 | "设备资产 · N 台" + "在线 N 台（手动设置的状态）" + 搜索 | 本地 |
| 监视面板 `.device-monitor` | 4 格：在线 / 忙碌 / 维护 / 能力标识数；note 说明"状态为登记配置，不代表真实连通性" | 本地 |
| 卡片 `.device-library-grid` | 图标 + 名称 + 类型·设备类别 + 状态 Badge；`.device-runtime-state` 模拟运行状态（准备/执行中/完成/等待 依据运行任务与时间推导）；蒸烤设备温度模拟；能力 tags；ID；"编辑/删除" | 本地 + **模拟遥测**（E） |
| 编辑 Modal | 名称、类型、设备类别、设备状态、设备能力 textarea | 本地 |
| 删除确认 | ConfirmDialog | UI |

### 3.4 页面与"真实/本地/模拟"总表 `[S]`

| 页面 | 真实后端能力 | 本地数据 | 模拟/占位 |
|---|---|---|---|
| 首页 | 本地服务状态（dev） | 资源统计、任务日志 | 状态条部分推导 |
| 视频转菜谱 | 5001 精细化 SSE；8003 工艺生成 | 案例/视频/菜谱 | 视频→菜谱解析（固定抛错） |
| 流程查询 | 8003 + Neo4j：生成、导入、分层 SVG | 菜谱 | — |
| 工艺查询 | 8003 工艺生成（robot/midea） | 工艺存储 | — |
| 智能问答 | — | 本地规则库 | 规则问答（明确标注非 AI） |
| 执行中心 | — | 任务/日志 | **整页执行推进为本地模拟** |
| 菜谱库 | 8003 图谱 SVG | 菜谱 CRUD/导入 | 删除仅本地；"AI 优化处理中"为状态模拟 |
| 视频库 | — | 视频存储 | **分析进度/置信度全模拟** |
| 工艺文件库 | 8003 + Neo4j 动态图谱 | 工艺/版本/状态 | 静态 mock 图谱为旧备用 |
| 设备库 | — | 设备登记 | **运行状态/温度遥测模拟** |

---

## 4. 旧版页面布局与交互分析

### 4.1 全局层 `[S]`

- **导航结构**：无 URL 路由，纯状态切换；`UserArea`/`AdminArea` 常驻挂载保证切换时保留页面内部状态（如已选案例、中间结果不丢）。这是旧版"操作不中断"体验的关键设计。
- **面包屑**：`Breadcrumb` 组件位于每页/每区顶部，显示 `首页 / 用户工作区 / 当前页` 或 `首页 / 资源管理 / 当前页`。
- **跨区操作**：首页入口 `NumberCard` 用 `onNavigate`；`UserArea.chooseCase / selectVideo / openPage` 通过 `useImperativeHandle` 供首页案例卡直接定位到对应页面与数据。
- **页面流转**：用户端 5 页以 `WorkflowNavigation`（4 步流程条）形成"录菜谱→流程图→工艺→执行"主线，当前步高亮、可下一步；参数通过 `onNext` 回调显式传递，不依赖全局 store。
- **返回**：详情页有专门返回条（`.recipe-detail-back`、`.process-detail-back`），列表/详情同页切换（不换路由）。

### 4.2 视觉交互模式 `[S]`

| 模式 | 旧版做法 | 体验要点 |
|---|---|---|
| 主任务页面 | "左输入控制面板 + 右结果显示"双栏（如流程查询 `.r2g-input-card` + `RecipeDisplay`；工艺查询同构），底部状态指标条 | 用户无需切换页面即可看到输入与结果 |
| 视频转菜谱 | 顶部 4 案例横向条 → 下方"视频左 / 结果右" → 结果内"简单/精细化" tab → 底部动作按钮（生成/保存/生成外部工艺） | 状态分步推进，精细化对比用 `<del>` 删除线直观标出变化 |
| 问答 | 聊天双栏（消息 + 侧边知识卡） | 快捷问题降低门槛；明确标注"本地规则"避免误导 |
| 执行 | 上总览 + 左下步骤/右下详情 + 历史 | 模拟执行有 3s 步进、进度条、当前步骤高亮；明确"无真实设备通信" |
| 管理列表 | 统一"头部统计 → 工具条（计数/分类/搜索）→ 卡片或表格网格"三段式 | 卡片含封面/标题/状态/操作；统计卡体现资产总览 |
| 详情 | 返回条 → Hero（图+facts）→ 主体格（左信息右内容）→ 关联面板（图谱/版本） | 详情内直接操作（编辑/删除/下载/发布/归档） |
| 弹窗 | Modal 承载编辑、预览、图谱放大；ConfirmDialog 承载删除确认（danger 问句+按钮双确认） | 删除必须有明确二次确认 |
| 状态表达 | 控件内嵌 Badge/状态行 + 空态说明 + 加载骨架；错误以 Inline 文案/提示条呈现 | 不隐藏失败原因 |

### 4.3 旧版交互的缺陷（恢复时不应照搬） `[S]`

1. **过度依赖 localStorage**：多浏览器/多设备不共享，数据随清缓存丢失；`ConfirmDialog` 也自注文案"仅浏览器本地"。
2. **模拟数据混入业务视图**：视频库"识别置信度 96%/92%/94%"、设备库运行状态/温度、执行中心步骤推进均为硬编码，若不加标注会误导用户以为真实。
3. **视频转菜谱解析缺失**：`parseVideoToRecipe` 直接抛错，页面仍展示"上传视频"路径，易让用户期待真实解析。
4. **批量导入仅支持单文件简单结构**：`recipeFileImport.readRecipeFile` 只认 `.json`/`.txt`（≤2MB），不支持 `.md`；JSON 仅接受 `{name, ingredients[], steps[]}` 及若干别名包装，缺少 V2 的四层与审核语义。
5. **工艺状态流转本地**：发布/归档仅写 localStorage，不进入真实资产库。
6. **无移动端适配**：`body{min-width:1100px}`。

---

## 5. 旧版 8003 原生工作台分析（`STATIC/`）

### 5.1 总体结构 `[S]`

**证据**：`STATIC/index.html`（152 行，CSS 全内联于 7-53 行）、`STATIC/app.js`（1886 行）、`STATIC/graph_state.js`（89 行，`GraphExpansionModel`）。

- **布局**：`.app` 三栏 CSS Grid `292px minmax(0,1fr) 340px`，全屏 `overflow:hidden`；`--brand:#1f7a5a`（深绿）、`--bg:#f5f7fb`、`--shadow:0 18px 48px rgba(22,32,42,.08)`；字体 Inter 等。
- **左栏 sidebar**：品牌"烹饪超图 / 菜谱构建智能体" + 状态面板 `#statusPanel`（Neo4j 连接信息与 4 步连接教程 `conn-tutorial`、`neo4j-link`）。
- **中栏 `.main`**：顶部 4 个 tab——智能体对话（chat）/ 菜谱自动化（automation）/ 图浏览（graph）/ 分层总览图（layered）。
- **右栏 `.panel` "工作面板"**：上传菜谱拖拽区 `#upload` + `#fileIn accept=".json,.md,.txt" multiple`（注意：8003 这里**支持 .md**）→ `#uploadStatus`；工作区文件 `#recipeList`；"知识库文本管理"（`loadKbBtn` 读取菜品 / `exportAllKbBtn` 导出全部 HTML / `#knowledgeDishList` / 最近导出 `#knowledgeExportList`）；Cypher 查询 textarea `#cypher` + `#queryBtn`；`#detail` 详情。

### 5.2 四个 tab 的显示与交互 `[S]`

#### Tab 1：智能体对话（chat）
- 顶栏：WebSocket 状态点 + 提示"工具执行和正文会分开显示…" + "清空" / "面板"按钮。
- 消息流：欢迎卡 + 流式 Markdown 气泡（`renderMarkdown`）+ **工具调用卡** `tool-card`（`tool-box` 可开合：`tool-head` 工具名+摘要+状态；`tool-body` JSON `<pre>`）。
- 连接：`connect()` 打开 `ws(s)://host/ws`；协议消息类型 `start / chunk / tool_start / tool / tool_result? / text / done / error`；`addToolBubble / updateToolBubble / syncToolResultToSidebar`。
- **动态交互表单**：`renderDynamicForm / bindDynamicForm / renderField`（`collect_user_input` 场景，提交 `{type:"form_submit", action, data}` 经 WS）；`redactSecret` 脱敏密钥显示。
- 输入：`composer` textarea + 发送。
- 性质：真实 WebSocket Agent 通道（带工具调用、流式文本、人工表单确认）。

#### Tab 2：菜谱自动化（automation）
- 容器 `automation-shell`（径向渐变绿底）+ 4 个编号大卡 `auto-section`：
  1. **启动流水线**：`autoInputSelect` 精细化输出下拉 + 刷新 + `autoRunBtn`（生成图谱与工艺文件）+ `autoRunOutcome`。
  2. **人工审核**：`autoReviewList`，`renderAutoReviews()` 每项 `auto-review-card` 显示 `dish_id`、`issues`（stage + message）、"修改"按钮展开 `auto-review-editor` textarea（`data-review-structured`）、按钮"保存修改 / 审核通过并继续 / 取消"；`editAutoReview` 取 `/api/auto-recipe/reviews/{id}`、`saveAutoReview`、`approveAutoReview` → approve 后 `resumeAutoReview`（`POST /api/auto-recipe/resume-review`）。**旧 8003 无"拒绝"按钮**（V2 新增 reject，属 F）。
  3. **机械臂函数构建**：`autoOutputSelect` + `autoRobotBuildBtn`。
  4. **机械臂函数展示**：`autoRobotResult`。
- 附加渲染：`renderAutoOverview`（metrics、结构化产物、人工审核、失败上下文、LLM 通道）；`renderAutoFinal(finalJson)` 渲染"四层步骤结构"：阶段 → 抽象步骤 → 具体步骤（`step_id`、`name`、动作、时间、依赖、`input_state → output_state`）；`renderAutoPipelineResult`（`pending_review` 时显示 issues）；`showRobotPreview`（机械臂候选序列文本 + 警告）；`importAutoOutput`；`finishJsonBuild` / `runAutoRecipe`（文件内 920 行与 1167 行两版并存，后者覆盖前者）。
- 性质：流水线真实运行 + 人工审核 + 机械臂函数构建；"四层步骤结构"是旧版特有的**分层可读展示**。

#### Tab 3：图浏览（graph）
- `#graphContainer` / `#graphView`：**Cytoscape**（CDN `unpkg.com/cytoscape@3.28.1` 外链，离线不可用）渲染动态图。
- 工具栏：`graphDishSelect`（全部菜谱总览 / 某菜）、`graphBackBtn`（全部收起）、`fitGraphBtn`（适应画布）。
- `graphInfo` 浮层；`graph-layer-guide`："L0 菜品 → L1 标签 → L2 阶段 → L3 抽象步骤 → L4 具体步骤 → 状态"。
- `graphState`：`expansions / expandedNodeIds / terminalNodeIds / loadingNodeIds / requestVersion`；`calculateLayeredPositions` 分层布局；`loadGraphOverview` → `/api/graph/dishes`；`expandNode` → `/api/graph/expand/{id}`；`collapseGraphNode`、`collapseAllGraphNodes`；`graph_state.js` 的 `GraphExpansionModel` 做节点归一化与已展开分支收集。
- 性质：真实 Neo4j 图浏览，支持逐节点动态展开/收起、适应画布。

#### Tab 4：分层总览图（layered）
- `#layeredContainer` / `#layeredWrap` / `layeredDishSelect`；`loadLayeredGraph(dishId)` → 全部菜品 `/api/graph/layered`（返回 `.layered-dish-block` SVG）或单菜 `/api/graph/layered/{dish_id}`；`LAYERED_LEGEND` 图例。
- 性质：服务端生成的静态分层 SVG 总览（与 CulinaryMaster `RecipeGraphPanel` 同源 API）。

### 5.3 8003 原生工作台的定位判断（哪些应整合进 V2 React 前端，哪些不恢复） `[S]`

| 能力 | 判断 | 理由 |
|---|---|---|
| 智能体对话（流式 + 工具卡 + 动态交互表单） | **整合（C，需 V2 后端能力）** | V2 前端 `agent` 页已有 SSE job + 工具 trace 展示，但缺 8003 式的"工具卡独立可折叠 + 动态交互表单 + WebSocket 流式"；不应另建第二套独立页面，应在 V2 React `agent` 页内以统一组件呈现。若 V2 后端无 WS/动态表单能力，列入 D 类待恢复。 |
| 菜谱自动化 4 步 + 人工审核 + 机械臂函数构建/展示 | **整合（C/B）** | V2 已有 `compile`（录入/编译）、`reviews`（审核）、`execution`（执行）页；8003 的"四层步骤结构展示"与"机械臂函数展示"是旧版可读性亮点，应移植为 V2 组件；自动化与审核走 V2 `/api/jobs`、`/api/reviews`。 |
| 图浏览（Cytoscape 动态展开） | **整合交互模式（C），不照搬 Cytoscape 外链** | V2 前端目前仅图谱计数表，缺少可交互图谱；可从 V2 后端 `GET /api/graph/find` + 新增 `expand` 能力起步，前端用现有 SVG 交互（缩放/拖拽/节点展开）实现，避免 CDN 外链（离线要求）。 |
| 分层总览图（SVG 查看器） | **整合（B）** | 服务端 SVG 展示模式与旧 `GraphViewer`/`RecipeGraphPanel` 一致，V2 可统一为 `GraphViewer` 组件（缩放/拖拽/下载）。 |
| 知识库文本管理 / 导出全部 HTML / 最近导出 | **整合（C/D）** | 对用户有价值（知识沉淀/离线导出），V2 后端暂无导出 API → 列 D 类。 |
| Cypher 查询框 | **整合（D，谨慎）** | 管理/调试能力，对真实用户有风险；建议仅在 V2 管理端"图谱"高级区保留只读/受限查询，后端需新增接口与权限控制。 |
| 本地服务状态面板 / 连接教程（`#statusPanel`） | **不恢复为独立第二套架构，部分并入 V2 首页/设置** | V2 首页已有服务状态区；连接教程属旧 8003 部署说明，可在设置页帮助中保留文本，不做常驻面板。 |
| 上传菜谱拖拽区（`.json/.md/.txt`） | **整合（C）** | V2 `recipes.jsx` `RecipeImportPanel` 已支持 `.json,.txt,.md` 批量导入（F），保留 V2 实现即可，无需恢复旧 drag-drop 代码。 |
| 外链 CDN（Cytoscape、Google Fonts） | **不恢复** | 离线/内网不可用，且引入外部依赖。 |
| debug/test 页（`debug_graph.html`、`test_syntax.html`） | **淘汰（E）** | 调试残留。 |

**结论（第 5 章）**：8003 原生工作台**不应作为第二套独立前端保留**；其有价值的交互（流式工具卡、动态表单、四层步骤展示、机械臂函数展示、图谱动态展开、SVG 查看器、知识导出）应作为 **V2 React 前端的功能与组件补齐**，由 V2 后端提供对应 API（缺则列 D）。旧的 WebSocket/`/ws` 协议、CDN、状态面板不纳入。

---

## 6. 当前 V2 前端总体情况

### 6.1 文件结构与技术栈 `[S]`

| 文件 | 行数 | 职责 |
|---|---|---|
| `V2FE/index.html` | 2 | 仅 `#root` + `/src/main.jsx` |
| `V2FE/package.json` | — | 依赖仅 `@vitejs/plugin-react`、`vite`、`react`、`react-dom`（**无 `lucide-react`、无 TypeScript**）；脚本 `dev/build/preview/check`（`node check-interface.mjs`） |
| `V2FE/vite.config.js` | — | 端口 5173，`/api` → `http://127.0.0.1:8003`；**无 `/api/r2c` 代理、无本地服务启动插件** |
| `V2FE/src/main.jsx` | 218 | 全部页面与 `App()` 组件（集中状态）；渲染顶栏、侧栏、页面体、页脚 |
| `V2FE/src/components.jsx` | 85 | `Icon`（手写 SVG path 字典）、`Badge`、`Empty`、`Card`、`Ingredients`、`ProcessTree`、`ExecutionResult`、`GraphResult`、`ToolResult`、`AgentResult` |
| `V2FE/src/presentation.js` | 89 | 中文映射与格式化：`toolNames`（7 个工具中文）、`words` 词典、`label`、`chinese`、`recipeName`、`executionBody`、`warningText`（解析 unsupported/no-op/duration/temperature/lead time 等告警）、`callText`（解析 `device.cooking` 的 `set_power/is_rotate/duration_ms`、`device.plating`、`deliver_*`）、`requestError`（429/404/409/422/网络） |
| `V2FE/src/api.js` | 41 | `api(path, options)` fetch + JSON + 错误提取；`postBody`；`runJob(payload,{signal,onProgress,path})`：POST 创建 job → 订阅 SSE `/api/jobs/{id}/events`，660s 超时，支持 abort |
| `V2FE/src/recipes.jsx` | 123 | **Phase 1 新增**：`Outcome`、`RecipeLibrary`（服务端筛选 + 卡片 + 软删/恢复）、`LayerDocument`（四层内容查看）、`RecipeDetail`（详情 + 四层 tab + 元数据/标签编辑 + 审核入口 + 历史资产版本）、`RecipeEditorModal`、`RecipeImportPanel`（批量导入编译） |
| `V2FE/src/reviews.jsx` | 43 | **Phase 1 新增**：`ReviewQueue`（状态筛选、审核列表、审核详情、结构化内容只读编辑、保存/批准并继续/拒绝/恢复重试、审核历史） |
| `V2FE/src/style.css` | 461 | 主题变量、顶栏/侧栏、首页 hero/portal/stat、用户/管理工作区变量、chat/process-node/execution-steps/graph-groups/device-grid/settings-grid/recipe-grid 等、响应式断点、Phase 1 样式（filter-bar、managed-recipe、layer-tabs、raw-text、editor-modal、review-layout、history-list） |
| `V2FE/check-interface.mjs` | 73 | SSR 渲染校验：`pageNames`（10 项 + `#reviews`）、页面与组件中文断言、`presentation` 断言、可选真实 HTTP 检查 8003 |

### 6.2 信息架构与导航 `[S]`

- **无路由库**：hash 导航 `go(target)`（`location.hash` 驱动当前页）；`useEffect` 监听 `hashchange`。
- **页面键**（`pages` 数组，共 11 个）：`home`、`compile`、`graph`、`process`、`agent`、`execution`、`recipes`、`reviews`、`files`、`devices`、`settings`。
  - `userPages = ['compile','graph','process','agent','execution']`（用户工作区，顶栏/侧栏主色暖橙 `#d85a30`）
  - `adminPages = ['recipes','reviews','files','devices','settings']`（资源管理，主色蓝 `#2563eb`）
- **壳层**：`topbar`（brand-mark 厨师图标 + "智能烹饪专家系统" + 小字；`header-context` 服务状态点 + 当前菜谱；`user-pill` "本地工作环境"；窄屏 `menu-button`）→ `sidebar`（`back-home` 返回首页；`nav` 按 inUser 切换；`switch-area` 进入资源管理/进入用户工作区；`sidebar-bottom` 运行状态四项：本地服务 / 智能问答 / 真实设备未连接 / 本地存储）。
- **页面框架**：非首页有面包屑 + `page-heading`（kicker / h1 / p）；用户页（除 agent）有 `workflow-nav` 4 步（录入菜谱 / 流程查询 / 标准工艺 / 执行工艺）；`process/graph/execution/files` 有 `context-bar` + `recipePicker`。页脚 `page-footer`："智能烹饪专家系统 · 真实资产 · 本地保存 · 人工确认"。

### 6.3 页面能力现状 `[S]`

| 页面键 | 页面名 | 主要显示 | 数据接口 |
|---|---|---|---|
| `home` | 首页 | `.home-hero`（eyebrow、h1"从一道菜，到一套可复用的工艺。"、CTA"开始智能问答"、`hero-workflow` 三步卡 菜谱整理/标准工艺/设备适配 + 真实资产标记）；"选择你的工作区" `portal-grid` 两卡（01 用户功能 / 02 管理资源，点击 `go('compile')`/`go('recipes')`）；"本机资源与服务状态" `stat-grid` 4 卡（已保存菜谱、有效菜谱资产=status HIT 数、设备适配能力、本次已结束任务）+ `home-status` 行（本地服务/智能问答/知识图谱/真实设备） | `/api/health`、`/api/config/status`、`/api/devices`、`/api/recipes` |
| `compile` | 录入菜谱（用户端） | `two-column`：左 Card "录入菜谱"（菜谱名称、食材与用量、烹饪步骤 + "导入菜谱文件"按钮 `.json`）；右 `side-cards`：任务进度卡（`compileJob` 状态、progress、pending_review/failed 提示、"查看保存的菜谱"）+ 填写提示卡；下方 `Outcome` + `RecipeImportPanel`（Phase 1 批量导入 `.json,.txt,.md`） | `POST /api/jobs`（`raw_content` obj + `input_type:'structured_json'`）、`/api/jobs/{id}/events` |
| `graph` | 流程查询（用户端） | Card "菜谱知识图谱" + `GraphResult`：节点/关系计数、`graph-groups` 按 label 计数卡、节点表前 40 行；`data.recipes` 时仅显示匹配数量 | `GET /api/recipes/{id}/graph` |
| `process` | 标准工艺（用户端） | Card "标准工艺流程" + `processContent`：`result-strip` 当前菜谱名、Badge、查询或更新工艺按钮、下载工艺文件按钮 + `ProcessTree`（递归 `details/process-node`：节点类型 + 名称 + 子节点数；params.actions、params.times）或提示 | `GET/POST /api/recipes/{id}/process` |
| `agent` | 智能问答（用户端） | `chat-layout`：左 `chat-card`（头 Badge llm mode；`chat-messages` 欢迎/消息/`AgentResult`（mode/status Badge、message、model_reply、trace `tool-result` details）；`tool-progress` details；`chat-suggestions` 2 个快捷：查询已有菜谱/查询设备；`chat-composer` textarea+发送）；右 `side-cards`：当前菜谱 `recipePicker` + context-stats（食材/步骤/阶段数）+ 回答依据 `source-list` 4 行 + 使用说明 `scope-tags` | `POST /api/agent/jobs`（message 拼 `当前菜谱：X。用户需求：Y`）→ SSE |
| `execution` | 执行工艺（用户端） | `two-column execution-layout`：左 Card "设备与工艺"（目标设备 select 两项、notice info、device-facts 当前菜谱/资产状态/真实设备指令未开放、"生成或复用执行工艺"按钮）；右 Card "执行工艺结果" `ExecutionResult`（result-strip、需要人工检查 warning、warnings 列表、`execution-steps` 按 `callText` 展示调用文本、cooking_workflow steps、"设备指令未下发"） | `POST /api/recipes/{id}/process`（确保工艺）、`POST /api/recipes/{id}/execution` |
| `recipes` | 菜谱库（管理端，Phase 1） | `RecipeLibrary`/`RecipeDetail`/`RecipeEditorModal`/`RecipeImportPanel`（详见 6.4） | `/api/recipes?...`、`/api/recipes/{id}`、`/api/recipes/{id}/assets`、`PATCH /api/recipes/{id}`、`POST .../{raw|refined}`、soft-delete/restore、`POST /api/jobs` |
| `reviews` | 人工审核（管理端，Phase 1） | `ReviewQueue`（详见 6.4） | `/api/reviews?status=`、`/api/reviews/{id}`、`/save|/approve|/reject|/resume` |
| `files` | 标准工艺文件（管理端） | Card "标准工艺文件" + `processContent` + Card "资产版本记录"（查询版本按钮 + 表：资产类型 / 状态 / 版本与文件 + 下载） | `/api/recipes/{id}/process`、`/api/recipes/{id}/assets`、`/api/assets/{kind}/{id}` |
| `devices` | 设备库（管理端） | `device-grid` 设备卡（图标、Badge"适配能力已接入"、名称、简介、facts：工艺生成已支持/菜谱适配逐项校验/真实设备未连接、"前往执行中心"） + notice info（无增删改） | `GET /api/devices` |
| `settings` | 系统配置（管理端） | `settings-grid`：大模型服务卡（Badge mode + 前往智能问答）；知识图谱服务卡（Badge 已填写同步配置/离线可用）；本地数据存储卡（facts）；配置与使用帮助（tips + 重新检查状态） | `/api/config/status`、`/api/health` |

### 6.4 Phase 1 新增能力（必须保护，F 类） `[S]`

**`recipes.jsx`**
- **`RecipeLibrary`**：服务端筛选 `filter {q, category, tag, asset_state, freshness, include_deleted}`（250ms 防抖）→ `GET /api/recipes?...`；`filter-bar` 6 字段 + 刷新；"共 N 份匹配"；卡片 `managed-recipe`：`button.recipe-card`（名称、分类、第 N 版、Badge `asset_state` / `freshness`、tags）+ "逻辑删除/恢复菜谱"按钮（`POST .../soft-delete|restore`，`window.confirm`）。
- **`LayerDocument`**：值为 null 显示"此历史层尚未保存，不会自动生成。"；字符串 → `<pre className="raw-text">`；`process` 层 → `ProcessTree`；recipe 层 → `recipe-detail-grid`（食材 + 步骤）。
- **`RecipeDetail`**：Card "菜谱详情与四层内容"——`result-strip`（Badge、第 N 版、工艺新鲜度）、"编辑原始菜谱 / 编辑细化菜谱 / 重新查询"；已删除提示、非 `dish_` 前缀提示、无 refined 可编辑提示；分类/管理标签编辑（PATCH）；编译器标签只读；`layer-tabs` 4 tab：原始菜谱 / 细化菜谱 / 标准菜谱 / 标准工艺（缺失标注）；`LayerDocument`；"下载完整四层内容"；关联审核按钮；`details` 历史资产与版本记录（展开 `loadVersions`）。
- **`RecipeEditorModal`**：`editor-backdrop/editor-modal`；raw 编辑可选格式 `structured_json` / `text` / `markdown`；`textarea.review-json`；提交 `runJob(payload,{path: '/api/recipes/{id}/{layer}'})`；"关闭并刷新 / 编译并保存新版本"；`Outcome`。
- **`RecipeImportPanel`**：Card "批量导入并编译"；`input multiple accept=".json,.txt,.md"`；逐文件顺序 `runJob({raw_content, input_type, source_name})`；状态 `queued/running → HIT / MISS / pending_review / duplicate_conflict / failed`；统计行；`import-table` 每行（文件 / 状态 + stage / `Outcome`）。

**`reviews.jsx` `ReviewQueue`**
- 状态筛选 select（`pending_review / resolved / resume_failed / completed / rejected / all`）→ `GET /api/reviews?status=`；刷新。
- `review-list` 卡片：name、Badge status、N 项校验记录。
- 右侧 Card "审核详情"：error/message notice；`result-strip`（name + Badge）；`last_error` 警告；`warning-list`（issues）；"结构化审核内容" `textarea.review-json` 可编辑；"格式化内容"；"审核说明" textarea；按钮：保存修改（save）、批准并继续（approve → resume）、拒绝（reject，confirm）、恢复或重试（resume，resolved/resume_failed 时）、查看已保存菜谱（completed 时）。
- "审核历史记录 · N 条" `details`：每条 `label(event.action)`、时间、note、可选 snapshot `<pre>`。
- 动作实现：`approve` 时先 `POST /api/reviews/{id}/approve` 再 `POST /api/reviews/{id}/resume`（对应后端 `resume_review` 的 resolved → 生成持久化 → completed，或校验失败 → resume_failed）。

### 6.5 V2 前端总体评价 `[S]`

**强项（保护）**：真实后端全链路（SSE 任务、审核状态机、四层资产、版本历史、软删/恢复）；服务端筛选/分页语义清晰；中文映射与告警文本解析（`presentation.js` 比旧版更完整）；批量导入支持 `.md` 且逐文件状态可见；SSR 中文渲染自检脚本；明确的诚实标注（"真实设备未连接"、"设备指令未下发"、无模拟遥测）。

**缺口（对照旧版）**：
1. **无视频资产与视频转菜谱页**（整页缺失；旧视频库/视频复刻 UI 不复存在）。
2. **图谱无可视化**：只有节点表前 40 行 + label 计数，无 SVG 图谱、无缩放/拖拽/全屏/下载、无分层 L0–L4、无动态展开、无本地投影可视化（旧版 8003 有 `/api/graph/layered*`、`/dishes`、`/expand/*`，V2 后端只有 `GET /api/recipes/{id}/graph` 与 `/api/graph/find`）。
3. **工艺展示过于朴素**：`ProcessTree` 仅名称/子节点数/params.actions/times，无旧 `ProcessFileViewer` 的警告列表、命令原文、步骤卡；无 `MideaWorkflowViewer` 的 step_id/executor/requires_confirmation/instruction/参数表；无机器人 vs 蒸烤分支视图；无工艺状态（发布/归档）；无版本对比/加载版本（`assets` 仅列表下载）。
4. **执行中心仅生成产物，无任务工作台**：无任务准备、步骤表、当前步骤高亮、进度、日志、历史、取消；旧版执行中心是模拟（E），但 V2 可以真实后端能力重做（D 类任务持久化 + 日志 + 取消）。
5. **无 8003 式 Agent 工具卡/动态表单/流式细节**（V2 为 SSE 任务 + trace details）。
6. **设备库只读**：无新增/编辑/删除设备（V2 后端无设备写接口）；无能力标签编辑。
7. **无知识库导出 / Cypher 查询 / 本地服务启动器 / 首页任务日志卡**。
8. **前端工程质量**：所有状态集中在单文件 `App()`（218 行）+ 多页面组件同文件；`recipes.jsx`/`reviews.jsx` 拆出后主文件仍偏大；无组件测试；`check-interface.mjs` 的 `pageNames` 硬编码 10 键（+ reviews），新增页面需同步更新。
9. **首页资源统计口径**：仅 4 卡（已保存菜谱 / 有效菜谱资产 / 设备适配能力 / 本次已结束任务），旧版 6 资源卡（菜谱/视频/精细化菜谱/工艺文件/设备/任务）缺失视频、工艺文件计数。 (`V2FE/src/main.jsx` home 段；`useHomeData` 无对应物)

---

## 7. 新旧前端逐页面差异对照

> 每页表头按用户要求：`| 对照项 | 旧版实现 | V2 当前实现 | 差距 | 恢复建议 | 源码证据 |`；每页末尾给分类结论。
> 源码证据简写：`OLD/src/...`、`STATIC/...`、`V2FE/src/...`、`API:行`（`src/apps/api/main.py`）。

### 7.1 首页

| 对照项 | 旧版实现 | V2 当前实现 | 差距 | 恢复建议 | 源码证据 |
|---|---|---|---|---|---|
| 布局 | MainLayout 顶栏 + Hero 双栏（左文案右任务日志卡）+ 区域选择 2 卡 + 资源 6 卡 3 列 + 状态 4 格 + note | 顶栏 + `.home-hero`（文案 + CTA + 3 步 workflow 小卡）+ 区域 2 卡 + 统计 4 卡 + 服务状态行 | 无任务日志卡；资源统计少视频/精细化菜谱/工艺文件三项；无"一键启动服务" | 保留 V2 hero 视觉（F），补资源计数接口聚合与任务动态卡（D 依赖任务历史 API）；"一键启动服务"属 dev 插件（E，不恢复） | `OLD/src/pages/Home/index.tsx`、`useHomeData.ts`、`Home/HeroSection.tsx`、`ResourceGrid.tsx`；`V2FE/src/main.jsx` home 段 |
| 视觉风格 | 奶油底 `#faf8f4` + 暖橙 `#d85a30` + 大标题 `clamp(35px,5vw,64px)`、字距 `-.07em`；桃/鼠尾草入口卡；卡片 18px 圆角 | `.home-shell` 奶油底 + `home-hero` / `portal-grid` peach/sage + `stat-grid`（继承思路） | V2 标题字号/字距、卡片圆角需实测；整体方向一致 | 基本继承（A/B），微调与旧 `home-redesign.css` 对齐（如标题排版、卡片留白） | `OLD/src/styles/home-redesign.css`；`V2FE/src/style.css` `.home-shell` 相关段 |
| 入口与跳转 | 区域卡 `onNavigate('user'|'admin')`；首页可 `openPage`/`chooseCase` 跨区直达案例 | 区域卡 `go('compile')`/`go('recipes')`；CTA `go('agent')`；无案例直达 | 无案例/视频直达 | 加"最近菜谱/快捷入口"可选；需与 V2 路由键兼容 | `OLD/src/App.tsx`、`OLD/src/components/Home/NumberCard.tsx`；`V2FE/src/main.jsx` |
| 资源统计口径 | 6 项本地统计（菜谱/视频/精细化菜谱/工艺文件/设备/任务）来自 localStorage | 4 项：已保存菜谱（`recipes.length`）、有效菜谱资产（status HIT 数）、设备适配能力、本次已结束任务 | 视频/精细化/工艺文件/历史任务缺失；"本次已结束任务"仅会话内 | 后端聚合接口新增（D）；前端保留 4 卡并按接口扩展 6 卡 | `OLD/src/pages/Home/useHomeData.ts`；`V2FE/src/main.jsx` home 段 |
| 数据真实性 | 本地 + 模拟服务状态 | 全真实 API（health/config/devices/recipes） | V2 更可信 | 保持真实口径，不恢复本地服务插件 | `API:87,115,109,189`；`OLD/vite-local-services.cjs` |
| 分类结论 | **A/B（视觉继承）+ D（资源聚合/任务动态接口）+ E（本地服务启动器与 localStorage 统计淘汰）** | | | | |

### 7.2 视频转菜谱（旧）/ 无对应页（V2）

| 对照项 | 旧版实现 | V2 当前实现 | 差距 | 恢复建议 | 源码证据 |
|---|---|---|---|---|---|
| 页面存在性 | `VideoToRecipe/index.tsx`，用户端首项；选参考视频 + 案例 4 卡 + 视频左/结果右 + 简单/精细化 tab + 生成/保存/生成工艺按钮 | **无**（`compile` 页是文本/文件录入，不是视频工作流） | 整页缺失 | 列入待恢复页（需产品决策：视频仅作参考素材上传展示，不伪装解析；真实视频解析无后端 → 页面应明确标注"解析未开放"） | `OLD/src/pages/User/VideoToRecipe/index.tsx`；`V2FE/src/main.jsx` |
| 案例条 | `.replica-dish-strip` 4 案例（NO./分类/封面/视频状态） | 无 | 缺 | 若恢复，改从 V2 菜谱 API 取真实菜谱；不硬编码 mock | `OLD/src/pages/PagesPipeline.tsx:86-321` |
| 视频面板 | 播放/上传/放大/时长/步骤数 | 无 | 缺；V2 后端无视频资产 API | D 类：视频上传/存储/列表 API（或明确不做视频资产） | `OLD/src/components/Processing/VideoPlayer.tsx`；`API` 无相关路由 |
| 精细化菜谱 SSE | `/api/r2c/process`（5001）SSE，阶段 4 步，含 `_refine_report` 对比 | 无（`compile` 直接提交 `structured_json`/文本，由 /api/jobs 编译；V2 无 5001 代理） | V2 无精细化 SSE 与前后对比展示 | 若保留精细化工作流：由 V2 `/api/recipes/{id}/refined`（`API:219`）承接，前端做提交 + 查看；对比展示用两版 `detail.layers`（D/C） | `OLD/src/services/recipeRefinementService.ts`、`ResultComparison.tsx`；`API:219` |
| 视频→菜谱解析 | `parseVideoToRecipe` 固定抛错 | 无 | — | **不恢复为真实能力（E）**；禁止模拟"识别置信度" | `OLD/src/services/cookingProcessApi.ts` |
| 分类结论 | **C（交互可继承，需重挂 V2 后端）+ D（视频资产/解析接口缺失）+ E（模拟置信度淘汰）** | | | | |

### 7.3 流程查询 / 图谱（`RecipeToGraph` → V2 `graph`）

| 对照项 | 旧版实现 | V2 当前实现 | 差距 | 恢复建议 | 源码证据 |
|---|---|---|---|---|---|
| 输入与生成 | 左 `RecipeEntryPanel` 选菜谱/新建/批量导入 + 摘要 + "生成流程图" + ProgressIndicator；右 `RecipeDisplay` 输入预览 | 顶部 `context-bar` + `recipePicker`；Card 内按钮"重新查询"；无新建/导入入口（需去 recipes 页） | 缺少就地新建/导入入口与输入预览 | 补 `recipePicker` 旁的操作入口（跳转 recipes 或复用导入面板） | `OLD/src/pages/User/RecipeToGraph/index.tsx`；`V2FE/src/main.jsx` graph 段 |
| 生成链路 | `runAutoRecipe` → `importAutoRecipeGraph` → `getLayeredGraphSvg`（8003 + Neo4j） | `GET /api/recipes/{id}/graph`（本地图谱投影，节点/关系计数 + label 计数 + 节点前 40 行） | 无服务端 SVG 分层图谱；无导入动作；无 job 进度 | V2 后端补 `graph/project` 触发（已有 `API:332`）并行调用；前端加 SVG 查看器（D/C） | `OLD/src/services/cookingProcessApi.ts`、`internalApiClient.ts`；`API:322,332,339` |
| 图谱展示 | `GraphViewer`：SVG、缩放 ±10%（0.5–2）、全屏 lightbox（滚轮 0.5–5、拖拽、复位、下载 SVG、Esc）、图谱结果摘要指标 | `GraphResult`：计数 + label 分组卡 + 表格前 40 行 | **核心展示差距**：无可视化图谱、无缩放/拖拽/下载 | 恢复 SVG 查看器（A/B，`GraphViewer` 可移植）并接入 V2 图谱 SVG 接口（D：分层 SVG / 投影 SVG） | `OLD/src/components/Processing/GraphViewer.tsx`；`V2FE/src/components.jsx` GraphResult |
| 失败/空态 | 未导入提示、无假图 | `GraphResult` 空数据提示（`Empty`） | V2 诚实，保留 | 保留 V2 空态文案，新增 SVG 后同样在空时降级到计数表 | `V2FE/src/components.jsx` |
| 分类结论 | **C（图查看器与生成触发）/ B（输入面板布局）/ D（分层 SVG、导入、图谱投影服务端可视化数据）** | | | | |

### 7.4 工艺查询 / 标准工艺（`RecipeToProcess` → V2 `process` + `files`）

| 对照项 | 旧版实现 | V2 当前实现 | 差距 | 恢复建议 | 源码证据 |
|---|---|---|---|---|---|
| 输入 | 选菜谱 + 选设备 + `RecipeDisplay` + "生成工艺文件" | `context-bar` 选菜谱；设备在 `execution` 页选；`process` 页按钮"查询或更新工艺" | 工艺页不能选设备生成（设备选择在 execution） | 在 process 页补设备选择或复用 execution 页生成入口；保留 V2 参数流 | `OLD/src/pages/User/RecipeToProcess/index.tsx`；`V2FE/src/main.jsx` process 段 |
| 设备分支展示 | robot → `ProcessFileViewer`（标题/下载 .txt/人工核对 warnings/步骤卡 actions/命令原文）；steam_roast → `MideaWorkflowViewer`（step_id·action、executor、requires_confirmation、instruction、参数 dl：模式/温度/时长/备注） | `ProcessTree`（递归 details，名称/子节点数/params.actions/params.times） | **核心展示差距**：无警告列表、无命令原文、无 midea 参数卡、无设备分支 | 恢复 `ProcessFileViewer`（A，需适配 V2 数据形状）与 `MideaWorkflowViewer`（A/B，midea-workflow.css 可移植）；数据经 `GET /api/recipes/{id}/process` 的 artifact 映射 | `OLD/src/components/Processing/ProcessFileViewer.tsx`、`MideaWorkflowViewer.tsx`、`styles/midea-workflow.css`；`V2FE/src/components.jsx` ProcessTree；`API:271` |
| 状态与下载 | "PROCESS STATUS" 指标；按设备下载 .txt/.json | "下载工艺文件"按钮（`/api/assets/...`）；Badge 状态在 `processContent` | 无状态指标卡；V2 下载已具备 | 补状态指标条（版本/步骤数/状态），复用 V2 下载 | `OLD/src/pages/User/RecipeToProcess/index.tsx`；`V2FE/src/main.jsx` |
| 工艺管理（管理端） | `ProcessLibrary`：列表（状态 generated/published/archived/review/failed/draft）、详情 meta、动作（下载/发布/归档/删除）、版本管理卡、`DynamicProcessGraph`、`ProcessGraph` 静态、`process-refined-list`、设备执行文件 `<pre>` | `files` 页：`processContent` + 资产版本记录表（类型/状态/版本与文件/下载）；`process` 页更新工艺 | 无发布/归档动作、无版本加载/切换、无工艺级动态图谱、无状态机；V2 后端无工艺状态写接口 | D 类后端：工艺发布/归档/状态查询；C 类前端：状态动作按钮 + 版本历史（已有 `assets` 数据基础）；图谱走第 9 章 | `OLD/src/pages/Admin/ProcessLibrary/index.tsx`；`V2FE/src/main.jsx` files 段；`API:291` |
| 分类结论 | **A/B（设备查看器、midea 参数卡、布局）+ C（状态/版本交互）+ D（工艺状态机写接口、工艺级图谱）+ E（本地存储状态流转与静态 mock 图谱）** | | | | |

### 7.5 智能问答（`CookingQA` → V2 `agent`）

| 对照项 | 旧版实现 | V2 当前实现 | 差距 | 恢复建议 | 源码证据 |
|---|---|---|---|---|---|
| 定位 | 本地规则问答（明确 Badge "本地规则 · 非 AI 服务"），从 `mock/pipeline.ts` 按关键词检索 | 真实 Agent：`POST /api/agent/jobs`（消息自动拼当前菜谱上下文），SSE 进度，`AgentResult` 含 mode/status、model_reply、trace `tool-result` details | V2 为真实后端（更强），但缺旧版"快捷问题丰富度/侧边知识卡结构" | 保留 V2 真实 Agent（F）；布局上移植旧版侧边卡（当前菜谱统计/回答依据/可提问范围）到 `side-cards`（已有 `context-stats`/`source-list`/`scope-tags`，基本具备 B） | `OLD/src/pages/CookingQA.tsx`；`V2FE/src/main.jsx` agent 段；`V2FE/src/components.jsx` AgentResult/ToolResult；`API:142` |
| 消息与工具展示 | 消息气泡 + 650ms 打字延迟；工具调用结果独立卡 | `chat-message user/assistant`；`tool-progress` details；`AgentResult` trace `tool-result` details（`ToolResult` 支持 `list_recipes/get_process/list_devices/build_execution/query_graph/get_assets`，`pending_review`/`missing`/`STALE` 等状态） | 无 8003 式流式 token 与可折叠工具卡；无动态交互表单 | C 类：若 V2 后端支持流式增量/表单，补流式气泡与工具卡；否则保留当前 trace 展示并补工具卡样式（A） | `STATIC/app.js` tool-card/renderDynamicForm；`V2FE/src/components.jsx` |
| 快捷问题 | 3 个 | 2 个（查询已有菜谱/查询设备） | 少 1 个 + 旧版有知识范围 tags | 补快捷问题（如"当前菜谱工艺有哪些警告"），B 类低成本 | `OLD/src/pages/CookingQA.tsx`；`V2FE/src/main.jsx` agent 段 |
| 数据来源标注 | 明确"本地规则" | Badge 显示 llm mode（`config.llm.mode`） | V2 更诚实 | 保留 | `V2FE/src/main.jsx` agent 段；`API:115` |
| 分类结论 | **B（侧栏卡/快捷问题视觉继承）+ C（工具卡/流式/动态表单按 V2 架构重实现）+ F（V2 真实 Agent 保留）** | | | | |

### 7.6 执行中心（`ProcessExecutionV2` → V2 `execution`）

| 对照项 | 旧版实现 | V2 当前实现 | 差距 | 恢复建议 | 源码证据 |
|---|---|---|---|---|---|
| 页面定位 | 本地模拟执行工作台（明确 Badge "本地任务 · 无真实设备通信"）：准备卡（选菜谱/设备/工艺版本/匹配文件）→ 总览进度 → 步骤表/执行文件 tab + 人工核对勾选 + 开始/取消 → 任务详情/日志 → 历史 | 单页 `two-column`：左设备与工艺（选设备/notice/device-facts/生成或复用执行工艺）；右 `ExecutionResult`（result-strip、需要人工检查 warning、warnings、`execution-steps` 调用文本、cooking_workflow 步骤、"设备指令未下发"） | 无任务模型（创建/开始/取消/状态）、无步骤表与当前步骤高亮、无进度、无日志、无历史；V2 后端 `POST .../execution` 仅即时构建执行产物（`dispatched:false`），无任务持久化 | **真实化重做**：保留 V2 的"生成/复用执行工艺 + 展示产物 + 警告"（F/B）；任务工作台需 V2 后端新增任务持久化/状态机/日志 API（D）；前端按旧版布局（C）重实现，但状态数据来自后端而非 `setTimeout` 模拟；**不恢复 3s 自动推进模拟（E）** | `OLD/src/pages/ProcessExecutionV2.tsx`、`services/executionTaskStore.ts`；`V2FE/src/main.jsx` execution 段；`V2FE/src/components.jsx` ExecutionResult；`API:301` |
| 执行步骤展示 | 表（step/操作/动作/设备/状态 current 高亮）+ 执行文件 `<pre>` | `execution-steps`（`callText` 映射 `device.cooking` set_power/is_rotate、duration_ms → "等待 N 秒"、device.plating、deliver_*）+ cooking_workflow steps | V2 调用文本中文化更完善（A）；缺步骤表/状态/原文 tab | 保留 `ExecutionResult` 并扩展步骤表 + 原文折叠；数据取执行产物 artifact（已有） | `V2FE/src/components.jsx` ExecutionResult；`V2FE/src/presentation.js` |
| 真实设备边界 | 明确标注无真实通信，但仍给"开始执行"按钮（模拟推进） | 明确"真实设备指令未开放"、"设备指令未下发"、`dispatched:false` | V2 更严格诚实 | 保留 V2 边界文案；若未来接设备 Adapter 再开放真实派发，当前任务状态机最多做到"已构建/待人工确认"，不得伪造"运行中" | `V2FE/src/main.jsx` execution 段；`API:301` 返回字段 |
| 历史/日志 | 本地任务历史列表 + 日志卡 | 无 | 缺 | D 类后端：任务记录列表 + 事件日志；C 类前端：历史列表/日志卡 | `OLD/src/services/executionTaskStore.ts`；`API` 无任务路由 |
| 分类结论 | **B（产物展示与布局）+ C（步骤表/任务工作台交互）+ D（任务持久化/状态/日志/历史 API + 设备适配真实派发）+ E（本地 3s 模拟推进与遥测事件总线）** | | | | |

### 7.7 菜谱库（`Admin/RecipeLibrary` → V2 `recipes`）

| 对照项 | 旧版实现 | V2 当前实现 | 差距 | 恢复建议 | 源码证据 |
|---|---|---|---|---|---|
| 列表结构 | PageHeader `RECIPE LIBRARY / 05` + 批量导入/新增；`admin-stats-panel` 5 统计；toolbar 计数 + 分类下拉 + 搜索；`recipe-library-grid` 卡片（封面/占位、分类角标、标题、食材/步骤数、状态行、ID、编辑/删除）；空态 | `RecipeLibrary`：`filter-bar` 6 字段 + 刷新；"共 N 份匹配"；`recipe-grid` 2 列卡片（名称/分类/第 N 版/Badge asset_state/freshness/tags + 删除/恢复按钮）；`RecipeDetail` 子视图 | V2 服务端筛选更强（6 维度 + 软删恢复 + 版本元数据）；缺 5 统计面板、封面图、食材/步骤数摘要、分类下拉专位（filter-bar 有 category 字段）；新增入口在 `RecipeImportPanel`（下方）而非头部 | 保留 V2 筛选与状态字段（F）；补统计卡（可由列表接口返回 counts，D 或前端聚合）、卡片内食材/步骤摘要（detail 已有数据可后端口径化）、编辑按钮直接打开 `RecipeEditorModal` 入口（已有） | `OLD/src/pages/Admin/RecipeLibrary/index.tsx`；`V2FE/src/recipes.jsx`；`API:189`；`src/cooking/recipes/service.py` list_recipes |
| 详情展示 | Hero（封面+facts）；食材表 + 步骤（基础/精细化双列）；`RecipeGraphPanel`（服务端 SVG 图片查看器缩放/放大 Modal） | `RecipeDetail`：result-strip（第 N 版/工艺新鲜度）+ 四层 tab（原始/细化/标准菜谱/工艺）+ 分类/管理标签 + 历史资产与版本记录 + 下载四层 + 编辑 | V2 四层、版本、标签、审核历史远强于旧版（F）；缺封面 Hero、食材/步骤摘要 facts、图谱面板 | 保留 V2 四层主体；补 Hero 摘要（可选）+ 图谱面板（第 9 章）；`LayerDocument` 的食材表可复用 `Ingredients` | `V2FE/src/recipes.jsx`；`V2FE/src/components.jsx` Ingredients；`OLD/.../RecipeLibrary/index.tsx` 后段 |
| 导入 | `RecipeEntryPanel`：单文件 `.json/.txt` ≤2MB；简单结构；批量失败计数 | `RecipeImportPanel`：多文件 `.json,.txt,.md`；逐文件 job 状态（HIT/MISS/pending_review/duplicate_conflict/failed）+ Outcome 文案 + 表格 | V2 更强（F）；缺旧版"填写表单新建"（V2 用 `RecipeEditorModal` 走 job 编译，入口在详情/库中） | 保留 V2 导入；确认新建入口在列表中显眼（补"新增菜谱"按钮，C） | `OLD/src/components/RecipeEntryPanel.tsx`、`services/recipeFileImport.ts`；`V2FE/src/recipes.jsx` RecipeImportPanel |
| 删除与恢复 | 本地删除 + ConfirmDialog（注明仅浏览器） | `POST soft-delete/restore` + `window.confirm`；`include_deleted` 筛选；已删除提示 | V2 真实（F），但确认弹窗为原生 confirm，弱于旧 `ConfirmDialog` | 保留 V2 逻辑；用旧 `ConfirmDialog` 组件替换 `window.confirm`（A） | `V2FE/src/recipes.jsx`；`API:225,231` |
| 审核入口 | 无（旧版无审核） | "关联审核"按钮 → `#reviews`；`reviews` 页审核队列 | V2 新增（F） | 保留 | `V2FE/src/recipes.jsx`；`V2FE/src/reviews.jsx` |
| 分类结论 | **A（ConfirmDialog/卡片视觉/统计卡样式）+ B（列表布局）+ C（新建入口与摘要展示）+ F（V2 筛选/四层/软删/导入/审核入口保留）+ D（封面图/摘要字段口径若后端未返回）** | | | | |

### 7.8 视频库（旧 `Admin/VideoLibrary`）/ 无对应页（V2）

| 对照项 | 旧版实现 | V2 当前实现 | 差距 | 恢复建议 | 源码证据 |
|---|---|---|---|---|---|
| 页面存在性 | `VideoLibrary/index.tsx`：上传视频、toolbar、视频卡片网格（缩略图/占位、标题、样本/本地徽标、时长、绑定菜谱 select、重新上传、删除）、预览 Modal（播放 + 模拟分析进度 + 3 项模拟置信度） | **无** | 整页缺失；V2 后端无视频资产 API | 产品决策项：若需要视频资产库 → 后端新增视频上传/存储/元数据/绑定菜谱 API（D），前端恢复卡片布局（B）+ 上传（C）；**禁止恢复模拟识别进度/置信度（E）**，改为诚实"未解析/待解析"状态 | `OLD/src/pages/Admin/VideoLibrary/index.tsx`；`OLD/src/services/videoStore.ts`；`API` 无路由 |
| 分类结论 | **B（布局）+ C（上传/预览交互）+ D（视频资产后端）+ E（模拟分析）** | | | | |

### 7.9 工艺文件库（`Admin/ProcessLibrary` → V2 `files` + `process`）

见 7.4 表（管理端行）。补充：

| 对照项 | 旧版实现 | V2 当前实现 | 差距 | 恢复建议 | 源码证据 |
|---|---|---|---|---|---|
| 列表形态 | 表格（文件编号/菜谱/设备/版本/创建时间/状态/操作 查看·下载·删除）+ 搜索 | `files` 页无独立工艺文件列表，按当前菜谱展示 `processContent` + 资产版本记录表 | 缺跨菜谱/跨设备的工艺文件总览与搜索 | D 类：后端工艺文件列表接口（含设备、版本、状态）；前端补列表页/区块（B） | `OLD/src/pages/Admin/ProcessLibrary/index.tsx`；`V2FE/src/main.jsx` files 段 |
| 分类结论 | **B + C + D（列表接口/状态机）+ E（本地状态流转）** | | | | |

### 7.10 设备库（`Admin/DeviceLibrary` → V2 `devices`）

| 对照项 | 旧版实现 | V2 当前实现 | 差距 | 恢复建议 | 源码证据 |
|---|---|---|---|---|---|
| 列表与统计 | toolbar 计数 + 在线数；`.device-monitor` 4 格；卡片（图标/名称/类型·类别/状态 Badge/模拟运行状态/温度/能力 tags/ID/编辑/删除） | `device-grid` 卡片（图标、Badge 适配能力已接入、名称、简介、facts：工艺生成已支持/菜谱适配逐项校验/真实设备未连接、前往执行中心）+ notice | 无新增/编辑/删除；无能力 tags 编辑；无统计面板；无模拟运行状态（V2 正确未做模拟） | 保留 V2 真实字段（F）；后端补设备 CRUD API（D，当前 `GET /api/devices` 为内置两项）；前端补编辑 Modal（A/C，可复用旧 `Modal` 样式）；**不恢复模拟遥测/温度/运行状态（E）** | `OLD/src/pages/Admin/DeviceLibrary/index.tsx`；`V2FE/src/main.jsx` devices 段；`API:109` |
| 分类结论 | **A（卡片/Modal 样式）+ C（编辑交互）+ D（设备写接口）+ F（V2 能力事实展示保留）+ E（模拟遥测淘汰）** | | | | |

### 7.11 人工审核（旧 8003 审核卡 + 旧无 React 页 → V2 `reviews`）

| 对照项 | 旧版实现 | V2 当前实现 | 差距 | 恢复建议 | 源码证据 |
|---|---|---|---|---|---|
| 能力 | 8003 `autoReviewList`：card（dish_id、issues stage+message）、修改 textarea（`data-review-structured`）、保存修改/审核通过并继续/取消（无"拒绝"）；`/api/auto-recipe/reviews/{id}`、approve、`resume-review` | `ReviewQueue`：状态筛选、列表、详情、结构化内容编辑、保存/批准并继续/拒绝/恢复重试、审核历史（event.action/时间/note/snapshot）、查看已保存菜谱；后端完整状态机（pending_review/resolved/resume_failed/completed/rejected） | V2 全面强于旧版（F）：新增拒绝与恢复重试、历史审计、状态筛选 | **保留 V2**；仅可补旧版"修改按钮展开编辑器"的紧凑交互（C）与 `ConfirmDialog` 替换 confirm | `STATIC/app.js` renderAutoReviews/editAutoReview/saveAutoReview/approveAutoReview/resumeAutoReview；`V2FE/src/reviews.jsx`；`src/cooking/reviews/service.py` |
| 分类结论 | **F（V2 完整实现保留）+ A（确认弹窗组件）+ C（编辑器交互细节）** | | | | |

### 7.12 系统配置（V2 `settings`，旧版无独立页）

| 对照项 | 旧版实现 | V2 当前实现 | 差距 | 恢复建议 | 源码证据 |
|---|---|---|---|---|---|
| 能力 | 无独立配置页（服务状态散落在 UserLayout 侧栏写死的状态行 + 首页） | `settings-grid` 4 卡：大模型服务（mode + 去问答）、知识图谱服务（同步配置/离线可用）、本地数据存储、配置与使用帮助（tips + 重新检查状态） | V2 新增（F） | 保留；可把旧 8003 连接教程文本并入帮助（B） | `V2FE/src/main.jsx` settings 段；`API:115`；`STATIC/index.html` `conn-tutorial` |
| 分类结论 | **F（保留）+ B（并入旧教程文本）** | | | | |

### 7.13 8003 原生工作台 vs V2 对应页（tab 级映射）

| 8003 tab/能力 | V2 对应实现 | 差距 | 建议 | 证据 |
|---|---|---|---|---|
| chat（WS 流式 + 工具卡 + 动态表单） | `agent` 页（SSE job + `AgentResult` trace） | 无流式增量、无动态交互表单、工具卡为 details | C（前端工具卡/表单按 V2 后端能力；动态表单需后端 job 事件扩展 → D） | `STATIC/app.js`；`V2FE/src/components.jsx` AgentResult |
| automation（流水线 4 卡 + 审核 + 机械臂函数构建/展示 + 四层步骤） | `compile`（录入 + job 进度）、`reviews`（审核）、`process`（工艺树） | 无"四层步骤结构"专用展示、无机械臂函数构建与展示块、无流水线 4 步总览卡 | C：在 `compile`/详情中补"四层步骤结构"展示（A/B，渲染 `autoFinal` 同构数据）；机械臂函数展示并入工艺/执行展示（B） | `STATIC/app.js` renderAutoFinal/showRobotPreview/renderAutoOverview |
| graph（Cytoscape 动态展开） | `graph` 页（计数表） | 无可视化、无展开 | 见第 9 章 | `STATIC/app.js` graphState/expandNode |
| layered（SVG 总览 + 图例） | 无 | 无 SVG 查看器 | 见第 9 章 | `STATIC/app.js` loadLayeredGraph |
| 工作面板：上传菜谱 / 知识库导出 / Cypher / 状态面板 | 上传由 `RecipeImportPanel` 覆盖；其余无 | 知识导出无后端；Cypher 无接口；状态面板不需要 | D（知识导出、受限图谱查询）；E（状态面板/连接教程不恢复为独立架构） | `STATIC/index.html`；`STATIC/app.js` loadKbBtn/exportAllKbBtn/queryBtn |
| 分类结论 | **C（四层步骤展示/机械臂函数/图谱交互）+ D（知识导出、Cypher、WS 流式与动态表单）+ E（CDN Cytoscape、状态面板、第二套架构）** | | | |

### 7.14 逐页分类结论汇总

| 页面 | 主分类 | 次要分类 | 一句话结论 |
|---|---|---|---|
| 首页 | B | A、D、E、F | 视觉方向已继承；补资源统计/任务动态接口；不恢复 dev 服务插件与 localStorage 统计 |
| 视频转菜谱 | 缺失 | C、D、E | 整页待恢复决策；视频解析为占位（E），视频资产需后端（D） |
| 流程查询/图谱 | C | B、D、F | 计数表真实但缺图谱可视化；补 SVG 查看器 + 后视图谱接口 |
| 工艺查询 | A/B | C、D、F | 恢复设备分支查看器（robot 警告+命令原文 / midea 参数卡）；补状态指标与工艺状态机 |
| 智能问答 | C | B、F | V2 真实 Agent 保留；补侧栏卡与工具卡样式/流式（视后端） |
| 执行中心 | C | B、D、E、F | 保留产物与警告展示；任务工作台需后端任务模型；不恢复 3s 模拟 |
| 菜谱库 | F | A、B、C、D | V2 四层/筛选/软删/导入全面保留；补统计、封面、图谱面板、ConfirmDialog |
| 视频库 | 缺失 | B、C、D、E | 待决策；模拟分析淘汰 |
| 工艺文件库 | B/C | C、D、E | 待补工艺列表接口与状态动作；静态图谱不恢复 |
| 设备库 | F | A、C、D、E | 保留真实能力事实；补 CRUD（后端）；不恢复模拟遥测 |
| 人工审核 | F | A、C | V2 完整保留，仅优化交互细节 |
| 系统配置 | F | B | 保留，可并入旧教程文本 |
| 8003 工作台 | C/D | E | 不保留第二套架构，能力融入 V2 页面 |

---

## 8. 菜谱展示差异

### 8.1 旧版菜谱展示元素全清单 `[S]`

| 展示元素 | 旧版实现 | 证据 |
|---|---|---|
| 原始菜谱（名称/分类/食材/步骤） | `RecipeDisplay`（食材表 + 步骤列表）；`RecipeEditor` 表单（名称/分类/食材清单 textarea/步骤 textarea） | `OLD/src/components/Processing/RecipeDisplay.tsx`、`components/RecipeEntryPanel.tsx` |
| 食材与用量 | `Ingredients` 类表格：名称 / 用量+单位 / 分类（调味料或食材）；`parseIngredientLine` 解析"食材 200克"等 | `OLD/src/components/RecipeEntryPanel.tsx`、`RecipeDisplay.tsx` |
| 精细化菜谱 | `PagesPipeline.tsx` 精细化 tab：`service-output-head` + `service-output-metrics` 3 指标 + `output-recipe-fields`（名称/食材用量）+ `output-step-field`（细化步骤） | `OLD/src/pages/PagesPipeline.tsx:86-321`、`components/Processing/ResultComparison.tsx` |
| 精细化前后对比 | `ResultComparison`：`refineRows` 依据 `_refine_report.original` 对比；步骤"已细化/保留原步骤"标记 + 原步骤 `<del>` 删除线 | `OLD/src/pages/User/VideoToRecipe/index.tsx`、`PagesPipeline.tsx` |
| 温度/时间/形状等补全 | 精细化结果中的字段补全（由 5001 refine 返回，含报告）；**V2 无对应展示** | `OLD/src/services/recipeRefinementService.ts` |
| 结构化菜谱 | 编辑器/导入接受 JSON 多别名（`recipe/simple_recipe/standardized/refined/final_json/data/outer`、`dish.dish_id`、中文键名 菜名/菜系/食材/做法等）；`recipeFileImport.ts` | `OLD/src/services/recipeFileImport.ts`（173 行） |
| 分类标签 | `recipeCuisineTags` 合并图谱 tags 或按 category 主词兜底；管理端可"按知识图谱 L1 菜系标签筛选" | `OLD/src/services/recipeStore.ts`、`Admin/RecipeLibrary/index.tsx` |
| 菜谱详情（管理端） | Hero 封面+摘要 facts（食材/基础步骤/精细化步骤/工艺步骤数）、双列食材/步骤、图谱面板、编辑/删除 | `OLD/src/pages/Admin/RecipeLibrary/index.tsx` |
| 存储字段 | `StoredRecipe`: sourceName, image, refinedIngredients, refinedRecipeName, refinedRecipeReady, externalDishId, externalOutputFilename, graphCuisineTags | `OLD/src/services/recipeStore.ts` |

### 8.2 V2 现有菜谱展示 `[S]`

| 展示元素 | V2 实现 | 证据 |
|---|---|---|
| 列表 | `RecipeLibrary`：`filter-bar`（q / category / tag / asset_state / freshness / include_deleted）+ 卡片（名称、分类、第 N 版、Badge asset_state/freshness、tags、软删/恢复） | `V2FE/src/recipes.jsx`；`API:189`；`service.py list_recipes` |
| 四层查看 | `RecipeDetail` `layer-tabs`：原始菜谱（raw）/ 细化菜谱（refined）/ 标准菜谱（canonical）/ 标准工艺（process）；`LayerDocument`：null→"此历史层尚未保存，不会自动生成。"，string→`<pre class="raw-text">`，process→`ProcessTree`，recipe 层→`recipe-detail-grid`（食材表 + 步骤） | `V2FE/src/recipes.jsx` |
| 食材表 | `Ingredients` 组件：食材名称 / 用量 / 类别 | `V2FE/src/components.jsx` |
| 结构化编辑 | `RecipeEditorModal`：格式 `structured_json` / `text` / `markdown`；`textarea.review-json`；经 `/api/recipes/{id}/{raw|refined}` job 提交 | `V2FE/src/recipes.jsx`；`API:211,219` |
| 版本与资产 | 历史资产与版本记录（`/api/recipes/{id}/assets`）；第 N 版；下载完整四层；编辑记录 | `V2FE/src/recipes.jsx`；`API:291` |
| 分类/标签 | `metadata`（分类/管理标签可编辑 PATCH；编译器标签只读）；`canonical_tags` | `V2FE/src/recipes.jsx`；`API:204` |
| 导入 | `RecipeImportPanel`：多文件 `.json,.txt,.md`，逐文件 job + 状态（HIT/MISS/pending_review/duplicate_conflict/failed）+ Outcome | `V2FE/src/recipes.jsx`；`API:391` |
| 状态语义 | `asset_state` valid/legacy/deleted；`freshness` current/stale/unverified；`revision`；`editable{raw,refined}`；`available_layers`；`reviews` | `service.py detail/list_recipes` |

### 8.3 菜谱展示差异表

| 展示项 | 旧版 | V2 | 差距 | 恢复建议 | 分类 |
|---|---|---|---|---|---|
| 原始菜谱/食材/步骤 | `RecipeDisplay` 表单式 | `Ingredients` 表 + 步骤；`raw-text` 原文 | V2 可读性偏"原文"，缺旧版结构化卡片感 | 保留 V2 数据与 `LayerDocument` 逻辑；用旧 `RecipeDisplay` 样式/组件包裹结构化层（A/B） | A/B |
| 精细化前后对比 | `ResultComparison`（`<del>` 删除线 + "已细化/保留原步骤"标记 + 3 指标） | 无对比视图（仅 refined 层独立查看） | 缺失核心阅读体验；V2 是否有对比数据来源需确认（`detail.layers.refined` 有结构化数据，无 `_refine_report` 明确字段 → 可能 D） | 新增 `RefineComparison` 组件（A 移植 `ResultComparison` 样式），数据优先用 V2 layers 差异计算；若需 refine report 字段 → D（后端在 refined layer 返回报告或 diff） | A/D |
| 补全信息（温度/时间/形状） | 5001 refine 报告字段逐个补全展示 | 直接看 refined 层 JSON/结构化字段，无专门高亮 | 无补全标注 | 若恢复对比组件，可在 diff 中高亮新增字段（时间/温度/形状各归入参数/约束字段）；依赖 diff 数据结构（同上一行） | A/C |
| 结构化菜谱 | 编辑器接受多别名 JSON、`.txt` 解析 | 四层 + `structured_json/text/markdown` 三种输入 + `.md` | V2 更强（F） | 保留 V2 导入/编辑；若需兼容旧格式别名，由后端/前端解析器增强（可选） | F/C |
| 分类标签 | `recipeCuisineTags`（图谱 tags 兜底 category） | `canonical_tags`（只读）+ `metadata.tags`（可编辑）+ 按 tag/category 筛选 | V2 更强（F） | 保留 | F |
| 封面图 | 卡片/详情有封面图（本地存 image） | 无封面图展示 | 缺视觉资产 | D（后端图层/元数据是否有 image 字段需确认；如无则新增上传/字段）；前端预留封面占位样式（旧 `recipe-card`/`recipe-cover` 样式仍在 V2 style.css 中但未使用） | D/B |
| 列表统计与摘要 | 5 统计卡 + 卡片"N 种食材 · N 步" + 状态行 | 仅"共 N 份匹配" + 卡片标签（无食材/步骤数） | 缺摘要数字 | 后端 `list_recipes` 补 ingredient_count/step_count 或前端按需拉详情（不推荐 N+1）；或前端摘要按 `detail` 缓存 | D/C |
| 精细化步骤编辑入口 | 编辑器直接改 refined（`saveRefinedSteps`） | `editable.refined` 控制可编辑；modal 提交 `refined` job | V2 语义更严格（F） | 保留 | F |
| 缺失层处理 | 无分层概念 | "此历史层尚未保存，不会自动生成。" + 缺失 tab 标注 | V2 更强（F） | 保留 | F |

**结论（第 8 章）**：数据与语义层面 V2 已超过旧版，主要差距在**阅读体验**——精细化前后对比（删除线/标记/指标）、封面图、列表摘要、补全字段高亮。建议以 `ResultComparison` 为蓝本做 `RefineComparison`（A，数据走 B/D），本轮不恢复 localStorage 菜谱存储。

---

## 9. 图谱展示差异

### 9.1 旧版图谱展示的四个实现层次 `[S]`

| 层次 | 实现 | 数据源 | 交互 |
|---|---|---|---|
| ① 用户端流程查询 `GraphViewer` | 前端组件渲染服务端 SVG；`createPortal` lightbox | `getLayeredGraphSvg`（8003 `/api/graph/layered*`）；生成链路 `runAutoRecipe → importAutoRecipeGraph` | 缩放 ±10%（0.5–2）、全屏放大（滚轮 0.5–5 非被动、拖拽平移、复位、下载 SVG Blob、Esc、body overflow hidden） |
| ② 管理端 `RecipeGraphPanel` | 取 SVG → `<svg>` 提取 → 注入样式类（`.layered-graph/.layer-label/.edge/.graph-node/.dish-node/.tag-node/.phase-node/.abstract-node/.step-node/.state-node/.node-text`）→ Blob `<img>` | `getLayeredGraphSvg(dishId)` | 缩小/百分比/放大/重置/放大查看 Modal；说明"SVG 由 Python 服务端根据图数据库实时生成" |
| ③ 管理端工艺文件库 `DynamicProcessGraph` | 前端 SVG 布局（L0..L4 分层），节点 click 展开/收起（`+`/`−`）、`<marker>` 箭头曲线、层标签线、"已加载 N 个节点" | `getGraphDishes(dishId)` 初始化 + `expandGraphNode`（`/api/graph/expand/{id}`）+ `filterProcessGraphNodes/Edges`、`collapseGraphBranch`、`mergeGraphNodes/Edges` | 逐节点动态展开/收起；无 `externalDishId` 提示未导入 |
| ④ 旧 8003 原生 graph tab | Cytoscape（CDN）动态图；`graphState`（expansions/expandedNodeIds/terminalNodeIds/loadingNodeIds/requestVersion）；`calculateLayeredPositions`；`loadGraphOverview` → `/api/graph/dishes`、`expandNode` → `/api/graph/expand/{id}`、`collapseGraphNode`、`collapseAllGraphNodes`、`fitGraphBtn`；层说明 L0 菜品 → L1 标签 → L2 阶段 → L3 抽象步骤 → L4 具体步骤 → 状态 | 同上 + `/api/graph/dishes` | 画布适应、展开/收起、全部收起、菜谱切换 |
| ⑤ 旧 8003 layered tab / `ProcessGraph` 静态 | 服务端 SVG（`/api/graph/layered` 全部 `.layered-dish-block` 或 `/api/graph/layered/{dish_id}`）；`ProcessGraph` 为 `buildProcessGraph(mock)` 静态 L0–L4 SVG（`kg-*`） | 真实（layered）/ mock（ProcessGraph） | 图例 `LAYERED_LEGEND`、`LAYERED_LEGEND` 静态 |

### 9.2 V2 现有图谱展示 `[S]`

| 项 | 实现 |
|---|---|
| 用户端 `graph` 页 | Card "菜谱知识图谱" + `GraphResult`：`data.nodes / data.relationships` 计数、`graph-groups` 按 label 计数卡、节点表前 40 行、Badge `sync_status/stale` |
| 管理端 `recipes` 详情 | Phase 1 没有图谱面板（`RecipeDetail` 只有四层与历史）；`RecipeEditorModal` 无图谱 |
| 后端接口 | `GET /api/recipes/{id}/graph`（本地投影，`API:322`）；`POST /api/recipes/{id}/graph/project`（`API:332`）；`GET /api/graph/find`（`API:339`）；`POST /api/recipes/{id}/process`、`/api/recipes/{id}/assets` |
| 已知缺口 | 无 SVG 生成/返回；无 `/layered`、`/dishes`、`/expand`；无分层 L0–L4 模型展示（本地投影 label 是否对应 L0–L4 需确认，后端 GraphProjector 未在本轮逐行读取 → 列入 U/D 待确认） |

### 9.3 图谱差异表

| 展示项 | 旧版 | V2 | 差距 | 恢复建议 | 分类 |
|---|---|---|---|---|---|
| 图谱可视化 | SVG（服务端生成或前端分层布局） | 仅计数 + 表格前 40 行 | **根本差距**：无图 | 引入统一 `GraphViewer`（移植旧组件 A：SVG 渲染容器、缩放/拖拽/lightbox/下载）；数据来自 V2 | A/C |
| 分层 L0–L4 | 旧版图例与分层布局（L0 菜品→L1 标签→L2 阶段→L3 抽象步骤→L4 具体步骤→状态） | 节点 label 分组计数（是否 L0–L4 需确认） | 缺分层语义展示 | 前端组件保留分层布局算法（可移植 `layout` 思路）；数据由后端提供层/label 字段 → D（若投影缺层字段） | C/D |
| 缩放/拖拽/全屏 | `GraphViewer` 0.5–2 缩放、lightbox 滚轮 0.5–5、拖拽平移、复位、Esc | 无 | 交互缺失 | 直接移植旧 `GraphViewer` 交互（A） | A |
| 下载 | SVG Blob 下载 | 无（仅有节点表 JSON 可下载？不明确） | 缺 | `GraphViewer` 自带下载；若数据是投影 JSON 可提供 JSON 下载 | A |
| 节点颜色/形状/图例 | SVG 类名 + 图例 | 仅 label 分组卡 | 缺 | 随 SVG/分层组件恢复；定义 L0–L4 颜色图例 | A/B |
| 动态展开/收起 | `DynamicProcessGraph` + `/api/graph/expand/{id}`；8003 Cytoscape 同 | 无 | 缺后端 expand | D（后端新增 `/api/graph/expand/{id}` 或等价接口，复用 V2 GraphProjector/Neo4j 连接）；C（前端节点展开/收起交互移植） | C/D |
| 生成/导入 | `runAutoRecipe → importAutoRecipeGraph`（用户端一键生成图谱） | 有 `GET .../graph` 与 `POST .../graph/project`；**前端 graph 页无"生成/投影"按钮** | 缺触发入口 | 前端补"生成/更新图谱"按钮 → 调 `POST /api/recipes/{id}/graph/project`（C，现有接口即可） | C |
| 图谱依赖 | Neo4j 服务 + 8003 | V2 本地投影/GraphProjector（`sync_status/stale`） | V2 不依赖 Neo4j 可用（更好） | **以后端本地投影为主路径**（F 保护），Neo4j 仅可选同步；不要强制依赖 Neo4j | F |
| 管理端图谱面板 | `RecipeGraphPanel`（history SVG 图片 + 缩放工具） | 无 | 缺 | 在 `RecipeDetail` 增加"图谱"区块（复用统一 `GraphViewer`，B/C） | B |
| 8003 Cytoscape | CDN 外链 | — | — | 不恢复外链；以 SVG 方案实现同等交互 | E |

**结论（第 9 章）**：图谱是本次审查**最大的功能/体验缺口**。旧版组件与交互可移植性高（`GraphViewer`、`DynamicProcessGraph` 的布局与交互逻辑），但需 V2 后端补足图谱数据接口（分层/展开/SVG 或投影 ↔ 前端布局）。建议路线：先做"投影数据 → 前端 SVG 分层渲染 + 缩放/拖拽/下载/全屏"（不弱依赖服务端 SVG），后端补 `expand` 级联展开；Neo4j 继续作为可选数据源而非强依赖。

---

## 10. 工艺及设备函数展示差异

### 10.1 旧版展示清单 `[S]`

| 展示项 | 旧版实现 | 证据 |
|---|---|---|
| 工艺文件（通用） | `ProcessFileViewer`：标题、下载按钮（.txt）、人工核对 `warnings` 列表、步骤卡含 `actions`、命令原文 `<pre>` | `OLD/src/components/Processing/ProcessFileViewer.tsx` |
| 美的微蒸烤工作流 | `MideaWorkflowViewer`：每步 `step_id · action`、`executor`、`requires_confirmation`、`instruction`、参数 `dl`（模式/温度/时长/备注）；`midea-workflow.css`（11 行） | `OLD/src/components/Processing/MideaWorkflowViewer.tsx`、`styles/midea-workflow.css` |
| 标准工艺树 | `ProcessTree`（`details/process-node depth-N`，节点类型 + 名称 + 子节点数 + params.actions + params.times）；V2 已有同名移植 | `OLD/src/components/UI.tsx`（ProcessTree 在 components）、`V2FE/src/components.jsx` |
| 工艺文件库详情 | `ProcessLibrary`：meta 4 项（来源菜谱/关联设备/版本/状态）、动作（下载/发布/归档/删除，review/failed 提示）、版本管理卡、步骤卡 `process-refined-list`、设备执行文件 `<pre>`、`DynamicProcessGraph` | `OLD/src/pages/Admin/ProcessLibrary/index.tsx` |
| 机械臂设备函数 | 8003"机械臂函数构建"（`autoOutputSelect` + `autoRobotBuildBtn` → `autoRobotResult`）与 `showRobotPreview`（机械臂候选序列文本 + 警告）；`autoRobotResult` 展示 | `STATIC/app.js`；`STATIC/index.html` automation tab |
| BTBU 执行步骤 | `processPipelineService` 为 `BtbuCookingDeviceAPI` 生成 commands（含人工核对警告，不发送设备）；执行文件下载 .txt | `OLD/src/services/processPipelineService.ts`、`deviceStore.ts`（`ROBOT_API_CAPABILITY='BtbuCookingDeviceAPI'`） |
| 参数（时间/温度/功率） | `callText` 解析 `device.cooking` (`set_power` / `is_rotate` / `duration_ms`) → 中文；midea 参数表模式/温度/时长 | `OLD/src/presentation.js` 对应逻辑（V2 版更完善）；`MideaWorkflowViewer` |
| 人工 vs 设备操作 | 步骤/命令中区分人工与设备动作（`requires_confirmation`、人工核对 warnings）；V2 `toolNames`/`words` 有 `deliver_ingredient` 人类操作与 `device.*` 设备操作映射 | `presentation.js`、`MideaWorkflowViewer` |
| 警告与不支持动作 | `robotWarnings` / `mideaWarnings`；`warningText`（unsupported material / unsupported / no-op / duration defaulted / mode not recognized / temperature missing / lead time exceeds）→ 中文 | `OLD/src/services/processPipelineService.ts`；`V2FE/src/presentation.js` |
| 下载 | robot → .txt，steam_roast → .json | `OLD/src/pages/User/RecipeToProcess/index.tsx` |
| 工艺状态与发布/归档 | `generated/published/archived/review/failed/draft`；`updateProcessStatus` 本地流转 | `OLD/src/services/processStore.ts`、`Admin/ProcessLibrary/index.tsx` |
| 进入执行中心 | 传递 `executionTarget {recipeId, deviceId, processId}` | `OLD/src/areas/UserArea.tsx`、`ProcessExecutionV2.tsx` |

### 10.2 V2 现有展示 `[S]`

| 展示项 | V2 实现 |
|---|---|
| 工艺树 | `ProcessTree` 递归 details（节点类型 + 名称 + 子节点数；params.actions、params.times） |
| 执行调用文本 | `ExecutionResult`：`execution-steps`（`callText` 解析 `device.cooking set_power/is_rotate`、`duration_ms`→"等待 N 秒"、`device.plating`、`deliver_(ingredient|seasoning)`）；`cooking_workflow` steps；`warningText` 警告中文；"需要人工检查"warning 区；"设备指令未下发" |
| 工艺接口 | `GET /api/recipes/{id}/process`（`API:271`）、`POST /api/recipes/{id}/process`（`API:281`，重新生成）、`POST /api/recipes/{id}/execution`（`API:301`，构建执行产物，`dispatched:false`）、`GET /api/recipes/{id}/assets`（`API:291`） |
| 文件下载 | 资料文件/版本记录下载（`/api/assets/artifact/artifact:{id}:btbu_robot` 类） |
| 设备 | `GET /api/devices`：2 台内置（`robot` / `steam_roast`）+ 能力字段（适配能力已接入等） |
| 缺失 | 无 `ProcessFileViewer`、无 `MideaWorkflowViewer`、无步骤卡与命令原文分段、无机械臂函数独立展示、无工艺状态机/发布/归档、无版本加载切换 |

### 10.3 工艺及设备函数差异表

| 展示项 | 旧版 | V2 | 差距 | 恢复建议 | 分类 |
|---|---|---|---|---|---|
| 工艺文件查看 | `ProcessFileViewer`（标题/下载/警告/步骤卡 actions/命令原文） | `ProcessTree`（树状存在性展示） | 可读性与信息量低：缺警告列表、命令原文、步骤卡 | 新增/移植 `ProcessFileViewer`（A，数据适配 V2 `artifact` 形状 → B）；在 `process`、`files`、`execution` 复用 | A/B |
| 机器人（BTBU）步骤 | 步骤卡含 actions + 命令原文 + 人工核对 warnings | `ProcessTree` + `ExecutionResult` 的 `execution-steps`/warnings（文本化） | 缺结构化步骤卡与原文区；V2 中文警告解析更好（F） | 组合：`ExecutionResult` 警告/调用文本保留（F）+ `ProcessFileViewer` 布局呈现文件原文与步骤卡 | A/B/F |
| 美的微蒸烤工作流 | `MideaWorkflowViewer`：step_id/action/executor/requires_confirmation/instruction/参数 dl（模式/温度/时长/备注） | 无专门视图，仅 `ProcessTree` 通用树 | 缺参数表与 executor 展示 | 移植 `MideaWorkflowViewer`（A）与 `midea-workflow.css`（A）；后端需在 process artifact 内提供 workflowSteps 结构（`service.py` 未逐行确认，若缺 → D） | A/D |
| 机械臂函数 | 8003 `autoRobotResult` / `showRobotPreview` 候选序列+警告 | 无独立展示（仅调用文本） | 缺独立"机械臂函数"块 | 作为 `ProcessFileViewer`/`files` 的子区块恢复（B/C）；数据取 artifact 的 commands/robot 字段（若缺 → D） | B/C/D |
| 参数（时间/温度/功率） | midea dl 参数 + callText | `callText` 中文（"等待 1.5 秒"等），`warningText` 中文 | 参数展示分散 | 保留 `presentation.js`（F）；midea 组件内做参数表 | A/F |
| 人工 vs 设备操作 | `requires_confirmation`、warning 标记 | `cooking_workflow` steps + warnings | V2 有区分但不显式 | `ProcessFileViewer`/`MideaWorkflowViewer` 显式标注 executor/人工确认 | A |
| 警告与不支持动作 | warnings 数组；7 类 warning 文本 | `warningText`（7 类）+ "需要人工检查"区 | V2 更完整（F） | 保留，并放入 step 相关展示区 | F |
| 下载 | robot .txt / midea .json | 资产 artifact 下载 | 格式/入口不一 | 保留下载；`ProcessFileViewer` 增加"下载工艺文件"按钮（A） | A/F |
| 状态/发布/归档 | 本地状态机（generated→published→archived）+ review/failed 提示 | 无状态；仅 `freshness`（current/stale/unverified）与 `asset_state` | 缺版本生命周期管理 | **D**：后端工艺版本发布/归档状态接口；C：前端动作按钮与状态 Badge；**不恢复 localStorage 流转（E）** | C/D/E |
| 版本切换 | 本地历史版本列表 + "加载版本" | `assets` 表（类型/状态/版本与文件）只读列出 | 无切换/对比 | D：后端按版本获取工艺内容；C：详情切换 UI | C/D |
| 进入执行中心 | 传 `executionTarget` | `execution` 页选设备 + 当前菜谱；无"从工艺详情直达"入口 | 缺直达链路 | `process`/`files` 增加"去执行"按钮（C） | C |

**结论（第 10 章）**：V2 的 `ProcessTree` 只是"工艺存在性"展示，需恢复旧版的**设备分支查看器**（robot 步骤卡/警告/命令原文；midea 工作流参数表）与**机械臂函数展示块**。`presentation.js` 中文化是 V2 优势应保留；状态/发布/归档/版本切换属 D+E 分界（后端补，前端重做，不恢复本地状态）。

---

## 11. 执行中心展示差异

### 11.1 旧版执行中心展示模型（明确为本地模拟） `[S]`

| 区块 | 展示内容 | 数据/行为 |
|---|---|---|
| 头部 | Badge "本地任务 · 无真实设备通信" | 诚实标注 |
| 任务准备 | 选菜谱 / 设备 / 工艺版本 / 工艺文件匹配状态；按钮：加载已有工艺文件、生成工艺文件（4 阶段 850ms 模拟进度）、创建执行任务、准备新任务 | localStorage；生成进度为模拟 |
| 总览 | 当前任务进度条；任务关系图（菜谱→工艺文件→设备执行） | 本地 |
| 步骤区 | tab 执行步骤（表 step/操作/动作/设备/状态 current 高亮）；tab 执行文件 `<pre>` | 本地 |
| 人工核对 | `execution-warning-ack` 勾选框 | 本地 |
| 控制 | 开始执行 / 取消任务 | 本地模拟状态机（3s/步推进；失败中止） |
| 详情与日志 | 任务编号/菜谱 ID/设备 ID/工艺 ID/登记能力/创建时间；执行日志 | 本地 |
| 历史 | 任务记录列表 | 本地 |
| 副作用 | `simulationEventBus` 发布 `deviceTelemetry` / `videoSimulation` / `recipeSimulation` 驱动设备库等刷新 | 模拟 |

### 11.2 V2 现有执行展示 `[S]`

| 区块 | 展示内容 | 数据/行为 |
|---|---|---|
| 设备与工艺（左） | 目标设备 select（2 项）、notice info、device-facts（当前菜谱/资产状态/真实设备指令未开放）、"生成或复用执行工艺"按钮 | `POST /api/recipes/{id}/execution` → 返回 `{status, recipe_id, device_id, artifact, asset_id, reason, requires_review, dispatched:false, url}`（`API:301`） |
| 执行工艺结果（右） | `ExecutionResult`：result-strip、需要人工检查 warning、warnings 列表（中文 `warningText`）、`execution-steps`（`callText` 中文步骤）、`cooking_workflow` steps、"设备指令未下发" | 后端返回 artifact |
| 下载 | 资产 `/api/assets/...` 下载 | 真实 |
| 缺失 | 任务创建/开始/取消/进度/当前步骤/日志/历史；设备在线/忙碌状态；人工核对勾选归档；步骤表；执行文件原文 tab | 后端无任务持久化接口（`API` 全文无 `/execution/tasks` 类路由） |

### 11.3 执行中心差异表

| 展示项 | 旧版（本地模拟） | V2（真实产物，无任务） | 差距/真实性判断 | 恢复建议 | 分类 |
|---|---|---|---|---|---|
| 执行产物展示 | 步骤表 + 文件原文 + 警告 + 勾选 | `ExecutionResult`（中文调用文本 + 警告 + 设备指令未下发） | V2 真实（F）；缺步骤表/原文/勾选 | 保留 `ExecutionResult` 核心；增补步骤表（step/操作/动作/设备）、原文折叠、人工核对勾选（本地 UI 状态仅确认，不伪造成任务状态） | A/B/F |
| 任务准备与匹配 | 选菜谱/设备/版本 + 匹配状态 + 生成/加载 | 选设备 + 当前菜谱 + 生成或复用 | 缺版本选择与工艺匹配状态展示 | 复用 `execution` 现有数据补匹配状态（C）；版本选择依赖工艺版本接口 D | C/D |
| 任务生命周期（创建/开始/取消/状态） | 本地 store 模拟（3s 推进、失败中止） | 无 | **不得恢复模拟推进（E）**；真实任务需后端 | D：新增执行任务 API（创建/开始/取消/状态/步骤进度），与真实设备 Adapter 分离；前端只展示后端状态 | D/E |
| 当前步骤/进度/时间 | 本地推导 | 无 | 缺；只能来自真实任务状态 | D（任务/步骤时间戳）+ C（前端进度/当前步骤组件，移植旧 `dispatch-steps-card` 布局） | C/D |
| 日志 | 本地事件日志 | 无 | 缺 | D（任务日志 API）；C（日志卡 UI） | C/D |
| 历史 | 本地列表 | 无 | 缺 | D（历史任务列表 API）；C（列表卡） | C/D |
| 设备状态 | 模拟运行状态/温度/遥测 | `GET /api/devices` 内置 2 台 + 能力事实（无在线状态/遥测） | 真实边界：V2 正确不伪造遥测 | 保留 V2"未连接"事实；若产品要展示设备实时状态 → D（真实 Adapter 遥测订阅），**不恢复模拟遥测/温度（E）** | F/D/E |
| 设备指令下发 | 明确不下发（仅本地模拟） | `dispatched:false` 明确未下发 | V2 更严格 | 保持 `dispatched:false` 标注，未来真实派发只有在 Adapter 真实回执后才可显示"已派发" | F |
| 错误/失败 | 步骤失败中止（模拟） | `status/reason` 返回（如缺工艺/缺能力/requires_review） | V2 真实失败语义 | 保留并中文化 `reason`（`presentation.requestError`/新映射） | F |

**结论（第 11 章）**：执行中心不可恢复旧版"本地模拟执行"作为业务功能；应保留 V2 真实产物展示，并以后端新增任务模型（D）为前置条件，按旧版工作台布局（C）重做执行工作台。验收时任何"运行中/已完成"状态必须有后端任务记录支撑。

---

## 12. 可直接复用的旧版组件和样式（12 项档案）

> 行号说明：带"约"者为基于文件结构/函数起点的近似定位，未逐行精读的部分标记 `[S?]`；其余为已核对的模块级行号。所有结论均基于源码，无运行时截图。

### 12.0 复用总览

| 编号 | 组件/资源 | 旧路径 | 迁移等级 | 目标位置 |
|---|---|---|---|---|
| C-01 | UI 原语（PageHeader/Card/Badge/StatCard/Button/Modal/…） | `OLD/src/components/UI.tsx` | A（需去 TS + 图标替换） | `V2FE/src/components.jsx`（扩展）或新 `ui.jsx` |
| C-02 | ConfirmDialog | `OLD/src/components/ConfirmDialog.tsx` | A | `V2FE/src/components.jsx`，替换 `window.confirm` |
| C-03 | Breadcrumb | `OLD/src/components/Breadcrumb.tsx` | A/B | V2 `main.jsx` 面包屑区 |
| C-04 | Layout 壳层（Main/User/Admin） | `OLD/src/components/Layout/*.tsx` | B（结构借鉴，不用其导航逻辑） | `V2FE/src/main.jsx` 壳层 |
| C-05 | GraphViewer（SVG 缩放/拖拽/全屏/下载） | `OLD/src/components/Processing/GraphViewer.tsx` | A（纯展示，轻适配） | `V2FE/src/components.jsx` 或新 `graph.jsx`；`graph` 页、`recipes` 详情、`files` |
| C-06 | ProcessFileViewer（工艺文件/步骤/警告/原文） | `OLD/src/components/Processing/ProcessFileViewer.tsx` | A/B | 新 `process.jsx`；`process`/`files`/`execution` |
| C-07 | MideaWorkflowViewer（微蒸烤工作流参数卡） | `OLD/src/components/Processing/MideaWorkflowViewer.tsx` + `styles/midea-workflow.css` | A/B（依赖数据形状） | 新 `process.jsx`；`process`/`files` |
| C-08 | RecipeDisplay（结构化菜谱卡） | `OLD/src/components/Processing/RecipeDisplay.tsx` | A/B | `V2FE/src/components.jsx` / `recipes.jsx` |
| C-09 | ResultComparison（精细化前后对比） | `OLD/src/components/Processing/ResultComparison.tsx` | A/B（数据需适配） | 新 `recipe-diff.jsx`；`recipes` 详情 / 录入页 |
| C-10 | DynamicProcessGraph（分层 SVG 展开/收起布局） | `OLD/src/pages/Admin/ProcessLibrary/index.tsx` 内组件 + `services/graphDisplay.ts` + `services/cookingProcessApi.ts` | C（布局逻辑可移植，数据改 V2 API） | 新 `graph.jsx`；`graph`/`files`/`recipes` |
| C-11 | 工艺列表/详情外壳（ProcessLibrary） | `OLD/src/pages/Admin/ProcessLibrary/index.tsx` | B/C（外壳借鉴，store 替换） | `V2FE/src/main.jsx` `files` 页重构 |
| C-12 | 工作流与步骤辅助（ProgressIndicator / WorkflowNavigation / VideoPlayer / StepCard 样式） | `OLD/src/components/Processing/*.tsx` | A/C | `V2FE/src/components.jsx`；`compile`/`graph`/`execution` |
| C-13 | 首页视觉（Hero/NumberCard/ResourceGrid/StatusStrip/TaskLogCard + `home-redesign.css`） | `OLD/src/components/Home/*.tsx` + `styles/home-redesign.css` | B（视觉继承，数据换 API） | `V2FE/src/main.jsx` home 段 + `style.css` |
| C-14 | 主题变量与三区 CSS（`user-redesign.css`/`admin-redesign.css`/`unified.css`/`styles.css` 关键类） | `OLD/src/styles/*.css` | B（抽取规则，不整文件引入） | `V2FE/src/style.css` 或 `theme.css` |

### 12.1 组件档案（每个 12 项）

#### C-01 `UI.tsx` 通用原语
| 项 | 内容 |
|---|---|
| 旧项目精确路径 | `D:/work/cooking-code/CulinaryMaster/src/components/UI.tsx` |
| 组件名 | `PageHeader`、`Card`、`SectionTitle`、`Badge`、`StatCard`、`Button`、`Progress`、`EmptyState`、`SearchBox`、`TimelineItem`、`Modal`、`IconSet`（另有 `WorkflowNav` 等） |
| 函数或类 | 全部为函数组件（`export function …`） |
| 主要行号 | 约 `L1–L380`（文件未逐行编号核对，组件依次排列） `[S?]` |
| Props 与输入 | PageHeader: `eyebrow,title,description,actions`；Badge: `tone,children`；Button: `variant,icon,children,onClick`；Modal: `open,title,onClose,footer,children`；EmptyState: `title,text,action`；StatCard: `label,value,hint`；SearchBox: `value,onChange,placeholder` |
| 依赖组件 | `lucide-react` 图标、React |
| 依赖样式 | `styles.css` 中 `.page-header/.badge/.btn/.card/.empty-state/.modal-*` 等 + `unified.css` 变量 |
| 是否依赖 localStorage | 否 |
| 是否依赖旧 API | 否 |
| 能否直接迁移 | **能**（去 TypeScript 类型、图标替换或引入 lucide-react、类名 CSS 抽取） |
| 需适配内容 | TS→JS；V2 已有 `Card`/`Badge`/`Empty` 与手写 `Icon`，应合并而非重复定义；`Button` 的 icon 改传 `Icon`；`Modal` 需补焦点管理/Esc；`window.confirm` 相关替换用 C-02 |
| 建议在 V2 的位置 | `V2FE/src/components.jsx` 扩展（或新建 `V2FE/src/ui.jsx` 统一导出） |

#### C-02 `ConfirmDialog`
| 项 | 内容 |
|---|---|
| 旧项目精确路径 | `D:/work/cooking-code/CulinaryMaster/src/components/ConfirmDialog.tsx` |
| 组件名 | `ConfirmDialog` |
| 函数或类 | 函数组件 |
| 主要行号 | 约 `L1–L80` `[S?]`（文件短小，摘要已确认 props 语义） |
| Props 与输入 | `open/onConfirm/onCancel/title/message/confirmText/cancelText/variant(danger|warning|info)/role="alertdialog"` |
| 依赖组件 | React、`Modal` 或自绘遮罩、`lucide-react`（AlertTriangle 等） |
| 依赖样式 | `styles.css` 中 `.confirm-*` 类、`Modal` 样式 |
| 是否依赖 localStorage | 否 |
| 是否依赖旧 API | 否 |
| 能否直接迁移 | **能** |
| 需适配内容 | 去 TS；类名/变量对齐 V2 `style.css`；V2 `recipes.jsx` 的 `window.confirm`（软删/恢复）替换为它（异步 pending 态） |
| 建议在 V2 的位置 | `V2FE/src/components.jsx`，用于 `recipes.jsx`（软删/恢复）、`reviews.jsx`（拒绝/批准确认）、未来设备/工艺删除 |

#### C-03 `Breadcrumb`
| 项 | 内容 |
|---|---|
| 旧项目精确路径 | `D:/work/cooking-code/CulinaryMaster/src/components/Breadcrumb.tsx` |
| 组件名 | `Breadcrumb` |
| 函数或类 | 函数组件 |
| 主要行号 | 约 `L1–L60` `[S?]` |
| Props 与输入 | `items: {label, onClick?}[]` 或路径段 + 点击返回 |
| 依赖组件 | `lucide-react`（ChevronRight） |
| 依赖样式 | `styles.css` `.breadcrumb*` |
| 是否依赖 localStorage | 否 |
| 是否依赖旧 API | 否 |
| 能否直接迁移 | **能**（逻辑改接 V2 `go('home')` 等） |
| 需适配内容 | 点击回调改为 V2 hash 导航 `go()`；V2 现有面包屑为纯展示文本（`main.jsx` 非首页头部），可升级为可点击（首页/工作区/当前页） |
| 建议在 V2 的位置 | `V2FE/src/components.jsx` + `main.jsx` 非首页头部 |

#### C-04 Layout 壳层（MainLayout / UserLayout / AdminLayout）
| 项 | 内容 |
|---|---|
| 旧项目精确路径 | `D:/work/cooking-code/CulinaryMaster/src/components/Layout/MainLayout.tsx`、`UserLayout.tsx`、`AdminLayout.tsx` |
| 组件名 | `MainLayout`、`UserLayout`、`AdminLayout` |
| 函数或类 | 函数组件 |
| 主要行号 | 各文件约 `L1–L80` `[S?]`（已读结构：顶栏/侧栏/面包屑/子内容插槽） |
| Props 与输入 | `children`、`currentPage`、`onNavigate(page)`、`caseName` 等；Admin 传页面键与回调 |
| 依赖组件 | `Breadcrumb`、`lucide-react`、`navigation/areaNav.ts`（页面定义、guard） |
| 依赖样式 | `styles.css`（`.app-shell/.sidebar/.topbar/.main-content`）+ `user-redesign.css`/`admin-redesign.css` 作用域类（`.user-area-page/.admin-area-page`） |
| 是否依赖 localStorage | 否（仅结构；但侧栏"服务状态"行为写死文案） |
| 是否依赖旧 API | 否（`UserArea` 层才调 API） |
| 能否直接迁移 | **部分**：布局结构/侧栏层级可借鉴；导航与守卫逻辑不照搬（V2 已 hash 导航 + 10 页映射） |
| 需适配内容 | 侧栏 5+4 项映射到 V2 `userPages/adminPages`；移除写死的服务状态行（V2 已有 sidebar-bottom 状态区 + API 驱动）；V2 现有壳层已具备顶栏/侧栏/区切换，建议只吸收：①侧栏底部服务项的真实 API 状态展示；②面包屑可点击；③`keep-alive` 页面状态保留思路（V2 单组件状态天然保留） |
| 建议在 V2 的位置 | `V2FE/src/main.jsx` 壳层（不引入第二套 Layout） |

#### C-05 `GraphViewer`（核心复用）
| 项 | 内容 |
|---|---|
| 旧项目精确路径 | `D:/work/cooking-code/CulinaryMaster/src/components/Processing/GraphViewer.tsx` |
| 组件名 | `GraphViewer` |
| 函数或类 | 函数组件（`useRef` + `createPortal` 到 `document.body` 的 lightbox；原生非被动 wheel 监听；pointer 拖拽） |
| 主要行号 | 约 `L1–L230` `[S?]`（摘要已确认功能点：缩放 ±10% 0.5–2、lightbox 0.5–5、拖拽、复位、下载 SVG Blob、Esc 关闭、下载文件名） |
| Props 与输入 | 推测/结构：`svg` 或 `svgText`（服务端 SVG 字符串）、`title?`、`filename?`（下载名）、缩放回调可选；父组件负责取数 |
| 依赖组件 | React（`createPortal`）、`lucide-react`（ZoomIn/ZoomOut/Maximize2/RotateCcw/Download/X） |
| 依赖样式 | `styles.css` `.graph-viewer/.graph-canvas/.graph-lightbox` 等；无独立 CSS 文件 |
| 是否依赖 localStorage | **否** |
| 是否依赖旧 API | **否**（纯受控展示；数据由 `RecipeToGraph` 的 `getLayeredGraphSvg` 传入） |
| 能否直接迁移 | **能（A）**，仅需 JSX 化 + `createPortal` 目标/DOM id 不冲突 + 图标替换 |
| 需适配内容 | ①SVG 来源改为 V2（服务端 SVG 或前端由投影生成的 SVG 字符串）；②类名可能与其他组件冲突，加前缀或独立 CSS 文件；③下载 Blob 逻辑沿用；④若无 `<style>` 需注入样式（旧 `RecipeGraphPanel` 的 `injectSvgStyles` 逻辑可一起复用） |
| 建议在 V2 的位置 | 新 `V2FE/src/graph.jsx`（或 `components.jsx`）导出 `GraphViewer`，用于 `graph` 页、`recipes` 详情图谱面板、`files` 动态图谱 |

#### C-06 `ProcessFileViewer`
| 项 | 内容 |
|---|---|
| 旧项目精确路径 | `D:/work/cooking-code/CulinaryMaster/src/components/Processing/ProcessFileViewer.tsx` |
| 组件名 | `ProcessFileViewer` |
| 函数或类 | 函数组件 |
| 主要行号 | 约 `L1–L120` `[S?]`（已确认：标题、下载按钮、`warnings` 列表、步骤卡含 `actions`、命令原文 `<pre>`） |
| Props 与输入 | 推测：`title`、`process`（含 commands/steps/robotWarnings）、`onDownload`、`deviceType` 等 |
| 依赖组件 | `lucide-react`、`Badge`/`Card`（UI.tsx 或本地） |
| 依赖样式 | `styles.css` 中 `.process-file-viewer/.process-step-card/.command-preview` 等 `[S?]` |
| 是否依赖 localStorage | 否 |
| 是否依赖旧 API | 否（受控展示） |
| 能否直接迁移 | **能（A）**，需按 V2 artifact 结构适配 props（B） |
| 需适配内容 | V2 artifact 字段命名/层级需映射（`commands` 文本数组、`steps`、警告字段）；下载改走 V2 资产下载或 Blob JSON/TXT；警告文本复用 `presentation.warningText`（更好）；样式抽入 `process.css` |
| 建议在 V2 的位置 | 新 `V2FE/src/process.jsx`；用于 `process` 页、`files` 页、`execution` 页（作为执行产物的"文件视图"并列 tab） |

#### C-07 `MideaWorkflowViewer`
| 项 | 内容 |
|---|---|
| 旧项目精确路径 | `D:/work/cooking-code/CulinaryMaster/src/components/Processing/MideaWorkflowViewer.tsx`；样式 `OLD/src/styles/midea-workflow.css`（11 行） |
| 组件名 | `MideaWorkflowViewer` |
| 函数或类 | 函数组件 |
| 主要行号 | 约 `L1–L80` `[S?]`；`midea-workflow.css` 全部 11 行 |
| Props 与输入 | `workflowSteps: {step_id, action, executor, requires_confirmation, instruction, params{mode,temperature,duration,note}}[]`（名称按旧 `StoredProcessFile.workflowSteps`） |
| 依赖组件 | React；无重依赖 |
| 依赖样式 | `midea-workflow.css`（`.midea-*` 类）+ `styles.css` 基础变量 |
| 是否依赖 localStorage | 否 |
| 是否依赖旧 API | 否 |
| 能否直接迁移 | **能（A）**，依赖 V2 后端是否返回等价 `workflowSteps` 结构（B/D） |
| 需适配内容 | 若 V2 artifact 内为英文/不同键名，需 props 适配层；步骤参数展示保留；`instruction`/`requires_confirmation` 用 V2 `presentation` 中文化；CSS 直接复制 11 行到 V2 `style.css` |
| 建议在 V2 的位置 | 新 `V2FE/src/process.jsx`；`process`/`files` 页按设备分支渲染（steam_roast） |

#### C-08 `RecipeDisplay`
| 项 | 内容 |
|---|---|
| 旧项目精确路径 | `D:/work/cooking-code/CulinaryMaster/src/components/Processing/RecipeDisplay.tsx` |
| 组件名 | `RecipeDisplay` |
| 函数或类 | 函数组件 |
| 主要行号 | 约 `L1–L100` `[S?]` |
| Props 与输入 | `recipe`（name/category/ingredients[]/steps[]/refined…）、`title?`、`compact?` |
| 依赖组件 | `Ingredients`（旧在 `RecipeDisplay` 或内联）、`Badge`/`Card` |
| 依赖样式 | `styles.css` `.recipe-display/.ingredient-table/.step-list` 等 `[S?]` |
| 是否依赖 localStorage | 否 |
| 是否依赖旧 API | 否 |
| 能否直接迁移 | **能（A）**（需去 TS 类型） |
| 需适配内容 | V2 `RecipeDetail`/`LayerDocument` 已有食材表（`Ingredients`）与步骤渲染；建议将 `RecipeDisplay` 的标题/分类/facts/两栏样式抽出并入 `LayerDocument` 的 recipe 分支，而不是整组件替换（避免与 V2 四层逻辑重复） |
| 建议在 V2 的位置 | `V2FE/src/recipes.jsx`（`LayerDocument` 内）或 `components.jsx` |

#### C-09 `ResultComparison`（精细化前后对比）
| 项 | 内容 |
|---|---|
| 旧项目精确路径 | `D:/work/cooking-code/CulinaryMaster/src/components/Processing/ResultComparison.tsx` |
| 组件名 | `ResultComparison` |
| 函数或类 | 函数组件 |
| 主要行号 | 约 `L1–L150` `[S?]`（已确认：`refineRows` 使用 `_refine_report.original` 对比；精细步骤"已细化/保留原步骤"标记 + 原步骤 `<del>`） |
| Props 与输入 | `recipe`/`refined`/`report`（含 `original` 文本） |
| 依赖组件 | `Badge`、`Ingredients`、`lucide-react`（ArrowRight 等） |
| 依赖样式 | `styles.css` `.result-comparison/.refine-diff/del` 等 + `PagesPipeline` 的 `.service-output-*` |
| 是否依赖 localStorage | 否 |
| 是否依赖旧 API | 否（数据由父组件传入；旧数据来自 5001 SSE `_refine_report`） |
| 能否直接迁移 | **能（A）**，前提是 V2 有可构造 diff 的数据（B/D） |
| 需适配内容 | 数据适配：V2 若无 `_refine_report`，需后端在 refined 层/详情返回 diff 或报告（D），或前端按 raw vs refined 步骤文本比对（会降低准确度，需标注"按文本比对"）；样式从 `.service-output-*` 抽取到 V2 `style.css` |
| 建议在 V2 的位置 | 新 `V2FE/src/recipes.jsx` 内 `RefineComparison`（或新文件），`RecipeDetail` 的 refined tab 与 `compile` 结果区 |

#### C-10 `DynamicProcessGraph`（分层动态图谱）
| 项 | 内容 |
|---|---|
| 旧项目精确路径 | `D:/work/cooking-code/CulinaryMaster/src/pages/Admin/ProcessLibrary/index.tsx`（组件 `DynamicProcessGraph`）；辅助：`OLD/src/services/graphDisplay.ts`、`OLD/src/services/cookingProcessApi.ts` |
| 组件名 | `DynamicProcessGraph`（及内部 `ProcessGraph` 静态版，L219–234 `[S]`） |
| 函数或类 | 函数组件 + 辅助纯函数（`filterProcessGraphNodes/Edges`、`collapseGraphBranch`、`mergeGraphNodes/Edges`、`layout`、`expandGraphNode`） |
| 主要行号 | 组件位于 `ProcessLibrary/index.tsx` 约 L40–L200 区域 `[S?]`；`ProcessGraph` L219–234 `[S]` |
| Props 与输入 | `dishId`/`externalDishId`、`nodes/edges`（初始来自 `getGraphDishes`）、展开回调 |
| 依赖组件 | React SVG 元素、`cookingProcessApi.getGraphDishes/expandGraphNode`、`graphDisplay` |
| 依赖样式 | `ProcessLibrary` 相关 `.process-graph*`/`.kg-*` 类（在 `styles.css` `[S?]`） |
| 是否依赖 localStorage | 否（节点状态为组件内 `expanded/expansionCache` state） |
| 是否依赖旧 API | **是**：`getGraphDishes(dishId)`（`/api/graph/dishes`）、`expandGraphNode`（`/api/graph/expand/{id}`） |
| 能否直接迁移 | **不能整搬（C）**：布局/展开/合并逻辑可移植，API 适配层与数据形状需改造 |
| 需适配内容 | ①新增 V2 API 客户端函数（`/api/graph/...`，需后端 D 提供数据）；②节点数据结构映射（label/层 L0–L4/节点 id）；③SVG 类名与注入样式协调；④报告"仅显示 L0-L4"提示文案；⑤不引入旧 `internalApiClient` |
| 建议在 V2 的位置 | 新 `V2FE/src/graph.jsx`；用于 `graph` 页（主视图）、`recipes` 详情图谱面板、`files` 工艺图谱 |

#### C-11 工艺列表/详情外壳（`ProcessLibrary`）
| 项 | 内容 |
|---|---|
| 旧项目精确路径 | `D:/work/cooking-code/CulinaryMaster/src/pages/Admin/ProcessLibrary/index.tsx`（261 行） |
| 组件名 | `StandardProcessLibrary as ProcessLibrary`（含列表视图、详情视图、`ProcessGraphCard`、版本管理卡） |
| 函数或类 | 函数组件 |
| 主要行号 | 文件级 L1–L261 `[S]`（列表/详情/子组件） |
| Props 与输入 | 无（页面组件，内部读 `processStore`、路由 props 或状态） |
| 依赖组件 | `DynamicProcessGraph`、`MideaWorkflowViewer`、`ProcessFileViewer` 类似块、UI 原语、`processStore`（localStorage） |
| 依赖样式 | `styles.css` + `admin-redesign.css`（`.process-library-*`、`.process-detail-*`、`.admin-stats-panel`） |
| 是否依赖 localStorage | **是**（`processStore`：load/save/updateProcessStatus/版本） |
| 是否依赖旧 API | `getGraphDishes/expandGraphNode`（间接） |
| 能否直接迁移 | **不能整搬（B/C）**：布局外壳（工具条/表格列/详情 meta/动作区/版本卡）可借鉴；store 与状态流转必须替换 |
| 需适配内容 | 数据改 V2 `/api/recipes/{id}/process`、`GET /api/assets`；状态动作需后端 D；删除改为真实删除/归档接口；图谱区块替换为 C-10 适配版；移除 `ProcessGraph` 静态 mock（E） |
| 建议在 V2 的位置 | `V2FE/src/main.jsx` 的 `files` 页（或拆出 `V2FE/src/files.jsx`） |

#### C-12 工作流与步骤辅助组件
| 项 | 内容 |
|---|---|
| 旧项目精确路径 | `OLD/src/components/Processing/ProgressIndicator.tsx`、`WorkflowNavigation.tsx`、`VideoPlayer.tsx`；`OLD/src/components/UI.tsx` 的 `WorkflowNav`；`OLD/src/pages/ProcessExecutionV2.tsx` 的步骤表/日志卡 |
| 组件名 | `ProgressIndicator`、`WorkflowNavigation`、`VideoPlayer`、步骤表/日志卡（页面内） |
| 函数或类 | 函数组件 |
| 主要行号 | 各文件约 `L1–L80`；`ProcessExecutionV2.tsx` L1–L244 `[S]`；`WorkflowNav` 在 `UI.tsx` `[S?]` |
| Props 与输入 | ProgressIndicator: stage/progress；WorkflowNavigation: steps/currentIndex/onNext；VideoPlayer: src/expanded；步骤表: steps/currentStep |
| 依赖组件 | React、`lucide-react` |
| 依赖样式 | `styles.css` `.progress-indicator/.business-workflow/.video-player/.dispatch-steps-card`、`execution.css`（39 行）、`user-redesign.css` |
| 是否依赖 localStorage | 否 |
| 是否依赖旧 API | 否 |
| 能否直接迁移 | **能/部分（A/C）**：ProgressIndicator、WorkflowNavigation、步骤表/日志卡可移植；`VideoPlayer` 受"无视频资产"限制 |
| 需适配内容 | `WorkflowNavigation` 4 步映射到 V2 `workflow-nav`（已有）；`ProgressIndicator` 接 V2 `runJob` 的 `progress`；步骤表/日志卡数据改后端任务（D）；`VideoPlayer` 仅在视频资产立项后启用 |
| 建议在 V2 的位置 | `V2FE/src/components.jsx`（进度/步骤表/日志卡），`main.jsx` 各页复用 |

#### C-13 首页视觉组件
| 项 | 内容 |
|---|---|
| 旧项目精确路径 | `OLD/src/components/Home/HeroSection.tsx`、`NumberCard.tsx`、`ResourceGrid.tsx`、`StatusStrip.tsx`、`TaskLogCard.tsx`、`SectionHeading.tsx`；`OLD/src/pages/Home/index.tsx`、`useHomeData.ts`；样式 `OLD/src/styles/home-redesign.css` |
| 组件名 | 上述 Home 子组件 |
| 函数或类 | 函数组件；`useHomeData` 自定义 hook |
| 主要行号 | 各组件约 `L1–L120` `[S?]`；`useHomeData.ts` 约 `L1–L180` `[S?]` |
| Props 与输入 | ResourceGrid: `resources[{label,value,hint,tone}]`；StatusStrip: `items[{label,status,detail}]`；TaskLogCard: `tasks[]`；HeroSection: `onStart/onNavigate/services` |
| 依赖组件 | `lucide-react`、`UI.tsx`（Card/Badge/Button）、`localServices`（服务启动按钮） |
| 依赖样式 | `home-redesign.css`（`.home-hero-v2/.home-number-card/.home-resource-grid/.home-status-strip/.home-task-log` 等）+ `styles.css` 变量 |
| 是否依赖 localStorage | **是**（`useHomeData` 的 `loadRecipes/loadVideos/loadDevices/loadProcesses/useExecutionTasks`） |
| 是否依赖旧 API | `/__local-services/status|start`（dev 插件） |
| 能否直接迁移 | **视觉能（B），逻辑不能**：CSS 变量/类可移植，hook 与卡片数据必须改 V2 API |
| 需适配内容 | 数据源改 `/api/health`、`/api/recipes`、`/api/devices`、`/api/config/status` 与任务接口（D）；移除 `getLocalServices/startLocalServices`；`TaskLogCard` 依赖任务历史接口（D）；V2 已有 `home-hero/portal-grid/stat-grid`，建议将旧版视觉规格（字号/字距/圆角/网格列宽/响应式断点）对齐进 `style.css`，并将统计卡从 4 扩为 6（缺的接口先标注"未接入"） |
| 建议在 V2 的位置 | `V2FE/src/main.jsx` home 段 + `V2FE/src/style.css` `.home-shell` 段 |

#### C-14 主题变量与三区 CSS
| 项 | 内容 |
|---|---|
| 旧项目精确路径 | `OLD/src/styles/unified.css`；`OLD/src/styles/home-redesign.css`；`OLD/src/styles/user-redesign.css`；`OLD/src/styles/admin-redesign.css`；`OLD/src/styles/execution.css`（39 行）；`OLD/src/styles/external-graph.css`（144 行）；`OLD/src/styles/midea-workflow.css`（11 行）；`OLD/src/styles.css`（127KB） |
| 组件名 | 样式资源（非组件） |
| 函数或类 | CSS 变量与类选择器 |
| 主要行号 | `unified.css` `:root` 与 `.main-content`/`.business-workflow` 段 `[S]`；`home-redesign.css`/`user-redesign.css`/`admin-redesign.css` 变量与作用域段 `[S?]`；`styles.css` 头部 `:root`/`body` 段已读，其余仅 grep `[S?]` |
| Props 与输入 | `:root` 变量：`--navy/--blue/--line/--muted/--soft/--green/--orange/--red/--shadow/--radius`；用户端 `--ua-primary:#d85a30`；管理端 `--primary:#2563eb`/浅蓝底；首页 `#faf8f4/#d85a30/#292524/#faece7/#eaf3de` |
| 依赖组件 | 无（被各组件类名引用） |
| 依赖样式 | 自包含；`styles.css` 第 1 行 `@import` Google Fonts（外链，不迁移）；`body{min-width:1100px}`（不迁移） |
| 是否依赖 localStorage | 否 |
| 是否依赖旧 API | 否 |
| 能否直接迁移 | **部分（B）**：变量值与组件级规则可抽取；整文件不可直接引入（全局 `body`、`@import`、优先级冲突） |
| 需适配内容 | ①仅抽取组件相关类到 V2 `style.css` 或新 `theme.css`；②前缀隔离（如 `.ua-*`/`.adm-*`）或作用域 `.user-workspace`/`.admin-workspace`；③V2 已有 `--primary` 等变量，避免重名覆盖；④移除 Google Fonts 外链；⑤`graph.css` 类样式（`layered-graph`、`edge`、`graph-node` 等）需与 C-05/C-10 配套；⑥`external-graph.css` 针对外部图谱面板，结合需求决定是否抽取 |
| 建议在 V2 的位置 | `V2FE/src/style.css`（分区追加）或 `V2FE/src/styles/{graph,process,home}.css` 由 `main.jsx` 引入 |

### 12.2 兼容性分析：旧 React+TS ↔ V2 React+JS `[S]`

| 维度 | 分析 | 结论 |
|---|---|---|
| JSX/TSX 语法 | V2 使用 `@vitejs/plugin-react`（esbuild 转换）。旧 TSX 去掉类型标注（`interface`/`type`/`as`/泛型 `useState<T>`/props 类型）即为合法 JSX；旧文件无装饰器、无 `enum` 运行时用法。 | 逐组件 JSX 化，成本低，**不因后缀不同建议整体重写** |
| 组件形态 | 旧组件全部函数组件（除 `ErrorBoundary` 为类组件）；hooks：`useState/useRef/useEffect/useMemo/useCallback`，V2 React 18 完全兼容。 | 直接兼容 |
| 图标 | 旧依赖 `lucide-react`；V2 无此依赖，用手写 `Icon`（`V2FE/src/components.jsx` `paths` 字典，约 13 个 path：home/book/chat/process/graph/device/settings/arrow/back/refresh/chef/plus/check/folder `[S]`）。 | 方案一：V2 `Icon` 补 path；方案二：经 GPT 批准在 `V2FE/package.json` 增加 `lucide-react`（单一纯前端依赖）。推荐方案一优先，图标多的组件（GraphViewer 工具条等 5–8 个图标）按需补 path 或局部内联 SVG |
| 样式 | 旧 `styles.css` 187KB 全局规则可能与 V2 `style.css` 冲突（`*`、`body`、变量名 `--primary` 等）。 | 只抽取所需规则；作用域隔离/前缀；不整文件引入 |
| 路由/导航 | 旧用 props 回调 `onNavigate(page)` + `areaNav.ts`；V2 用 hash `go(target)` + `pages` 键。 | 布局组件与页面壳不整搬；Go 回调映射到 V2 `go` |
| 数据层 | 旧组件中 `GraphViewer`/`ProcessFileViewer`/`MideaWorkflowViewer`/`ResultComparison`/`RecipeDisplay`/`UI`/`ConfirmDialog`/`Breadcrumb` 均**不依赖 localStorage/旧 API**（纯受控），可直接移植；`DynamicProcessGraph`/`RecipeGraphPanel`/页面组件/`useHomeData` 依赖旧 API 或 localStorage。 | 优先移植纯受控组件；容器/页面级按 V2 API 重写数据逻辑 |
| 构建/校验 | `V2FE/check-interface.mjs` SSR 校验 10 个 `pageNames` + `#reviews` + 组件中文断言 + `presentation` 断言。新增/改名页面时需同步更新该脚本。 | 每个前端任务把 `node check-interface.mjs` 通过列入验收 |

---

## 13. 需要适配的旧版组件（不能直接搬的清单）

| 旧组件/资源 | 路径 | 为什么不能直接搬 | 适配方案 | 分类 |
|---|---|---|---|---|
| `DynamicProcessGraph` 及其数据链路 | `OLD/src/pages/Admin/ProcessLibrary/index.tsx`（组件）+ `OLD/src/services/cookingProcessApi.ts` + `graphDisplay.ts` | 依赖旧 `/api/graph/dishes`、`/api/graph/expand/{id}`、旧 `internalApiClient` 与 Neo4j 返回形状 | 抽出布局/展开/合并纯函数 + SVG 渲染；新增 V2 API 客户端函数；后端补图数据/expand 接口（D） | C/D |
| `RecipeGraphPanel` | `OLD/src/pages/Admin/RecipeLibrary/index.tsx`（内嵌）+ `injectSvgStyles` 逻辑 | 依赖 `getLayeredGraphSvg`（8003 `/api/graph/layered*`）与 V2 不存在 SVG 样式注入目标 | 样式注入逻辑并入 `GraphViewer`（C-05）；数据改 V2（本地投影 → 前端 SVG 或后端 SVG） | C/D |
| `RecipeEntryPanel` 批量导入/编辑器 | `OLD/src/components/RecipeEntryPanel.tsx`（149 行）+ `services/recipeFileImport.ts`（173 行） | 写 `recipeStore`（localStorage）与 `saveRecipes`；导入结构为简单 JSON/TXT，缺四层/job/审核语义 | **不复用逻辑**；V2 `RecipeImportPanel` + `RecipeEditorModal` 已更强（F）；仅保留旧解析别名清单作为 V2 导入解析增强参考（可选，后端/前端解析器） | F/B |
| `ProcessLibrary` 页面（列表/版本/状态） | `OLD/src/pages/Admin/ProcessLibrary/index.tsx` | 读写 `processStore`（localStorage）；状态机本地；静态 mock 图谱 `ProcessGraph` | 列表/详情布局与样式重写为 V2 数据版（B）；状态机与版本切换等后端（D）；静态图谱删除（E） | B/C/D/E |
| `DeviceLibrary` 页面 | `OLD/src/pages/Admin/DeviceLibrary/index.tsx` | `deviceStore`（localStorage）+ 模拟运行状态/温度 `getDeviceTelemetry` | V2 `devices` 用 `/api/devices`；编辑 Modal 用 C-01 组件 + 后端 CRUD（D）；模拟遥测删除（E） | B/C/D/E |
| `ProcessExecutionV2` 页面（任务工作台） | `OLD/src/pages/ProcessExecutionV2.tsx`（244 行）+ `services/executionTaskStore.ts` | 任务状态机/3s 推进/日志/历史全部在 localStorage；4 阶段 850ms 生成进度模拟；`simulationEventBus` 副作用 | 保留 UI 结构（总览/步骤表/详情/日志/历史布局）重写为 V2 数据；后端任务 API（D）；禁用模拟推进（E） | C/D/E |
| `VideoToRecipe` + `Replication`（PagesPipeline） | `OLD/src/pages/User/VideoToRecipe/index.tsx`、`PagesPipeline.tsx:86-321` | 案例来自 mock、视频/细化结果本地、`/api/r2c` 旧 5001 代理、`_refine_report` 结构 | 案例改 V2 菜谱；视频资产需后端（D）；精细化用 V2 `/api/recipes/{id}/refined` + job；对比组件 C-09；视频解析不恢复（E） | C/D/E |
| `CookingQA` 页面 | `OLD/src/pages/CookingQA.tsx` | 本地规则 `mock/pipeline.ts`、650ms 打字延迟 | 功能不迁移（V2 `agent` 真实 LLM/工具更好，F）；仅移植侧栏卡布局与快捷问题模式（B） | B/F |
| `Admin/RecipeLibrary` 页面壳 | `OLD/src/pages/Admin/RecipeLibrary/index.tsx` | 读 `recipeStore`（localStorage）；封面/统计/卡片逻辑本地 | V2 `recipes.jsx` 已覆盖并增强（F）；补统计卡/卡片摘要/图谱面板（B/C/D） | B/C/F |
| 首页 `useHomeData` hook | `OLD/src/pages/Home/useHomeData.ts` | 全部 localStorage `load*` + dev 插件服务状态 | 重写为 V2 API 聚合（C/D），保留卡片视觉（B） | B/C/D |
| `Layout` 三件套 + `areaNav` | `OLD/src/components/Layout/*`、`OLD/src/navigation/*` | 旧 `PageKey`、guardNavigation、三区 state 与 V2 hash `go` 架构不同 | 不整搬；只吸收视觉规格与可点击面包屑/服务状态展示（B） | B |
| 全局 CSS `styles.css`/`unified.css` | `OLD/src/styles/*.css` | `@import` 外链、`body` 全局、`*` 重置、变量同名、体积大 | 按组件抽取规则到 V2 `style.css` 或新 css 文件；变量改名隔离（B） | B |

---

## 14. V2 新增功能保护清单（F 类，任何恢复方案必须不丢失）

| 编号 | 能力 | 实现位置 | 保护要求（不可回退/删除） | 验证方式 |
|---|---|---|---|---|
| F-01 | 菜谱四层资产（raw/refined/canonical/process）查看 + 缺失层诚实提示 | `V2FE/src/recipes.jsx` `RecipeDetail`/`LayerDocument`；`API:346`；`RecipeService.detail` | 保留四层 tab、缺失提示、`editable` 语义；恢复的图谱/对比只能作为**增补区块** | `node check-interface.mjs`；手工切四层 |
| F-02 | 服务端 6 维筛选（q/category/tag/asset_state/freshness/include_deleted） | `RecipeLibrary` filter-bar；`API:189`；`list_recipes` | 保留筛选语义与防抖；不得退回 localStorage 过滤 | 切筛选观察请求参数与结果 |
| F-03 | 逻辑删除/恢复菜谱 | `POST /api/recipes/{id}/soft-delete|restore`（`API:225,231`）；`recipes.jsx` | 保留真实 API 调用；可用 `ConfirmDialog` 替换 confirm 但不改变语义 | 删除→列表消失→include_deleted 可见→恢复 |
| F-04 | 四层编辑（原始/细化，structured_json/text/markdown）走 job | `API:211,219`；`RecipeEditorModal` | 保留三种输入格式、可编辑判断、job 进度与 Outcome | 编辑提交→job 事件→详情刷新 |
| F-05 | 批量导入 `.json/.txt/.md` 逐文件 job + Outcome | `RecipeImportPanel`；`API:391` | 保留 `accept=".json,.txt,.md"`、多文件、逐文件状态（HIT/MISS/pending_review/duplicate_conflict/failed）与中文提示 | 导入样例文件观察状态行 |
| F-06 | 人工审核完整状态机与动作（保存/批准并继续/拒绝/恢复重试/历史快照） | `V2FE/src/reviews.jsx`；`API:236-266`；`ReviewService` | 保留 4 个动作、last_error、issues、结构化审核内容可编辑、审核历史 | 审核队列逐动作验证（以现有后端能力为准） |
| F-07 | 元数据 PATCH（分类/管理标签）+ 编译器标签只读 | `PATCH /api/recipes/{id}`（`API:204`）；`RecipeDetail` | 保留 | 修改后刷新校验 |
| F-08 | 资产版本/历史记录与下载 | `GET /api/recipes/{id}/assets`（`API:291`）；`assets/artifact` 下载；`files` 版本表 | 保留版本列表与下载；工艺版本切换（D）另增不替换 | 打开详情历史/文件页版本表 |
| F-09 | SSE job 进度与超时/取消语义 | `V2FE/src/api.js runJob`；`API:391-423` | 保留 `runJob` 统一入口、660s 超时、abort；新功能也走 `runJob`，不并行走另一套 job 机制 | 进程内状态可见、构建 `npm run build` |
| F-10 | 中文映射与告警/调用文本解析 | `V2FE/src/presentation.js`（`warningText` 7 类、`callText`、`toolNames`、`requestError`） | 保留并作为统一中文化入口；新增展示复用，不复制第二套文本映射 | `check-interface.mjs` presentation 断言 |
| F-11 | 真实边界诚实标注（设备未连接、指令未下发、`dispatched:false`、llm mode） | `main.jsx` execution/devices/settings/agent 段；`API:301,109,115` | 不得在任何页面显示伪造的"已连接/运行中/已下发"；模拟内容一律不恢复 | 源码审查 + 页面文案检查 |
| F-12 | 11 个页面入口（含 `reviews`、`files`、`settings`）与用户/管理分区 | `main.jsx` `pages`/`userPages`/`adminPages`；`style.css` | 保留全部页面键与分区语义；新增页面/区块不删除现有键 | `check-interface.mjs` |
| F-13 | 前端自检脚本 `check-interface.mjs` | `V2FE/check-interface.mjs`（73 行） | 每次改前端后必须通过；新增页面/组件断言同步追加（`pageNames` 等） | `node check-interface.mjs` 退出码 0 |
| F-14 | 工作流导航（用户端 4 步）与上下文条（recipePicker） | `main.jsx` `workflow-nav`/`context-bar` | 保留导航；新增恢复页面接入同一导航语义 | 逐页点击切换 |
| F-15 | 页面可构建（Vite build）与无新增重型依赖原则 | `V2FE/package.json` | 除 GPT 批准（如 lucide-react）外不改依赖清单；不引入 CDN | `npm run build` 成功 |

---

## 15. 三种前端恢复方案比较

> 三方案定义（按用户给定）：
> **A**：保留 V2 结构逐步恢复（V2 代码为主体，逐页补旧版展示与交互）。
> **B**：以旧版 `CulinaryMaster` 为主体替换数据层/API 再整合新功能。
> **C**：复用旧版成熟页面框架、布局、样式和关键组件，保留 V2 业务服务与新功能选择性整合（V2 工程与 API 服务不变，前端按区域移植旧版组件/样式/布局，仅对有真实后端支撑的能力恢复，缺后端的进待恢复清单）。

### 15.1 对比表

| 维度 | A：V2 主体逐步恢复 | B：旧版主体替换数据层 | C：复用旧版框架/样式/组件 + 保留 V2 服务与新功能 |
|---|---|---|---|
| 可复用旧版代码规模 | 中：逐页挑组件（约 10–14 个组件 + 部分 CSS） | **大**：整站页面/布局/样式（约 40+ tsx + 4 个 css，但需全部改数据层） | 大：组件与样式复用度接近 B，但只移植高价值组件而非整站 |
| 修改成本 | 中低（每次改 1 页） | **高**：全部旧组件去 TS、`recipeStore/processStore/deviceStore/executionTaskStore/videoStore` 全部重写为 API；旧页面与 mock 字段 vs V2 `layers/job/reviews` 数据模型不匹配，逐页重接；`check-interface`/Phase1 页面需并入旧架构或被弃 | 中：组件层移植（去 TS/图标/样式抽取）+ 数据层保留 V2；布局复用只针对低风险区域 |
| 业务恢复程度 | 中：仅恢复真实后端已有能力的展示；图谱/工艺/执行仍薄弱 | 表面高（页面全），实际受 V2 后端限制：8003 专属接口（layered/dishes/expand/WS/知识导出）V2 没有 → 旧页面大块接口不可用，需造假/模拟或再次开发 | **高**：真实能力（四层/筛选/审核/导入/执行产物）全保留 + 旧版展示能力（SVG 查看器/工艺查看器/midea 参数卡/对比/首页视觉）恢复 |
| 视觉恢复程度 | 中：保留 V2 现有视觉（home 已接近旧版） | 高：原样旧视觉（但被 V2 新页面破坏一致性） | **高**：以旧版成熟视觉为主，V2 Phase 1 页面按同一视觉语言补样式（filter-bar/layer-tabs 等已存在） |
| V2 成果保护（F 类 15 项） | 高：不动 V2 服务与导航 | **低/风险高**：旧架构无 `reviews`/四层/软删/审核状态机概念，需重做页面；`check-interface` 的 10 页键/组件断言要废弃或重写；易丢 F-01..F-13 | **高**：V2 服务/API/Phase 1 页面保留，新增组件在 V2 工程内 |
| 技术兼容性 | 高（不动架构） | 中：需统一 `@tanstack/router`（旧无路由）或 hash；TS/JS 混用；lucide 需引入；CSS 全局冲突；localStorage hook 全拆 | 中高：纯受控组件最容易（GraphViewer/ProcessFileViewer/MideaWorkflowViewer/RecipeDisplay/UI 原语），容器组件需数据适配；hash 导航与旧 props 导航需转接层 |
| 维护成本 | 低（架构单一） | **高**：两套数据语义（旧存储 vs 新后端）共存，若为快速恢复引入 localStorage 会与 V2 真实资产冲突，违反架构保护原则 | 低中：前端仍是 V2 工程；移植的组件加注释/测试校验 |
| 实施风险 | 低，但交付可能"只改样式不补核心缺口"（图谱/工艺/执行展示仍旧） | **高**：违反"不恢复 localStorage 数据源/不恢复模拟"红线风险大；易破坏 Phase 1；无法在后端缺接口时保持页面可用 | 低中：需明确组件改造边界（去 TS、图标、CSS 隔离、数据 props 适配）；需要按任务小步可验收 |
| 与"V2 后端缺能力"的关系 | 无解（A 本身不改变后端） | 无解或诱发恢复模拟 | 明确分层：前端任务只做已有真实后端；缺接口单列 D 类待恢复（含接口契约建议），不阻塞前端展示既有数据 |

### 15.2 结论

- **B 不推荐**：会破坏 Phase 1 新增的真实资产/审核/四层能力，且旧版大量依赖 localStorage 与旧 8003 接口（graph layered/dishes/expand、WS、知识导出、视频/工艺状态），在 V2 后端上要么不可用要么必须恢复模拟/本地存储，直接违反架构保护 12 条。旧 React+TS 到 V2 React+JS 的兼容性并不要求整体重写，**没有理由以旧项目为工程主体**。
- **A 可作保底**：安全但仅能小幅改善展示，图谱/工艺/执行中心等核心体验差距无法弥补（这些需要移植旧组件与后端补齐）。
- **C 推荐**：与用户目标"不仅恢复业务功能，还要恢复旧版成熟的功能显示方式、页面组织结构和操作体验，并融合 V2 新增真实业务能力"最吻合；在 V2 工程内移植旧版**高价值受控组件**（GraphViewer、ProcessFileViewer、MideaWorkflowViewer、RecipeDisplay、ResultComparison、UI 原语/Modal/ConfirmDialog/Breadcrumb/ProgressIndicator），保留 V2 服务、导航与 Phase 1 页面（F 类），并按"前端已有接口可做 → 后端 D 类待恢复"分层实施。
- **最终决策权在 GPT**：本报告给出推荐（C），建议 GPT 审阅后确定并下达正式开发指令。

---

## 16. 推荐技术路线（方案 C 的落地形态）

### 16.1 总原则

1. **工程主体仍是 `V2FE`**：不新增第二套前端工程，不引入旧 vite config/旧插件/旧 `localStorage` store；不恢复 5002/5003/5001 旧服务链路（V2 全部经 8003 `/api`）。
2. **高价值"受控展示组件"直接移植（A）**：无 localStorage、无旧 API 依赖的组件优先：`GraphViewer`、`ProcessFileViewer`、`MideaWorkflowViewer`、`RecipeDisplay`、`ResultComparison`、`UI.tsx` 原语（Modal/Button/Badge/StatCard/SearchBox/EmptyState/Progress）、`ConfirmDialog`、`Breadcrumb`、`ProgressIndicator`、步骤表/日志卡、`home-redesign.css` 视觉规格。
3. **容器/页面级"布局与交互"重实现（B/C）**：在 `V2FE/src/main.jsx` 相关页段内接入移植组件，数据来自现有真实 API；需要新数据字段时走 **D 类后端任务**，不在前端造假。
4. **数据真实性红线**：任何"运行中/已识别/置信度/在线/温度/已下发"都必须有真实后端来源；旧版模拟（视频识别置信度、设备遥测/运行状态、执行 3s 推进、`simulationEventBus`、Static mock 图谱）**一律不恢复**，并在页面上继续显示"未开放/参考数据/未连接"类诚实文案。
5. **V2 Phase 1 页面与 `check-interface.mjs` 保护**：`recipes.jsx`/`reviews.jsx` 整体保留；扩展而非重写；每次变更更新并运行 `check-interface.mjs`。
6. **分阶段、可验收**：
   - **Stage 1（只依赖现有 V2 API，可立即开发）**：组件移植 + 图谱查看器（基于 `GET /api/recipes/{id}/graph`）+ 工艺查看器（基于 `/process` artifact）+ 执行产物增强 + 详情图谱区 + ConfirmDialog 替换 + 首页/视觉微调。
   - **Stage 2（小后端增量，需 GPT 批准）**：图谱数据增强（分层/expand/SVG）、工艺 artifact 结构确认补齐（midea workflowSteps/commands 若缺）、refined 对比报告（若缺）、列表摘要/封面字段、图/工艺接口。
   - **Stage 3（较大后端能力）**：执行任务模型、设备 CRUD、工艺版本/发布归档、视频资产、知识导出/Cypher、Agent 动态表单/流式。
   - **Stage 4（产品决策）**：视频转菜谱页面是否恢复（依赖视频资产+解析能力，解析可诚实标注"未开放"先只做视频上传/展示/管理）。

### 16.2 路线图（建议由 GPT 定稿）

```
Stage 1 前端移植（不改后端）
  T1 组件基线（UI/ConfirmDialog/Breadcrumb/Modal 强化/Icon 补全）
  T2 GraphViewer + 新 graph.jsx （基于 GET /api/recipes/{id}/graph）
  T3 recipes 详情：图谱区块 + RecipeDisplay 视觉 + 历史/审核入口保真
  T4 process.jsx：ProcessFileViewer + MideaWorkflowViewer + process/files 展示
  T5 execution 增强：步骤表/原文/核对勾选/下载
  T6 compile/结果：四层步骤结构展示（8003 renderAutoFinal 同构）
  T7 check-interface.mjs 更新 + 构建验证
        │
Stage 2 后端小增量（待 GPT 批准）
  DB-1 图谱：分层字段/expand/SVG 或分层数据
  DB-2 工艺 artifact：workflowSteps/robot 字段确认
  DB-3 refined diff/报告、列表摘要字段、封面
        │
Stage 3 后端能力（待 GPT 批准）
  DB-4 执行任务模型 & 日志/历史/取消
  DB-5 设备 CRUD
  DB-6 工艺版本发布/归档
  DB-7 视频资产上传/存储
  DB-8 知识导出 / 受限图谱查询
  DB-9 Agent 动态表单/流式
        │
Stage 4 产品决策
  T-Video 视频转菜谱页（视频资产就绪后；解析能力未开放前诚实标注）
```

---

## 17. V2 前端具体修改文件清单

| 文件（V2） | 动作 | 内容 | 依赖接口（现状） | 对应任务 |
|---|---|---|---|---|
| `frontend/src/components.jsx` | 修改 | 扩展：`Modal`、`Button`、`StatCard`、`SearchBox`、`Progress`、`ConfirmDialog`、`Breadcrumb`、`ProgressIndicator`、步骤表/日志卡；`Icon` 补 path（或经批准引入 lucide-react）；保留现有 `Ingredients`/`ProcessTree`/`ExecutionResult`/`GraphResult`/`ToolResult`/`AgentResult` | 无 | T1, T5 |
| `frontend/src/graph.jsx` | **新增** | `GraphViewer`（移植）、`LayerGraph`（投影数据 → SVG 分层布局）、`GraphPanel`（含生成/刷新、空态降级、下载、全屏） | `GET /api/recipes/{id}/graph`（现有）、`POST /api/recipes/{id}/graph/project`（现有，补按钮触发） | T2, T3 |
| `frontend/src/process.jsx` | **新增** | `ProcessFileViewer`（移植）、`MideaWorkflowViewer`（移植）、`ProcessDetailPanel`（元信息/警告/步骤/原文/下载/设备分支） | `GET /api/recipes/{id}/process`、`POST /api/recipes/{id}/process`、`/api/assets/...`、`GET /api/devices` | T4 |
| `frontend/src/recipe-diff.jsx` | 新增（可选） | `RefineComparison`（移植 `ResultComparison`：raw vs refined 差异/补全高亮），无 diff 数据时降级为并列展示并标注"按层内容对照" | 依赖 refined 层数据（现有）；完整报告需 DB-3 | T3（降级版） |
| `frontend/src/main.jsx` | 修改 | 接入 `graph.jsx`/`process.jsx` 到 `graph`/`process`/`files`/`execution` 页；首页资源卡扩容与文案；`recipes` 详情插入图谱区块（通过 `recipes.jsx`）；`compile` 结果四层步骤结构；页面状态与导航保持 | 现有全部 `/api/*` | T2,T3,T4,T5,T6 |
| `frontend/src/recipes.jsx` | 修改（增量） | 保留全部 Phase 1 能力；`window.confirm` → `ConfirmDialog`；详情增加图谱区块/（可选）对比组件；卡片摘要（若后端返回）；`RecipeLibrary` 工具条保留 6 字段 | `GET /api/recipes/...`、`PATCH`、`POST raw/refined`、soft-delete/restore、assets | T1, T3 |
| `frontend/src/reviews.jsx` | 修改（极小） | 不改状态机与动作；仅统一 `ConfirmDialog`/样式 | 现有 reviews API | 可选 |
| `frontend/src/style.css` | 修改 | 追加从旧 `home-redesign.css`/`user-redesign.css`/`admin-redesign.css`/`midea-workflow.css`/`styles.css` 抽取的组件级样式（作用域隔离：`.graph-viewer*`、`.process-file-viewer*`、`.midea-*`、`.refine-diff*`、`.confirm-*`、`.modal-*` 等）；不引入外链字体/全局 body 覆盖 | 无 | T1–T5 |
| `frontend/src/presentation.js` | 修改（增量） | 新增工艺/标注相关中文映射（如 executor、requires_confirmation、mode、device 类型）；保持现有 `warningText`/`callText`/`requestError` 行为不变（单测断言保护） | `GET /api/devices` | T4/T5 |
| `frontend/src/api.js` | 不修改（除新增非必要） | 继续用 `api()`/`runJob()`；如需图谱/资产小工具函数在 `graph.jsx`/`process.jsx` 内用 `api()` 包装 | — | — |
| `frontend/check-interface.mjs` | 修改 | 同步新增页面组件断言（GraphViewer 渲染、ProcessFileViewer、MideaWorkflowViewer、RefineComparison、ConfirmDialog、四层步骤结构）；保留原 `pageNames` 与组件断言（不删） | 无 | T7 |
| `frontend/package.json` | 默认不改 | 仅在 GPT 批准时增加 `lucide-react`（否则用 `Icon` 扩展） | — | T1（决策点） |
| `docs/audit/frontend-reference/` | 可选创建 | 若 GPT 要求截图对照：本机可运行 V2 8003 + Vite 后录制页面截图（旧版需另启旧环境，未做）；本轮未创建 | — | — |

**明确不改的 V2 文件**：`frontend/src/reviews.jsx` 的审核状态机（仅组件替换可选）、`V2FE/src/main.jsx` 的导航键集合与 `userPages/adminPages` 分区（新增页面键需同步 `check-interface.mjs`，非必要不加）、V2 后端既有路由签名。
**明确不改的旧项目**：`OLD/` 与 `STATIC/` 全部只读。

---

## 18. Codex 可直接执行的开发任务

> 说明：
> - **Stage 1（T1–T7）只依赖现有 V2 API**，可在 GPT 批准路线后直接实施；每任务独立可验收，建议顺序执行。
> - **Stage 2/3（DB-1..DB-9）为后端新增/扩展能力**，需 GPT 逐项批准后另行实施；本报告不授权实施。
> - 每个任务表头按用户要求 `| 项目 | 内容 |`。
> - 通用约束：不改 `OLD/` 与 `STATIC/`；不新增/恢复 localStorage 业务数据源；不恢复 5001/5002/5003 旧服务；不引入 CDN；不伪造设备/任务/识别状态；每次完成后运行 `cd frontend && node check-interface.mjs && npm run build`（Windows 下同样命令）。

### Task T1：前端通用组件基线（Modal / ConfirmDialog / Breadcrumb / Button / Progress）

| 项目 | 内容 |
|---|---|
| 修改目标 | V2 前端具备可复用的通用弹窗/确认/面包屑/按钮/进度原语，替换 `recipes.jsx` 的原生 `window.confirm` |
| 旧版参考文件 | `OLD/src/components/ConfirmDialog.tsx`、`OLD/src/components/UI.tsx`（`Modal`/`Button`/`Progress`/`Badge`）、`OLD/src/components/Breadcrumb.tsx`、`OLD/src/components/Processing/ProgressIndicator.tsx` |
| V2 修改文件 | `frontend/src/components.jsx`、`frontend/src/recipes.jsx`、`frontend/src/style.css`、`frontend/check-interface.mjs`（依赖决策：`frontend/package.json` 仅在 GPT 批准时加 `lucide-react`，否则用 V2 `Icon` 补 path） |
| 复用方式 | **适配移植（A）**：去 TypeScript 类型，图标改 V2 `Icon`（补充 `alert`/`x`/`chevronRight`/`check` 等 path）；类名加统一前缀避免与旧 CSS 冲突 |
| 具体修改内容 | 1) `Modal({ open, title, children, footer, onClose })`：backdrop 点击关闭、`role="dialog"`、`aria-modal`、Esc 关闭、`onClose` 只触发一次、打开时锁 body 滚动（关闭恢复）。2) `ConfirmDialog({ open, title, message, confirmText='确认', cancelText='取消', variant='danger'|'warning'|'info', busy, onConfirm, onCancel })`：`role="alertdialog"`；`busy` 时禁用按钮；危险变体主按钮红色。3) `Breadcrumb({ items:[{label,onClick?}] })`：末项不可点。4) `Button` 支持 `variant: primary|secondary|ghost|danger`、`icon`、`loading`。5) `recipes.jsx` 两处 `window.confirm`（软删/恢复）改为 `ConfirmDialog`，保留原异步调用与错误提示（`Outcome`/错误显示，不吞错）。6) 在 `check-interface.mjs` 增加 `ConfirmDialog`/`Modal`/`Breadcrumb` 的中文 SSR 断言（如渲染"确认删除"等传入文案）。 |
| 数据接口 | 无新增；`POST /api/recipes/{id}/soft-delete|restore` 现有（`API:225,231`） |
| 验收条件 | `node check-interface.mjs` 退出 0 且新增断言通过；`npm run build` 成功；打开菜谱库点击"逻辑删除"出现自定义确认框，取消不发送请求、确认后发请求并刷新；Esc/backdrop 可关闭；控制台无错误；原有 Phase 1 行为无回归 |

### Task T2：图谱查看器 `GraphViewer` + `LayerGraph` 并接入 `graph` 页

| 项目 | 内容 |
|---|---|
| 修改目标 | `graph` 页从"计数表"升级为可视化图谱：可缩放、拖拽、全屏、下载 SVG；保留计数/分组/节点表作为辅助与降级 |
| 旧版参考文件 | `OLD/src/components/Processing/GraphViewer.tsx`（交互）；`OLD/src/pages/Admin/RecipeLibrary/index.tsx` 的 `RecipeGraphPanel`（SVG 样式注入 `.layered-graph/.edge/.graph-node/.dish-node/.tag-node/.phase-node/.abstract-node/.step-node/.state-node/.node-text`）；`OLD/src/pages/Admin/ProcessLibrary/index.tsx` 的 `DynamicProcessGraph`/`ProcessGraph`（L0–L4 分层布局、`<marker>` 箭头、图例） |
| V2 修改文件 | 新增 `frontend/src/graph.jsx`；修改 `frontend/src/main.jsx`（`graph` 页段）；修改 `frontend/src/style.css`；修改 `frontend/check-interface.mjs` |
| 复用方式 | **直接迁移交互 + 适配数据（A/B）+ 重新实现数据→SVG 布局（C）**：`GraphViewer` 作为纯受控组件迁移；`LayerGraph` 为 V2 新写 |
| 具体修改内容 | 1) 实施前先执行 `curl -s http://127.0.0.1:8003/api/recipes/{dish_菜谱id}/graph` 确认实际响应字段（nodes/relationships 的结构、label 值、是否含层级字段，记录到交付说明）。2) `GraphViewer({ svg, title, filename, emptyText })`：内嵌显示；缩放 ±10%（范围 0.5–2）显示百分比；放大查看按钮 → `createPortal(document.body)` lightbox：滚轮缩放 0.5–5（`addEventListener('wheel', h, {passive:false})`）、鼠标拖拽平移、复位、下载 SVG（`Blob('image/svg+xml')` + `<a download>`）、Esc 关闭、打开期间 `document.body.style.overflow='hidden'` 并关闭时还原；按钮带 `aria-label`。3) `LayerGraph({ graph, title })`：把 `nodes/relationships` 转 SVG：按 `layer` 字段或 label 映射 `LAYER_ORDER`（L0 菜品→L1 标签→L2 阶段→L3 抽象步骤→L4 具体步骤→状态；未识别 label 归"其他"列）纵向分层横排；节点矩形/圆角 + 文本截断 + `<title>` 悬浮全名；边用 `<path>` 曲线 + `<marker>` 箭头；图例显示各层颜色；节点过多时仅渲染前 N（如 80）并在图例标注"已截断，共 N 个节点"（不造假）。4) `graph` 页：Card 头增加"重新生成/更新图谱"按钮（调用 `POST /api/recipes/{id}/graph/project`，若响应为 job 则用 `runJob` 轮询/SSE，否则直接完成后重新 `GET /api/recipes/{id}/graph`；按钮 loading 防重入）；主体渲染 `LayerGraph`，外层包裹 `GraphViewer`（可全屏/下载）；保留 `GraphResult` 的分组卡与节点表，放进 `<details>` 折叠（标题"节点明细（N）"）；保留 `sync_status/stale` Badge；空数据/空节点显示中文空态不报错；接口错误用 `requestError`。5) `check-interface.mjs` 增加 GraphViewer/LayerGraph 中文渲染断言与下载按钮文案断言。 |
| 数据接口 | 现有：`GET /api/recipes/{id}/graph`（`API:322`）、`POST /api/recipes/{id}/graph/project`（`API:332`，按实际 schema 适配 body）；不新增后端；若实际响应缺少层级/结构字段，**不要在前端编造**，按 label 分组布局并将缺口写入交付说明作为 DB-1 输入 |
| 验收条件 | 选择有图谱数据的菜谱后出现 SVG 节点与连线；缩放百分比变化；全屏可打开、滚轮缩放、拖拽、复位、下载 SVG 文件可被浏览器打开、Esc 关闭；无数据菜谱显示空态；"重新生成"按钮请求成功并刷新；`check-interface.mjs`、`npm run build` 通过 |

### Task T3：菜谱详情图谱区块 + 结构化菜谱视图 + 精细化对照（降级版）

| 项目 | 内容 |
|---|---|
| 修改目标 | `recipes` 详情页增加图谱区块与精细化对照；结构化菜谱层拥有 `RecipeDisplay` 风格；**Phase 1 四层/版本/标签/审核/软删/导入能力保持不变** |
| 旧版参考文件 | `OLD/src/components/Processing/RecipeDisplay.tsx`、`ResultComparison.tsx`、`OLD/src/pages/Admin/RecipeLibrary/index.tsx`（详情 Hero/双列/`RecipeGraphPanel`/图谱放大 Modal） |
| V2 修改文件 | `frontend/src/recipes.jsx`、新增 `frontend/src/recipe-diff.jsx`、`frontend/src/style.css`、`frontend/check-interface.mjs` |
| 复用方式 | **适配移植（A/B）**：`RecipeDisplay` 布局样式移植；`ResultComparison` 样式与"删除线/保留标记"移植；图谱直接复用 T2 `GraphViewer`/`LayerGraph`；diff 数据不足时降级并明确标注 |
| 具体修改内容 | 1) `RecipeDetail`：在 `layer-tabs` 下方新增 `<details open>` 区块"菜谱知识图谱"：按 `recipeId` 调 `GET /api/recipes/{id}/graph` 缓存；有节点渲染 `LayerGraph`（T2 组件）、空则显示"该菜谱暂无图谱投影，可点击更新图谱"（按钮调 `POST .../graph/project`）；失败显示 `requestError`；不阻塞详情其他区域。2) `LayerDocument` 的 recipe 层改为 `RecipeDisplay` 视觉：菜名、分类 Badge、食材表（复用 `Ingredients`：名称/用量/类别）、步骤编号卡；null/字符串/process 分支保持现有行为与文案。3) `RefineComparison({ raw, refined })`（新文件 `recipe-diff.jsx`）：两列/行对照，对 refined 步骤相对 raw 的新增/修改标 "已细化"、未变标 "保留原步骤"、raw 中被替换文本以 `<del>` 展示；顶部 3 个指标（食材数、步骤数、细化步骤数）用真实计算值；若 `raw` 或 `refined` 缺失则不渲染并提示；页面上标注"按层内容对照"（不冒充服务端 refine 报告；若后端提供报告则另由 DB-3 接入）。4) `RecipeDetail` refined tab 内当 raw+refined 均存在时显示该对照（放在折叠或下方，不遮蔽 `LayerDocument` 原文）。5) 保留：`filter-bar` 6 字段、软删/恢复、`RecipeEditorModal`、`RecipeImportPanel`、`Outcome`、历史资产与版本记录、关联审核、下载四层——**不得删除或改语义**。6) `check-interface.mjs` 增加 `RefineComparison` 与图谱区块空态文案断言。 |
| 数据接口 | 现有：`GET /api/recipes/{id}`、`GET /api/recipes/{id}/graph`、`POST /api/recipes/{id}/graph/project`、`/api/recipes/{id}/assets`；不新增后端 |
| 验收条件 | 打开任一菜谱：图谱区块有数据时显示 SVG、无数据时显示提示；raw+refined 菜谱可看到对照（新增/保留/删除标记）且有"按层内容对照"说明；四层 tab 内容与缺失提示不变；软删/恢复、编辑、导入、审核入口回归通过；`check-interface.mjs`、`npm run build` 通过 |

### Task T4：工艺查看器（`ProcessFileViewer` / `MideaWorkflowViewer`）接入 `process`、`files` 页

| 项目 | 内容 |
|---|---|
| 修改目标 | 工艺结果从"`ProcessTree` 树"升级为设备分支查看器：robot 步骤卡 + 人工核对警告 + 命令原文 + 下载；steam_roast 微蒸烤工作流参数卡（step_id/action/executor/requires_confirmation/instruction/参数表）；保留工艺树作为概览 |
| 旧版参考文件 | `OLD/src/components/Processing/ProcessFileViewer.tsx`、`MideaWorkflowViewer.tsx`、`OLD/src/styles/midea-workflow.css`（11 行）、`OLD/src/pages/User/RecipeToProcess/index.tsx`（设备分支与下载）、`OLD/src/pages/Admin/ProcessLibrary/index.tsx`（详情 meta/步骤/设备执行文件 `<pre>`） |
| V2 修改文件 | 新增 `frontend/src/process.jsx`；修改 `frontend/src/main.jsx`（`process`/`files` 页段）；修改 `frontend/src/presentation.js`（补 executor/requires_confirmation/mode 等中文词，不改既有函数行为）；修改 `frontend/src/style.css`（抽取 `.process-file-viewer*`、`.midea-*` 等）；修改 `frontend/check-interface.mjs` |
| 复用方式 | **直接迁移组件（A）+ 数据适配（B）**：组件去 TS、图标用 `Icon`；props 按 V2 artifact 实际字段适配 |
| 具体修改内容 | 1) 实施前执行 `curl -s http://127.0.0.1:8003/api/recipes/{id}/process` 与 `curl -s http://127.0.0.1:8003/api/devices`（记录实际字段：设备 `type/device_type` 命名、artifact 内 `steps/steps/commands/warnings/workflowSteps` 实际键名）。2) `ProcessFileViewer({ title, steps, warnings, commandText, downloadSlot })`：标题行、步骤卡（序号 + 名称 + 动作列表）、人工核对警告列表（用 `warningText` 中文化，未知 code 保留原文）、命令原文 `<pre>` 折叠、下载按钮插槽；空值不渲染空块。3) `MideaWorkflowViewer({ steps })`：每步 `step_id · action`、`executor`、`requires_confirmation`（是/否中文）、`instruction`、参数 `dl`（模式/温度/时长/备注；缺失显示"—"而非编造）；`midea-workflow.css` 规则以 `.midea-*` 前缀并入 `style.css`。4) 设备分支判定：从 `/api/devices` 取当前设备类别字段；`steam_roast`（蒸烤）→ `MideaWorkflowViewer` + 设备执行文件 `<pre>` 折叠；`robot`（机械臂）→ `ProcessFileViewer`（若 artifact 含 robot commands/warnings）；其它/未知 → `ProcessTree` 概览 + 原文 `<pre>` + 提示"该设备无专用查看器"。5) `process` 页：保留 `result-strip`、Badge、查询/更新按钮、下载按钮；在 `ProcessTree` 上方或下方增加查看器（`ProcessTree` 保留为"工艺结构"折叠）；无工艺时保留空态提示。6) `files` 页：保留 `processContent` 与"资产版本记录"表；同样展示查看器；增加"前往执行中心"按钮（`go('execution')` 当前菜谱保持）；下载沿用现有资产下载。7) 若实际 artifact 缺少 workflowSteps/commands 等展示所需字段：组件按可用字段展示并在交付说明中列出缺字段（作为 DB-2 输入），**不得用假数据填充**。8) `check-interface.mjs` 断言 `ProcessFileViewer` 渲染标题/警告/原文、`MideaWorkflowViewer` 渲染 step_id/executor/参数标签。 |
| 数据接口 | 现有：`GET /api/recipes/{id}/process`（`API:271`）、`POST /api/recipes/{id}/process`（`API:281`）、`GET /api/devices`（`API:109`）、`/api/assets/{kind}/{id}`（`API:123`）；缺字段 → DB-2（不在本任务新增后端） |
| 验收条件 | 选择 robot 设备生成/查询工艺显示步骤卡、警告、命令原文、下载；选择蒸烤设备显示工作流参数卡（字段缺失时显示"—"且交付说明记录缺字段）；无工艺显示空态；`process`/`files` 两页均正常；`check-interface.mjs`、`npm run build` 通过 |

### Task T5：执行结果增强（步骤表 / 原文 / 警告核对 / 下载）

| 项目 | 内容 |
|---|---|
| 修改目标 | `execution` 页执行产物展示更接近旧版执行工作台的可读性；**只展示真实产物与本地 UI 确认，不加入任务状态机/模拟推进** |
| 旧版参考文件 | `OLD/src/pages/ProcessExecutionV2.tsx`（`dispatch-steps-card` 步骤表、`execution-warning-ack` 勾选框、任务详情卡、执行日志卡）、`OLD/src/components/Processing/ProcessFileViewer.tsx` |
| V2 修改文件 | `frontend/src/main.jsx`（execution 段）、`frontend/src/components.jsx`（`ExecutionResult` 扩展）、`frontend/src/style.css`、`frontend/check-interface.mjs` |
| 复用方式 | **适配（B）+ 交互重实现（C，仅本地确认态）**；不移植 `executionTaskStore`/`simulation`（E） |
| 具体修改内容 | 1) `ExecutionResult` 增强：从执行响应 artifact 解析步骤表（序号 / 操作 / 动作中文（`callText`）/ 设备 / 是否需要人工确认），步骤表不替代现有中文调用文本（可折叠保留原文）；2) 增加"执行文件原文" `<details><pre>`（artifact JSON 或命令文本，按实际返回）；3) 增加人工核对勾选区：逐条 warning 勾选，顶部显示"已核对 n/N 项警告（仅本地确认）"，该状态仅存在于本页 state，不写 localStorage、不显示为后端状态；4) 下载执行产物按钮（复用现有资产下载，若响应含 `url`/`asset_id` 则用之）；5) 保留"需要人工检查"warning、"设备指令未下发"文案、result-strip 与 `device-facts`；6) **禁止**添加"开始执行/取消任务/运行中/已完成"等按钮或状态；任务工作台待 DB-4；7) 任务详情元数据区可显示：`recipe_id`、`device_id`、`status`、`reason`（若有）、`dispatched:false`；8) `check-interface.mjs` 断言步骤表表头中文与"仅本地确认"文案。 |
| 数据接口 | 现有：`POST /api/recipes/{id}/execution`（`API:301`）、`GET /api/recipes/{id}/process`、`/api/assets/...`；不新增后端 |
| 验收条件 | 生成执行产物后步骤表/警告/原文/下载可用；勾选框仅本地生效且刷新归零；页面不出现模拟"运行中/已下发"字样；`check-interface.mjs`、`npm run build` 通过 |

### Task T6：四层步骤结构展示（8003 `renderAutoFinal` 同构）

| 项目 | 内容 |
|---|---|
| 修改目标 | 在工艺/编译结果中提供旧 8003"四层步骤结构"的可读展示（阶段 → 抽象步骤 → 具体步骤，含 `step_id`、名称、动作、时间、依赖、状态转换） |
| 旧版参考文件 | `STATIC/app.js` 的 `renderAutoFinal`/`renderAutoOverview`/`renderAutoPipelineResult`（8003 原生 tab2）；`STATIC/index.html` 相关样式类（参考，不整搬）；`OLD/src/pages/Admin/ProcessLibrary/index.tsx` 的 `process-refined-list` 步骤序号卡 |
| V2 修改文件 | `frontend/src/components.jsx`（新增 `StepLayers`）、`frontend/src/main.jsx`（`process`/`compile` 段接入）、`frontend/src/style.css`、`frontend/check-interface.mjs` |
| 复用方式 | **交互/布局重实现（C）**（不引入旧 WS/旧 API）；数据来自 V2 现有接口/产物 |
| 具体修改内容 | 1) `StepLayers({ data })`：接受候选结构（如有）；渲染顶层"阶段"卡（编号 + 名称）→ 抽象步骤（名称 + 动作）→ 具体步骤（`step_id`、名称、动作、时间/时长、依赖、`input_state → output_state`）；字段缺失时逐项省略，不显示假值；递归折叠 `<details>`。2) 接入 `process` 页（若工艺数据存在层级字段，置于 `ProcessTree` 上方/算法树折叠内）；接入 `compile` 页结果区（若 job/结果含层级字段）；若接口数据不含该结构，组件不显示并给出"当前结果未包含四层步骤结构"（不造假），并在交付说明中记录需求给 DB-2。3) 中文化：以 `presentation.js` 的 `words`/`label` 为入口，新词追加。4) `check-interface.mjs` 用样例 props 断言 `StepLayers` 渲染"阶段/抽象步骤/具体步骤"或对应中文。 |
| 数据接口 | 现有：`GET/POST /api/recipes/{id}/process`、`/api/jobs/...`；若字段缺失 → DB-2 |
| 验收条件 | 样例数据渲染出三级层级与状态转换；无数据不报错；`check-interface.mjs`、`npm run build` 通过 |

### Task T7：自检脚本与构建收口（每个前端任务的收尾任务）

| 项目 | 内容 |
|---|---|
| 修改目标 | 保证 `check-interface.mjs` 覆盖新增组件且不破坏原有断言；确认前端可构建、可被 8003 提供 |
| 旧版参考文件 | 无 |
| V2 修改文件 | `frontend/check-interface.mjs`（及 T1–T6 涉及文件的问题修复） |
| 复用方式 | 保留现有 SSR 自检模式（`renderToStaticMarkup`） |
| 具体修改内容 | 1) 保留原 `pageNames`（10 键 + `#reviews`）与所有原有断言，仅新增：`GraphViewer`/`LayerGraph`/`ProcessFileViewer`/`MideaWorkflowViewer`/`RefineComparison`/`ConfirmDialog`/`StepLayers` 的 SSR 中文断言、`presentation` 既有断言；2) 如新增了组件模块，确保 SSR 导入不依赖 `window`/`document`（`GraphViewer` 的 effect/portal 仅在客户端分支，组件模块顶层不访问 DOM）；3) 运行 `cd frontend && node check-interface.mjs`（如 8003 在跑可选真实 HTTP 段落）；4) 运行 `cd frontend && npm run build` 并确认 `frontend/dist/index.html` 生成；5) 输出交付说明（改了什么、每个任务验收记录、缺字段/缺口清单、已知限制）。 |
| 数据接口 | 无 |
| 验收条件 | `node check-interface.mjs` 退出 0 且显示新增断言通过；`npm run build` 退出 0；交付说明列出所有改动的文件与命令输出摘要；未修改 `OLD/`、`STATIC/`、V2 后端源码（Stage 1） |

---

### Stage 2/3 后端任务（需 GPT 单独批准，本报告仅给出可直接执行草案）

#### Task DB-1：图谱分层/展开/SVG 接口
| 项目 | 内容 |
|---|---|
| 修改目标 | 为 V2 前端提供可分层渲染与按节点展开的图谱数据（替代旧 8003 `/api/graph/layered*`、`/api/graph/dishes`、`/api/graph/expand/{id}`） |
| 旧版参考文件 | `OLD/src/services/cookingProcessApi.ts`（四个 graph 函数）、`OLD/src/services/graphDisplay.ts`、`OLD/src/pages/Admin/ProcessLibrary/index.tsx`（`DynamicProcessGraph`）、`STATIC/graph_state.js`（`GraphExpansionModel`） |
| V2 修改文件 | `src/apps/api/main.py`（新路由）、`src/cooking/` 图谱服务（复用 GraphProjector/recipe layers，新增资产层节点定义）、`tests/` |
| 复用方式 | 接口契约参考旧版行为；数据来源用 V2 资产/投影，不引入旧服务；响应字段与现有 `GET /api/recipes/{id}/graph` 兼容扩展（`layer`、`parent_id`、`expandable`） |
| 具体修改内容 | 1) `GET /api/recipes/{id}/graph/layered`：返回 `{recipe_id, layers:[{level,name}], nodes:[{id,label,layer,name}], edges:[{source,target,type}]}`（或 `svg` 字段，二选一，优先 JSON 供前端布局/下载）；2) `POST /api/graph/expand`（或 `GET /api/graph/expand/{node_id}`）：入参节点 id、菜谱/上下文，返回该节点子图（nodes/edges/terminal 标记），限制展开深度/数量防爆；3) 错误码沿用现有风格（400/404/422）；4) 单测覆盖空图、非 `dish_` 菜谱、展开不存在节点 |
| 数据接口 | 新增如上；原有 `GET /api/recipes/{id}/graph`、`POST .../graph/project` 不变 |
| 验收条件 | API 单测通过；前端 `graph` 页无需改数据层即可从分层 JSON 渲染；`check-interface.mjs` 可选 HTTP 检查可覆盖新接口；文档更新 |

#### Task DB-2：工艺/执行 artifact 字段补齐与确认
| 项目 | 内容 |
|---|---|
| 修改目标 | 确保 `GET /api/recipes/{id}/process` 与 `POST /api/recipes/{id}/execution` 返回 T4/T5/T6 展示所需字段：设备类别、步骤动作/参数、警告（含 code）、命令原文、蒸烤 `workflowSteps`（step_id/action/executor/requires_confirmation/instruction/params）、robot commands、四层步骤结构 |
| 旧版参考文件 | `OLD/src/services/processPipelineService.ts`（生成后结构）、`OLD/src/components/Processing/MideaWorkflowViewer.tsx`（所需字段）、`STATIC/app.js` `renderAutoFinal`（四层结构） |
| V2 修改文件 | `src/cooking/recipes/service.py` 或工艺生成模块、`src/apps/api/main.py`（若需 schema 调整）、对应测试 |
| 复用方式 | 扩展现有 V2 artifact 结构；缺失字段由 V2 工艺生成逻辑计算（真实），不调用旧 8003 |
| 具体修改内容 | 对比现网响应与上述字段清单，输出差异表；补齐计算逻辑与序列化；对不支持的设备动作输出明确 warning code |
| 数据接口 | 现有路由签名不变（新增响应字段，保持向后兼容） |
| 验收条件 | 工艺/执行单测与示例接口快照通过；前端 T4/T5/T6 展示完整，无需假数据 |

#### Task DB-3：精细化对比报告 / 列表摘要 / 封面图
| 项目 | 内容 |
|---|---|
| 修改目标 | 为 `RefineComparison` 提供可靠 diff/补全报告；为 `RecipeLibrary` 提供食材数/步骤数摘要与封面图字段 |
| 旧版参考文件 | `OLD/src/components/Processing/ResultComparison.tsx`、`OLD/src/services/recipeRefinementService.ts`（`_refine_report` 形状）、`OLD/src/pages/Admin/RecipeLibrary/index.tsx`（卡片摘要/封面） |
| V2 修改文件 | `src/cooking/recipes/service.py`（`detail` 返回 `refine_report` 或 `layers_diff`；`list_recipes` 返回 `ingredient_count/step_count/image`）、`src/apps/api/main.py`（必要时）、测试 |
| 复用方式 | 由 V2 编译/存储数据计算（不依赖旧 5001） |
| 具体修改内容 | 1) `detail` 增 `refine_report`（raw vs refined 的步骤/食材 diff，含新增/保留/删除标记，结构可参考旧 `_refine_report`）；无 refined 时为 null；2) `list_recipes` 每项增 `ingredient_count`（raw 层食材数）、`step_count`（raw 步骤数）、`image`（有则返回，无则 null，不伪造）；3) 前端 T3 改为优先使用该报告并去掉"按层内容对照"降级标注 |
| 数据接口 | 现有 `GET /api/recipes`、`GET /api/recipes/{id}` 扩展字段 |
| 验收条件 | 单测/接口示例通过；前端对比准确显示补全字段（温度/时间等新增高亮）；列表卡片显示摘要 |

#### Task DB-4：执行任务模型（真实状态，非模拟）
| 项目 | 内容 |
|---|---|
| 修改目标 | 提供执行任务持久化与状态机：创建/开始/取消/查询/日志/历史（不进行真实设备派发时保持 `dispatched:false` 语义） |
| 旧版参考文件 | `OLD/src/services/executionTaskStore.ts`（旧数据形状参考，逻辑不复用）、`OLD/src/pages/ProcessExecutionV2.tsx`（字段：任务编号/菜谱/设备/工艺/能力/创建时间/步骤状态/日志） |
| V2 修改文件 | `src/apps/api/main.py`（新路由）、`src/cooking/execution/`（新服务）、存储/表、`tests/` |
| 复用方式 | 重新实现（C/D）；旧 store 仅作字段命名参考 |
| 具体修改内容 | 新增：`POST /api/execution/tasks`（校验菜谱/设备/工艺/警告确认，状态 `prepared`，`dispatched:false`）、`POST /api/execution/tasks/{id}/start`（→ `pending_device`/`ready` 或明确 `blocked`，若无真实 Adapter 则返回结构化 `reason`）、`POST .../cancel`、`GET .../tasks`（历史）、`GET .../tasks/{id}`（含步骤与日志）；追加日志事件；不自动推进、不伪造运行中；若未来接真实 Adapter 再开启 `dispatched` |
| 数据接口 | 新增 `/api/execution/tasks*`；`POST /api/recipes/{id}/execution` 保持现有产物构建 |
| 验收条件 | 单测覆盖状态迁移、非法迁移、取消、日志；返回字段与前端 T5 预留位一致；文档明确当前无真实设备派发 |

#### Task DB-5：设备 CRUD 与能力编辑
| 项目 | 内容 |
|---|---|
| 修改目标 | 支持新增/编辑/删除/启停设备（替换旧 localStorage 登记）与能力标签编辑 |
| 旧版参考文件 | `OLD/src/pages/Admin/DeviceLibrary/index.tsx`（表单字段：名称/类型/设备类别/状态/能力） |
| V2 修改文件 | `src/apps/api/main.py`（`POST/PATCH/DELETE /api/devices`）、设备存储/配置、`tests/` |
| 复用方式 | 重新实现（C/D）；不恢复模拟运行状态/温度遥测 |
| 具体修改内容 | 设备字段：id/name/type/category/status（登记状态，非在线状态）/capabilities[]/adapter；校验设备被工艺引用时的删除策略（禁止或软删）；内置设备保护 |
| 数据接口 | 新增写接口；`GET /api/devices` 保持兼容 |
| 验收条件 | CRUD API 单测；前端 `devices` 页可编辑（后续前端任务）；不出现伪造在线状态 |

#### Task DB-6：工艺版本状态机（发布/归档）与版本切换
| 项目 | 内容 |
|---|---|
| 修改目标 | 为工艺资产提供真实状态（草稿/待审核/已发布/已归档/失败）与按版本获取/切换/对比能力 |
| 旧版参考文件 | `OLD/src/services/processStore.ts`（状态枚举参考）、`OLD/src/pages/Admin/ProcessLibrary/index.tsx`（工具条/状态/版本卡/动作） |
| V2 修改文件 | `src/cooking/recipes/service.py`/资产服务、`src/apps/api/main.py`、`tests/` |
| 复用方式 | 重新实现（C/D/D）；**不恢复 localStorage 状态流转（E）** |
| 具体修改内容 | 工艺版本与 `asset` 关联；状态迁移接口（publish/archive/retry）；`GET /api/recipes/{id}/process?version=` 或资产取版本；列表/过滤；状态变更写审计 |
| 数据接口 | 新增状态动作接口；沿用 `/api/recipes/{id}/process`、`/api/recipes/{id}/assets` |
| 验收条件 | 状态机单测；旧版发布/归档语义由真实后端承担 |

#### Task DB-7：视频资产（上传/列表/元数据/绑定菜谱）
| 项目 | 内容 |
|---|---|
| 修改目标 | 若产品要求恢复视频库/视频转菜谱参考素材，提供视频存储与元数据（不提供"AI 视频识别"假能力） |
| 旧版参考文件 | `OLD/src/services/videoStore.ts`、`OLD/src/pages/Admin/VideoLibrary/index.tsx`（仅布局参考） |
| V2 修改文件 | `src/apps/api/main.py`（视频上传/列表/详情/删除/绑定菜谱）、Blob 存储、`tests/` |
| 复用方式 | 重新实现（C/D）；**禁止**恢复模拟识别进度与置信度（E） |
| 具体修改内容 | 上传（大小/类型校验）、元信息（时长可由前端探测后提交、文件名、大小）、绑定菜谱、删除；状态字段 `analysis: "not_available"`（明确未接入解析）；仅供参考/素材管理 |
| 数据接口 | 新增 `/api/videos*`；不设计"自动生成菜谱"承诺 |
| 验收条件 | 上传/列表/绑定可用；页面明确显示"未接入解析" |

#### Task DB-8：知识导出与受限图谱查询（可选）
| 项目 | 内容 |
|---|---|
| 修改目标 | 若确需旧 8003 知识库导出/查询能力，提供受控接口（管理端） |
| 旧版参考文件 | `STATIC/app.js` `loadKbBtn`/`exportAllKbBtn`/`queryBtn`、`STATIC/index.html` 面板 HTML |
| V2 修改文件 | `src/apps/api/main.py`、`src/cooking/` 导出服务、`tests/` |
| 复用方式 | 重新实现（C/D）；不恢复 8003 WS/状态面板；Cypher 查询需限只读/白名单/分页/超时 |
| 具体修改内容 | 导出（按菜谱/全量 HTML 或 Markdown）、查询（只读模板化查询，禁止任意 Cypher 写） |
| 数据接口 | 新增 `/api/knowledge/export`、`/api/graph/query`（只读） |
| 验收条件 | 安全测试（只读、限流、超时）；导出文件可打开 |

#### Task DB-9：Agent 动态表单与流式（可选，P3）
| 项目 | 内容 |
|---|---|
| 修改目标 | 如需 8003 式 `collect_user_input` 动态表单与流式气泡，在 V2 Agent job 事件协议上扩展（不恢复旧 `/ws`） |
| 旧版参考文件 | `STATIC/app.js` `renderDynamicForm`/`bindDynamicForm`/`renderField`、`tool-card` |
| V2 修改文件 | Agent 服务/SSE 事件、`frontend/src/components.jsx` `AgentResult`、`tests/` |
| 复用方式 | 协议重设计（C/D）；前端按现有 SSE 架构扩展事件类型 |
| 具体修改内容 | 事件类型 `form_request`（字段 schema）→ 前端渲染表单 → `POST /api/agent/jobs/{id}/input` 提交；前端工具调用卡独立可折叠（样式复用 T1） |
| 数据接口 | 扩展 job 事件与输入提交接口 |
| 验收条件 | 交互表单可提交并继续任务；不破坏现有 `/api/agent/jobs` 行为 |

#### Task T-Video（Stage 4，产品决策后）：视频转菜谱页面恢复
| 项目 | 内容 |
|---|---|
| 修改目标 | 在 DB-7 就绪且产品确认后，恢复"视频转菜谱"入口页（视频作为参考素材 + 精细化对比 + 保存）；不提供假视频解析 |
| 旧版参考文件 | `OLD/src/pages/User/VideoToRecipe/index.tsx`、`OLD/src/pages/PagesPipeline.tsx:86-321`（案例条/视频面板/结果 tabs/精细化对比）、`OLD/src/components/Processing/VideoPlayer.tsx` |
| V2 修改文件 | `frontend/src/main.jsx`（新增页面键与导航，同步 `check-interface.mjs`）、新 `frontend/src/video.jsx` |
| 复用方式 | 布局/交互重实现（C），复用 T3 对比组件与 `RecipeDisplay` |
| 具体修改内容 | 案例条改为真实菜谱（V2 `GET /api/recipes`）；视频区来自 DB-7；"生成精细化菜谱"走 V2 `/api/recipes/{id}/refined` job；页面显著标注"视频解析未接入，仅作参考素材"；不出现模拟置信度/识别进度 |
| 数据接口 | `/api/videos*`（DB-7）、`/api/recipes*`、`/api/jobs` |
| 验收条件 | 可上传/选择视频并关联菜谱；精细化走真实 job；无模拟字样；导航与自检通过 |

#### Task 汇总表（依赖关系）
| 任务 | 阶段 | 依赖 | 是否改后端 | 优先级 |
|---|---|---|---|---|
| T1 | Stage 1 | 无 | 否 | P0 |
| T2 | Stage 1 | T1（Modal 等可选） | 否 | P0 |
| T3 | Stage 1 | T2、T1 | 否 | P0 |
| T4 | Stage 1 | T1 | 否 | P0 |
| T5 | Stage 1 | T1 | 否 | P1 |
| T6 | Stage 1 | T4（可并行） | 否 | P1 |
| T7 | Stage 1 | T1–T6 | 否 | P0（收口） |
| DB-1 | Stage 2 | GPT 批准 | 是 | P1 |
| DB-2 | Stage 2 | GPT 批准 | 是 | P1 |
| DB-3 | Stage 2 | GPT 批准 | 是 | P1 |
| DB-4 | Stage 3 | GPT 批准 | 是 | P2 |
| DB-5 | Stage 3 | GPT 批准 | 是 | P2 |
| DB-6 | Stage 3 | GPT 批准 | 是 | P2 |
| DB-7 | Stage 3 | GPT 批准 | 是 | P3 |
| DB-8 | Stage 3 | GPT 批准 | 是 | P3 |
| DB-9 | Stage 3 | GPT 批准 | 是 | P3 |
| T-Video | Stage 4 | DB-7 + 产品决策 | 否（前端） | P3 |

---

## 19. 页面实际验收标准

> 说明：本轮审查**不执行**下列验收；以下为 Codex 交付 Stage 1（T1–T7）后的验收标准，供 GPT/负责人执行。
> 前置条件：V2 8003 已重启加载最新后端（运行报告 `V2-11_PHASE1_RUNTIME_ACCEPTANCE.md` 指出后端修复需重启原进程生效），前端由 `npm run build` 生成并由 8003 `GET /` 提供；测试用菜谱不污染正式历史资产（用测试/隔离菜谱）；浏览器桌面端（Edge/Chrome，窗口宽 ≥1280）。
> 通用禁止项（任一出现即 FAIL）：页面出现"识别置信度 / 运行中 / 已派发 / 在线（无后端来源）"等模拟或伪造状态；出现 localStorage 业务数据被当作真实资产显示；控制台有未捕获异常；破坏 Phase 1 既有交互。

| 页面 | 验收项 | 操作步骤 | 预期结果 | 证据留档 |
|---|---|---|---|---|
| 全局 | 自检与构建 | `cd frontend && node check-interface.mjs`；`npm run build` | 退出码 0；原有断言 + T1–T6 新增断言全部通过；`dist/index.html` 更新 | 命令输出文本/截图 |
| 全局 | 无回归导航 | 从首页依次进入 5 个用户页与 5 个管理页（含 reviews/settings/files）与返回首页 | 所有页面可打开；侧栏高亮正确；用户区暖橙/管理区蓝色主题保持；页脚文案不变 | 截图（可选） |
| 首页 | 资源卡与入口 | 打开 `http://127.0.0.1:8003/` | Hero/CTA/两张工作区卡/统计卡渲染；统计值来自真实 API（/api/health、/api/config/status、/api/devices、/api/recipes）；"开始智能问答"进入 agent 页 | 截图 + 网络请求列表 |
| 首页 | 诚实状态 | 查看服务状态行 | "真实设备未连接/本地服务/知识图谱"状态有真实来源；无"一键启动服务"假按钮 | 截图 |
| 菜谱库 | 筛选与多字段 | 在 `recipes` 页分别输入搜索词、选分类/标签/生命周期/新鲜度/含已删除 | 每次筛选触发 `GET /api/recipes?...` 对应参数；结果与服务端一致；"共 N 份匹配"准确；无客户端伪造过滤结果 | 网络面板截图 |
| 菜谱库 | 自定义确认框 | 点击某测试菜谱"逻辑删除"→ 取消；再操作 → 确认；之后"恢复" | 弹出 `ConfirmDialog`（非浏览器原生 confirm）；取消不发请求；确认后发送 `soft-delete` 并列表隐藏，"含已删除"可见；恢复后重现 | 前后截图 + 网络面板 |
| 菜谱库 | 新增/导入 | 展开批量导入，选 1 个有效 `.json`、1 个 `.txt`、1 个 `.md`、1 个无效文件 | 逐文件状态（HIT/MISS/pending_review/failed 等）与中文 `Outcome` 显示；无效文件显示后端具体错误（非"连接中断"）；不丢已成功项 | 截图 + 表格文本 |
| 菜谱详情 | 四层查看与缺失提示 | 打开普通菜谱（如"宫保鸡丁"）、数值 ID 菜谱、含否 decision 的菜谱 | 四层 tab 可切换；缺失层显示"此历史层尚未保存，不会自动生成。"；非 `dish_` 提示保留；`editable` 状态与按钮一致 | 截图 |
| 菜谱详情 | 图谱区块（T2/T3） | 滚动到图谱区块；空数据菜谱对照 | 有图谱投影时渲染 SVG/节点（可缩放/全屏/下载）；无数据时显示"该菜谱暂无图谱投影"空态，不报错；"更新图谱"按钮触发 POST 并刷新 | 截图 + 下载的 svg 文件 |
| 菜谱详情 | 精细化对照（T3） | 打开同时有 raw+refined 的菜谱 refined tab | 显示对照（新增/保留/删除 `<del>` 标记）与真实计算的指标；标注"按层内容对照"；无 refined 菜谱不显示并可编辑提示正常 | 截图 |
| 菜谱详情 | Phase 1 保护项 | 编辑 raw（改 1 字）提交；编辑 refined；编辑分类/管理标签；下载完整四层；查看关联审核/历史资产 | 提交走 job 并显示进度与 Outcome；原 Recipe ID 不变、版本号增加；标签 PATCH 生效；编译器标签只读；下载文件内容完整；历史资产可展开 | 操作前后截图 + 网络请求 |
| 菜谱详情 | 跳转不遮罩（运行报告修复点） | 编辑提交后在结果区点"查看菜谱"/"前往审核" | 弹窗关闭后再跳转/刷新，不被编辑弹窗遮挡 | 截图 |
| 人工审核 | 队列与详情 | 打开 `#reviews`，切换状态筛选 | 列表与计数来自 `/api/reviews?status=`；无 `pending_review` 时显示空态；切到含记录的受控数据可见卡片与状态 Badge | 截图 |
| 人工审核 | 动作可用性 | 在测试/受控审核记录上：保存修改→批准并继续→拒绝→恢复重试，逐项观察 | 每个动作调用后端对应路由（save / approve+resume / reject / resume）；状态与按钮随状态变化；历史区新增记录（action/时间/note/snapshot）；失败原因显示 `last_error` | 截图 + 网络面板 |
| 工艺查询 | 设备分支 viewer（T4） | 当前菜谱分别选 robot 与 steam_roast 设备，查询/生成工艺 | robot 显示步骤卡/人工核对警告/命令原文折叠/下载；steam_roast 显示微蒸烤工作流卡（step_id、executor、requires_confirmation、instruction、参数表；缺字段显示"—"）；未知设备显示通用树+原文；`ProcessTree` 概览保留 | 两设备截图 |
| 工艺查询 | 空态与错误 | 选无工艺菜谱；制造 404/422 场景 | 显示中文空态/错误（`requestError`），不崩、不显示假工艺 | 截图 |
| 标准工艺文件 | 文件与版本 | 打开 `files` 页 | 显示当前菜谱工艺（同 T4 查看器）与"资产版本记录"表；行内下载/文件下载可用；"前往执行中心"按钮进入 execution 并保留当前菜谱 | 截图 + 下载文件 |
| 执行工艺 | 生成执行产物 | execution 页选设备 → "生成或复用执行工艺" | 生成真实 artifact 并展示：步骤表（中文动作）、警告区（`warningText`）、"设备指令未下发"、result-strip；下载可用；页面不出现"开始执行/运行中/已完成"按钮或状态 | 截图 |
| 执行工艺 | 本地核对 | 勾选警告核对项，刷新页面 | 显示"已核对 n/N 项警告（仅本地确认）"；刷新后清零（无持久化假状态）；无 localStorage 写入 | 截图 + localStorage 检查 |
| 智能问答 | 真实 Agent | agent 页发送问题/点快捷问题 | 创建 `POST /api/agent/jobs`，显示 job 进度与 `AgentResult`（mode/status/message/trace）；无结果时显示空态/错误；侧栏当前菜谱/统计来自真实接口 | 截图 + 网络面板 |
| 设备库 | 诚实边界 | 打开 devices 页 | 两台设备卡片显示"适配能力已接入/工艺生成已支持/真实设备未连接"；无模拟运行状态、温度、在线数；"前往执行中心"可用 | 截图 |
| 系统配置 | 状态与帮助 | 打开 settings 页 | 显示大模型 mode、图谱同步配置状态、存储位置等真实配置（不显示密钥）；"重新检查状态"可刷新；不显示模拟数据 | 截图（注意不截密钥） |
| 8003 能力等价 | 四层步骤结构（T6） | 在 process/compile 结果区查看 | 若数据含层级字段则显示阶段→抽象步骤→具体步骤与状态转换；若不含显示"当前结果未包含四层步骤结构"且交付说明列入 DB-2 缺口；无伪造层级 | 截图 + 网络响应片段 |
| 视觉一致性 | 主题/排版/确认框/空态 | 抽查 6 个页面 | 用户区暖色/管理区蓝色语义保持；卡片圆角/按钮风格一致；空态与加载文案统一；无未样式化裸控件 | 截图 |
| 跨端 | 响应窄屏（≥900） | 缩小浏览器窗口 | 无横向内容被截断（V2 响应式断点保持）；侧栏/页面可用 | 截图 |
| 构建产物 | 8003 提供页面 | 浏览器访问 `http://127.0.0.1:8003/` 并强制刷新 | 页面从 8003 提供；静态资源 200；新构建生效（若旧进程未重启，按运行报告由负责人重启后复验） | 浏览器网络面板 |

---

## 20. 尚无法确定的事项（UNKNOWN）

| 编号 | 事项 | 当前状态/原因 | 影响 | 建议确认方式 |
|---|---|---|---|---|
| UNK-01 | 旧版真实浏览器渲染细节（间距、字重、hover/动画、滚动、弹窗动效） | **无截图**：旧 5173/5001 未运行、旧 8003 端口被 V2 占用（旧 `/api/health/live` 404），按约束未启动旧环境；现有运行报告亦记录 computer-use 无法抓取 Edge 状态（NOT VERIFIED） | 视觉"像素级"恢复无法验收，只能按 CSS 源码规格 | GPT 若要求，单独批准在隔离端口/机器启动旧版并截图 |
| UNK-02 | 旧 `styles.css`（187KB）全部规则 | 仅读取头部 `:root`/`body`/`@import` 并 grep 关键类；未逐行 | 个别未 grep 到的类规则可能遗漏 | 实施时按组件名/类名 grep 对应段落 |
| UNK-03 | 旧 8003 `graph_state.js` 内部算法、`app.js` 个别函数细节（如 920/1167 两版 `runAutoRecipe` 覆盖关系之外的内部、`autoRobotResult` 数据形状） | 仅知导出与职责/调用点 | 若整合动态展开/机械臂展示，需再看具体函数 | 实施对应后端/前端任务前定向读取 |
| UNK-04 | `GET /api/recipes/{id}/graph` 实际响应字段（是否有 `layer`/label 语义、边结构） | 本轮未 curl（未做运行时验证）；后端 GraphProjector 未逐行读取 | T2 的 `LayerGraph` 布局依据此字段；若字段缺失需 DB-1 | 实施 T2 第一步必做 curl 并记录 |
| UNK-05 | `GET /api/recipes/{id}/process` 与 `POST .../execution` artifact 是否含 `workflowSteps`（midea）、robot `commands`/`robotWarnings`、`device_type`、`executor`/`requires_confirmation`/`instruction`、四层步骤结构 | 未 curl 实测；`RecipeService`/工艺生成模块未逐行读取 | T4/T5/T6 组件字段适配；缺字段为 DB-2 | 实施 T4/T5/T6 前 curl 各一例并记录 |
| UNK-06 | V2 refined 数据是否存有 refine 报告/diff（`_refine_report` 等价物） | `RecipeService.detail` 仅知返回 layers；未见报告字段 | T3 `RefineComparison` 若需服务端报告 → DB-3；当前先降级"按层内容对照" | 实施前查 `detail`/存储字段 |
| UNK-07 | 菜谱封面 `image` 字段与列表摘要（食材数/步骤数）是否已有 | `list_recipes` 字段列表未含明确 image/摘要；`metadata` 可能可存 | T3/列表卡片摘要与封面 | 查实际 JSON；缺则 DB-3 |
| UNK-08 | V2 编译链是否生成/保留精细化步骤（refined）及其生成能力与旧 5001 SSE 的差别 | `POST /api/recipes/{id}/refined` 是提交 refined 输入；真实模型编译会输出 Refined（运行报告：真实编译得到 Raw/Refined/Canonical/Process 四层）；但 5001 风格的"细化报告/补全字段"细节未确认 | 视频转菜谱/精细化对比的数据来源 | 查编译输出样例（运行报告 real-result.json 在本地 `.tmp/runtime-20261217`，不由本报告引用内容） |
| UNK-09 | `POST /api/recipes/{id}/graph/project` 请求体与响应形态（是否异步 job） | 仅知路由存在（`API:332`） | T2"更新图谱"按钮实现方式 | 实施前读后端路由实现或 curl |
| UNK-10 | 是否批准在 `V2FE/package.json` 增加 `lucide-react` 依赖 | 属依赖变更，需 GPT/用户决定 | T1 图标替换方案（`Icon` 扩展 or lucide） | GPT 决策 |
| UNK-11 | 生产/验收环境后端旧进程是否已重启加载运行报告中的修复（SSE error message、编辑跳转） | 运行报告明确需负责人重启；我未操作任何进程 | T3/T7 验收可能命中旧代码 | 验收前按运行报告第 7 节重启确认 |
| UNK-12 | 执行中心是否规划真实设备 Adapter 派发（超出任务模型） | 当前 `dispatched:false`；无真实通信协议 | DB-4 的状态机边界（是否到"已派发/运行中"） | GPT 产品/架构决策 |
| UNK-13 | 视频转菜谱页面是否恢复、视频资产是否立项 | 旧页整页缺失，解析能力旧版也是占位 | Stage 4 范围（DB-7 + T-Video） | GPT/用户产品决策 |
| UNK-14 | 8003 原生工作台是否彻底下线或保留作为运维调试入口 | 本报告建议不保留第二套前端，能力融入 V2 | 若保留，需明确访问控制与不恢复 CDN/WS 的改造范围 | GPT 决策 |
| UNK-15 | 是否要求移动端/窄屏适配 | 旧版 `body{min-width:1100px}` 仅桌面；V2 响应式到 900/650 | 视觉验收范围 | 产品确认 |
| UNK-16 | V2 后端 `GET /api/graph/find` 的查询能力与返回 | 仅知路由存在（`API:339`） | 若做"受限图谱查询"（DB-8）需评估 | 实施 DB-8 前读取 |
| UNK-17 | 真实浏览器交互验收（所有页面的点击/滚动/下载/文件选择） | 运行报告标注 NOT VERIFIED；本轮无浏览器截图 | 无法宣称页面无视觉/点击异常 | 负责人按运行报告第 7 节 + 本报告第 19 章补验 |
| UNK-18 | 旧项目密钥/敏感配置 | 按约束**未读取、未输出** | — | 不适用 |

---

## 附录 A：待恢复清单（D 类缺口汇总，供 GPT 立项参考）

| 缺口 | 旧版来源 | 影响的旧展示 | 建议接口/能力 | 对应任务 |
|---|---|---|---|---|
| 图谱分层数据/动态展开/服务端 SVG | `/api/graph/layered*`、`/api/graph/dishes`、`/api/graph/expand/{id}` | GraphViewer、RecipeGraphPanel、DynamicProcessGraph、8003 graph/layered tab | 扩展 `GET /api/recipes/{id}/graph` 的分层与可展开信息 + `POST /api/graph/expand`；或提供 SVG | DB-1 |
| 工艺 artifact 展示字段 | 旧 8003 工艺生成返回（midea workflowSteps、robot commands/warnings、executor 等） | ProcessFileViewer、MideaWorkflowViewer、机械臂函数展示、四层步骤结构 | 在 `/process`、`/execution` 响应中补齐（真实计算） | DB-2 |
| 精细化前后对比报告 / 列表摘要 / 封面 | 旧 5001 `_refine_report`、`StoredRecipe.image`、本地摘要 | ResultComparison、卡片摘要、封面 | `detail` 增加 refine 报告；`list_recipes` 增加计数与 image | DB-3 |
| 执行任务持久化（创建/开始/取消/状态/步骤/日志/历史） | 本地 `executionTaskStore`（模拟） | 旧执行工作台（需真实化重做） | 新 `/api/execution/tasks*`，无真实派发保持未下发 | DB-4 |
| 设备增删改与能力编辑 | 本地 `deviceStore` | DeviceLibrary 编辑/新增/删除 | 新写接口 | DB-5 |
| 工艺版本状态（发布/归档）与版本切换 | 本地 `processStore.updateProcessStatus` | 工艺库状态、动作、版本加载 | 状态机 + 版本读取接口 | DB-6 |
| 视频资产（上传/列表/元数据/绑定） | 本地 `videoStore` | 视频库、视频转菜谱（素材） | 新 `/api/videos*`，明确"未接入解析" | DB-7 |
| 知识库导出 / 受限图谱查询 | 8003 工作面板 | 知识导出、Cypher | 只读导出 + 受限只读查询 | DB-8 |
| Agent 动态交互表单 / 流式 | 8003 WS `collect_user_input` | 8003 chat tab | 扩展现有 SSE job 事件 + 输入提交 | DB-9 |
| 视频→菜谱解析 | 旧版本身即占位（抛错） | 视频转菜谱"自动生成" | **不恢复为真实能力**，仅保留素材/参考 | 不立项 |

## 附录 B：本轮未做事项 / 架构保护核对

| 约束 | 执行情况 |
|---|---|
| 不修改旧项目（绝对只读） | 未修改 `D:/work/cooking-code` 任何文件 |
| 不修改 V2 源码、数据库、用户配置 | 未修改；本轮仅新增本报告文件 |
| 不读取/输出旧项目密钥 | 未读取 |
| 不恢复 localStorage 作业务数据源 | 报告方案明确禁止 |
| 不恢复 5002/5003 旧服务、5001 旧链路 | 方案仅走 V2 8003 `/api` |
| 不恢复旧版模拟数据冒充真实业务数据 | 列为 E 类淘汰清单（视频置信度、设备遥测、执行推进、静态 mock 图谱、本地服务启动器） |
| 不破坏 V2 Compiler/AssetStore/Standard Process/GraphProjector/设备 Adapter | 未触碰；前端任务不改后端（Stage 1），后端任务单列待批 |
| 不丢失 Phase 1 新增能力 | 第 14 章 F-01..F-15 保护清单 + 第 19 章回归验收项 |
| 不因缺后端接口静默删除旧版有效功能 | 第 20 章 UNKNOWN + 附录 A 待恢复清单 |
| 不为审查做大规模测试 | 未运行任何测试；仅只读检查与 HTTP 健康探测（前序上下文） |
| 不伪造截图 | 第 0 章明确无截图、全部源码推导 |

## 附录 C：参考资料

| 文档 | 用途/状态 |
|---|---|
| `docs/audit/V2_FUNCTIONAL_PARITY_AUDIT.md` | 功能对等审计参考（未修改） |
| `docs/audit/V2-11_PHASE1_IMPLEMENTATION_PLAN.md` | Phase 1 实施计划（未修改） |
| `docs/audit/V2-11_PHASE1_DELIVERY.md` | Phase 1 交付说明（未修改） |
| `docs/audit/V2-11_PHASE1_RUNTIME_ACCEPTANCE.md` | 2026-12-17 运行验收：8003 提供构建后的前端页面；API/受控 HTTP 闭环通过；浏览器交互 NOT VERIFIED（computer-use 无法抓取 Edge 状态）；未修改本报告 |
| `docs/audit/V2-11_PHASE1_DEMO.json`、`V2-11_PHASE1_VALIDATION.json` | Phase 1 演示与校验数据（未修改） |

**报告结束。等待 GPT 审阅本报告、确定最终前端恢复方案，并向 Codex 下达正式开发指令。**

