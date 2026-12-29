# V2-11 第二轮准备：旧版前端视觉与交互完整还原专项分析

- 文档性质：**只读分析与迁移方案**，不包含任何代码、数据库或配置修改。
- 分析基准（视觉与交互的唯一基准）：旧项目 `D:/work/cooking-code/CulinaryMaster`
- 目标工程：`D:/work/cook-code-v2`（前端 `frontend/`，由本地 8003 服务提供构建产物）
- 结论状态：待 GPT 审查；审查通过前不得交由 Codex 实施。
- 证据版本：2026-12-17 本机运行态（旧版 5173 Vite 服务只读访问；V2 8003 服务只读访问）。

---

## 0. 证据、边界与采集方法

### 0.1 采集方法（可复核）

| 项目 | 说明 |
| --- | --- |
| 浏览器 | 本机 Chrome `C:\Program Files\Google\Chrome\Application\chrome.exe`，`--headless=new --remote-debugging-port=9333 --window-size=1440,900` |
| 驱动 | Node v22.22.2，内置 `fetch` + `WebSocket` 直连 CDP，无新增 npm 依赖 |
| 旧版访问 | `http://127.0.0.1:5173`（旧项目已有 Vite 开发服务，本轮只做页面 GET，未启动/停止任何服务） |
| V2 访问 | `http://127.0.0.1:8003`（V2 本地服务，页面加载仅触发 `/api/health`、`/api/config/status`、`/api/devices`、`/api/recipes` 等 GET 请求） |
| 视口 | 1440×900，设备像素比 1，未模拟移动端；桌面优先 |
| 截图脚本 | `D:/work/cook-code-v2/.tmp/visual-parity/shoot.mjs` |
| 测量脚本 | `D:/work/cook-code-v2/.tmp/visual-parity/measure.mjs`（同时输出 `measure-old.json` / `measure-v2.json` 并补拍截图） |
| 测量内容 | 指定选择器的 `getBoundingClientRect()` + `getComputedStyle()`（fontSize、fontWeight、color、backgroundColor、borderRadius、padding、gridTemplateColumns、gap、border、boxShadow、fontFamily），另记录 `body` 与 `:root` CSS 变量 |
| 旧版 CSS 规则展开 | `D:/work/cook-code-v2/.tmp_old_styles_rules.txt`（`styles.css` 126,970 字符压缩为 190 行，含约 1528 条规则，按单条规则一行展开，便于 grep） |

截图目录：

- 旧版：`docs/audit/screenshots/legacy/`（12 张 1440×900 + `01-home-full.png` 整页长图）
- V2：`docs/audit/screenshots/v2/`（11 张 1440×900）

测量数据：`D:/work/cook-code-v2/.tmp/visual-parity/measure-old.json`、`measure-v2.json`（均为按页面分组的 JSON，键名为选择器）。

### 0.2 边界声明（与任务约束一致）

1. 未修改旧项目任何文件；未修改 V2 后端、数据库、资产、`frontend/src` 任何文件；未安装/卸载依赖；未改配置。
2. 不恢复旧版 localStorage 业务数据源（旧 `recipeStore / videoStore / processStore / deviceStore / executionTaskStore` 均为种子数据或模拟数据）。
3. 不恢复旧版模拟视频识别进度、模拟设备遥测/温度/在线状态、模拟执行进度与任务自动推进、旧版规则问答 mock。
4. 不恢复旧版 `/__local-services/*`（由旧项目的 Vite 开发插件 `vite-local-services.cjs` 提供，用于启动 5001 菜谱细化与 8003 工艺服务）；V2 没有该插件，且 8003 当前由 V2 自身占用。
5. V2 现有真实业务能力全部保留：真实菜谱资产、标准工艺、图谱、Agent 工具问答、执行工艺生成/复用、人工审核、系统配置、批量导入等。
6. 旧版模拟数据仅作为**布局占位与样式参照**出现在截图中，不代表 V2 应显示同类模拟内容。

### 0.3 证据局限

- 旧版页面包含模拟数据（例如任务日志、设备运行温度、视频识别进度条、菜谱“精细化菜谱”演示），因此旧版截图的“有内容状态”只能用于看结构、间距、颜色，不能据此要求 V2 展示同样的假数据。
- 旧版截图取自旧项目 Vite 开发模式，V2 取自构建产物 + 真实本地库（当时菜谱 4 条、设备 2 类），数据密度不同会影响页面总高度（如 V2 菜谱库 25,000px、工艺页 5,085px），对比时以**组件级尺寸与样式**为准，不以整页高度为准。
- 旧版 `styles.css` 体量大且被 `unified.css` 与三个 `*-redesign.css` 级联覆盖，本文数值以**浏览器 computed style 为准**，并标注源文件/选择器；旧源码中已声明但被覆盖的值单独说明，避免误导。
- 未做移动端逐页截图；响应式要求取自旧 CSS 断点声明与 V2 现有断点声明。

### 0.4 已确认的关键前提

- 旧版壳层经过 `unified.css` 覆盖后，**侧栏宽度 220px、主内容宽度 1220px（1440 视口下）与 V2 完全一致**（基础 `styles.css` 中的 238px / `margin-left:238px` 已被覆盖，不再生效）。
- 旧版首页无侧栏（主内容 x=0、宽 1440），V2 首页同样无侧栏。
- 旧版页面主体有三种视觉主题：首页=奶油暖橙（cream）、用户功能区=暖橙（`#d85a30`）、管理区=冷蓝（`#2563eb`）；V2 已部分继承（用户区暖橙、管理区蓝），但**首页和大量组件尺寸、字号、颜色 token、卡片结构仍未对齐**。
- V2 无任何图片/视频静态资源（`frontend/` 下无 `public/`、dist 内无任何 png/jpg/svg/mp4）。旧版有 `public/images/dishes/kung-pao-chicken.png`、`tomato-eggs.png` 与 `public/videos/kung-pao-chicken.mp4`、`tomato-eggs.mp4`、`favicon.svg`。

---

## 1. 旧版完整视觉规范

### 1.1 样式加载顺序与主题作用域

旧项目 `src/main.tsx` 导入顺序：

1. `src/styles.css`（基础：reset、壳层、通用组件、各业务页面基础样式）
2. `src/styles/unified.css`（壳层统一覆盖：sidebar / main-content / 卡片 token）
3. `src/styles/home-redesign.css`（限定 `.home-entry-page.home-v2`）
4. `src/styles/user-redesign.css`（限定 `.user-area-page`）
5. `src/styles/admin-redesign.css`（限定 `.admin-area-page`）
6. 组件局部样式：`styles/midea-workflow.css`、`styles/execution.css`、`styles/external-graph.css`（由组件 import）

主题类挂载位置（`App.tsx` + 布局组件）：

- 首页：`.app-shell.home-entry-page.home-v2`（MainLayout/首页容器）
- 用户区：`.app-shell.user-layout.user-area-page`
- 管理区：`.app-shell.admin-layout.admin-area-page`

### 1.2 颜色 Token 对照

| 作用域 | 旧版变量 / 值 | 旧版来源 | V2 现状（实测/源码） | 差异结论 |
| --- | --- | --- | --- | --- |
| 基础 | `--navy:#10284f` | `styles.css :root` | `--ink:#173655` | 旧海军蓝更深，V2 偏蓝灰 |
| 基础 | `--blue:#1b5cff` | `styles.css :root` | `--primary:#245bc0` | 旧主蓝更亮；`unified.css` 已把长期主蓝覆盖为 `#245bc0`（旧实际计算值 `--blue:#245bc0`） |
| 基础 | `--line:#dce4ef` | `styles.css` | `--line:#dce5ef` | 基本一致 |
| 基础 | `--muted:#6e7e95` | `styles.css` | `--muted:#75859a` | 接近 |
| 基础 | `--soft:#f7f9fc` | `styles.css` | 无 | V2 缺 |
| 基础 | `--green:#168560` `--orange:#c97913` `--red:#ce4e52` | `styles.css` | 无（散落硬编码） | V2 缺语义色 token |
| 基础 | `--shadow:0 8px 24px rgba(27,52,90,.05)` | `styles.css` | `--shadow:0 4px 18px #1e39550a` | 阴影强度近似，方向不同 |
| 壳层（unified） | `--navy:#173655` `--blue:#245bc0` `--line:#dce5ef` `--muted:#687b91` `--soft:#f5f8fc` `--radius:12px` `--surface:#fff` `--shadow:0 4px 18px rgba(30,57,85,.045)` | `styles/unified.css :root` | 同量级：`--ink:#173655` `--primary:#245bc0` `--line:#dce5ef` `--surface:#fff` `--shadow:0 4px 18px #1e39550a` | 基础壳层 token 基本对齐 |
| 首页 | `--home-bg:#faf8f4` `--home-primary:#d85a30` `--home-ink:#292524` `--home-muted:#78716c` `--home-border:#e7e2da` `--home-peach:#faece7` `--home-sage:#eaf3de` `--home-radius:18px` | `home-redesign.css` | V2 在 `style.css` 中大量硬编码同值（`#d85a30`、`#faf8f4`、`#e7e2da`、`#faece7` 等），未形成 token | 数值接近，但 V2 无首页变量层 |
| 用户区 | `--ua-bg:#faf8f4` `--ua-primary:#d85a30` `--ua-primary-dark:#bf4723` `--ua-ink:#292524` `--ua-muted:#78716c` `--ua-border:#e7e2da` `--ua-surface:#fff` `--ua-peach:#faece7` `--ua-radius:18px` `--ua-shadow:0 14px 38px rgba(76,61,43,.08)` | `user-redesign.css` | 用户区实测 body `rgb(250,248,244)`，卡片 `18px`，主按钮 `#d85a30` | 大方向已对齐，token 名与阴影未显式对齐 |
| 管理区 | `--ad-bg:#f5f8fc` `--ad-primary:#2563eb` `--ad-primary-dark:#1d4ed8` `--ad-ink:#1e2a3a` `--ad-muted:#64748b` `--ad-border:#e2e8f0` `--ad-surface:#fff` `--ad-tint:#e9f1fd` `--ad-radius:18px` `--ad-shadow:0 14px 38px rgba(30,57,85,.08)` | `admin-redesign.css` | 管理区卡片 `18px`、按钮 `#2563eb`、卡片边框 `rgb(226,232,240)` | 主色已对齐；底色、tint、muted 未完全对齐 |

**旧版各主题 body 背景（实测）**：

- 基础/管理区：`background-color: rgb(245,247,251)` + `background-image: radial-gradient(at 100% 0px, rgb(234,241,250), rgba(0,0,0,0) 50%)`（`unified.css` `body`）
- 用户区：页面容器 `.user-area-page` 背景 `rgb(250,248,244)`（`#faf8f4`）
- 首页：容器 `.home-entry-page.home-v2` 背景 `#faf8f4`；body 仍沿用基础背景

### 1.3 字体、字号与字重

**字体族**

| 用途 | 旧版 | 来源 | V2 |
| --- | --- | --- | --- |
| 正文/标题 | `Manrope, ui-sans-serif, sans-serif`（Google Fonts `@import`，400/500/600/700/800） | `styles.css:2` | `"Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif`（`style.css:2`） |
| 数字/ID/徽章/表头/眉题（kicker） | `'DM Mono'`（Google Fonts，400/500） | `styles.css` 多处 `font:9px 'DM Mono'` 等 | 仅 `.review-json`、`.literal-data` 用 `Consolas`；**其余无等宽字体** |
| 卡片等中文回退 | 旧截图实测多数卡片为 `system-ui, "PingFang SC", "Microsoft YaHei", sans-serif`（浏览器对未命中字符的回退） | computed style | 与 V2 中文字体观感接近 |

**字号/字重阶梯（实测，1440×900）**

| 元素 | 旧版 | 来源/选择器 | V2 | 来源/选择器 |
| --- | --- | --- | --- | --- |
| 首页 Hero 主标题 | 64px / 760（行高约 1.17，`width 630` 换行） | `.home-hero h1` | 66px / 700（796 宽） | `.hero-copy h1`（V2 `main.jsx:201`） |
| 内页页面标题 h1 | 34px / 760 | `.page-header h1`（admin） | 28px / 700 | `.page-heading h1`（`main.jsx:207`） |
| 眉题 eyebrow/kicker | 11px / 700，字距 `.13em`，大写 | `.page-header .eyebrow`；`.home-section-kicker` | 10px / 400，无字距、无大写强制 | `.section-kicker` |
| 首页 Hero 说明 | 14px / 400，行高 1.8 | `.home-hero-copy > p` | 卡片/说明 12px 体系 | `style.css` |
| 卡片标题（菜谱卡） | 14px / 700 | `.recipe-card-title strong` | 约 12–14px（V2 卡片为 flex 行） | `recipes.jsx` `.recipe-card` |
| 卡片正文/元信息 | 10px | `.recipe-card-meta`、`.video-library-meta` | 11–12px | `.recipe-card`、`.device-card` |
| 统计数字 | 24px / 400 DM Mono | `.admin-stats-panel strong` | 未设独立统计卡（V2 无管理区统计面板） | — |
| 徽章 Badge | 10px DM Mono（基础），padding 4px 7px，radius 4px | `.badge`（`styles.css`） | 10px / 500，高 24px，padding 5px 9px，radius 5px | `.badge`（`components.jsx:33`） |
| 表格表头 | 9px / 400 DM Mono | `.process-library-head`、`.dispatch-step-row` | 表格为 11–12px 无 mono | `style.css` `table` |
| 按钮 | 基础 11px / 700；管理区 12px / 650；首页主按钮 12px / 700 | `.btn` / `.btn.primary` / `.home-start` | 12px / 600 | `.button` |
| 侧栏导航 | 12px 级（截图对照） | `.nav-item` | 12px 级 | `.nav-item` |

**结论**：字体是旧版与 V2 最直观的差异源之一（旧版标题更重、更窄，数字/表头/徽章使用等宽字形；V2 全部为雅黑体系并统一放大到 12px 正文）。

### 1.4 壳层尺寸规范（1440 视口实测）

| 部件 | 旧版 | 旧版来源 | V2 | V2 来源 |
| --- | --- | --- | --- | --- |
| 顶栏 `.topbar` | 高 72px，`padding:0 30px 0 25px`，`position:fixed`，底边框 `1px solid var(--line)` | `styles.css`；`unified.css:15` 覆盖边框色/阴影 | 高 74px，`padding:0 30px`，`gap:20px` | `style.css` |
| 品牌 mark | 34×34，radius 9px，底 `#1b5cff`（unified 后按主题） | `.brand-mark` | 37×37，radius 10px | `.brand-mark` |
| 品牌文字 | `.brand-name` 15px / 800；`.brand-sub` 9px DM Mono 字距 `.11em`（大写英文副标） | `styles.css` | `.brand strong` 17px；副标为动态 `current.section`/首页文案，12px 级 | `main.jsx:196` |
| 侧栏 `.sidebar` | 宽 220px，`top:72px`，`padding:26px 12px 18px`；`bottom` 贴底 | `unified.css:18`（基础 `styles.css` 的 238px/26px 13px 被覆盖） | 宽 220px，`padding:21px 12px 18px` | `style.css` |
| 主内容 `.main-content` | `margin-left:220px; width:calc(100% - 220px); padding:100px 32px 40px` | `unified.css:25` | `margin-left:220px; width:calc(100% - 220px)` 实测 1220；`padding:100px 32px 22px` | `style.css` |
| 首页主内容 | 无左边距，hero 起点 x=32、宽 1376（即 `padding:0 32px`） | 实测 |  `.main-content` 1400 宽（`max-width:1400; margin:0 20px`），hero 1304×474，`padding:108px 48px 24px` | `style.css` 首页规则 |
| 面包屑 `.breadcrumb` | y=100，高 20，字号 10px 级灰色，位于 page-header 上方 | `components/Breadcrumb.tsx` | y≈100（`main.jsx:206`），高 20 | `.breadcrumb` |
| 页面头部 `.page-header` | 1156×113（y=138~251）：eyebrow 14 + h1 39 + 描述 23；右侧 `.header-actions` 高 40 | `.page-header` | `.page-heading` 1156×107：kicker 14 + h1 36 + p 22；下内边距 18 | `main.jsx:207` |
| 页面底部 `.page-footer` | 旧版无独立页脚（以 sidebar-bottom 承载状态） | — | 有 `.page-footer`（`main.jsx:222`） | V2 新增 |
| 旧版 `body` 最小宽度 | `min-width:1100px`（桌面优先） | `styles.css` | 无全局 min-width，有 1150/900/650 断点 | 差异：旧版断言桌面最小宽度 |

### 1.5 通用组件规范

| 组件 | 旧版样式（实测或源规则） | 旧版来源 | V2 对应 | 差异 |
| --- | --- | --- | --- | --- |
| 卡片（基础） | `background:#fff; border:1px solid var(--line); border-radius:12px; padding:20px; box-shadow:0 4px 18px rgba(30,57,85,.045)` | `unified.css:30` | `.card` radius 18px、padding 23px、`border:1px solid rgb(226,232,240)`、shadow `0 4px 18px rgba(30,57,85,.04)` | 旧基础卡 12px 圆角 20px 内边距；管理区/用户区重设计卡 18px |
| 卡片（管理区/用户区重设计） | `border-radius:18px; padding:20px; box-shadow:0 14px 38px rgba(30,57,85,.08)`（管理）；用户区 `border:1px solid #e7e2da; box-shadow:0 14px 38px rgba(76,61,43,.08)` | `admin-redesign.css` / `user-redesign.css`；实测 `.device-library-card` 571×301 padding 17px、`.execution-task-setup` padding 20px | 统一 `.card` 18px / padding 23px | V2 内边距偏大 3px，阴影偏浅（V2 多为 `.card` 的 4% alpha） |
| 主按钮（管理区） | 高 40px，padding 0 16px，radius 9px，12px/650，`#2563eb`，shadow `0 8px 19px rgba(37,99,235,.2)`；hover `#1d4ed8` | `.btn.primary`；实测 | `.button.primary` 高 38px，padding 9px 14px，radius 7px，12px/600，`#2563eb`，无阴影；hover `#194da9` | V2 按钮矮 2px、圆角小 2px、无蓝色投影 |
| 主按钮（用户区） | `#d85a30`，hover `#bf4723`，radius 9px，高 40px（`execution.css` select 36px 等局部规则） | `user-redesign.css` | `.button.primary` 用户区 `#d85a30` + 阴影 `0 8px 19px #b54c271c`，高 38px、radius 7px | 近似；尺寸与圆角略小 |
| 首页主按钮 `.home-start` | 高 46px，padding 0 18px，radius 8px，12px/700，`#d85a30`，shadow `0 8px 19px rgba(181,76,39,.2)`；hover 上浮 2px | `home-redesign.css:65-83`；实测 134×46 | `.button.warm`：padding 13px 18px（自然高约 41px），radius 7px，12px/600，`#d85a30` | 缺固定 46px 高度与上浮交互 |
| 次按钮 | `.btn.secondary` 白底、边框 `#d9e2ed`、文字 `#58739b`（旧基础）；管理区 radius 9px 高 40 | `styles.css` | `.button.secondary` 高 38px、radius 7px、`#607b9b` | 尺寸差异同上 |
| 输入框/下拉 | 高 36px（`processing-select-label select` 342×36、radius 6px、11px、border `1px solid #cdd8e2`）；`execution.css` select 高 36px；`video-bind select` 高 31px、10px、radius 5px | `styles.css`；实测 | 表单控件 38px 级、radius 7px、12px；`filter-bar` 控件 34px 级 | 旧版 36px / 11px / radius 6 是流程页基准 |
| 徽章 Badge | 基础：`font:10px 'DM Mono'; padding:4px 7px; border-radius:4px` | `styles.css` | `.badge`：高 24px，padding 5px 9px，radius 5px，10px/500，无 mono | 高度/圆角/mono 差异 |
| 搜索框 | `.recipe-search` 245×34（recipe 页）；`.process-library-search`；统一 `focus-within` 蓝色描边 `#7999d5` + `0 0 0 3px #edf3ff` | `styles.css` | `.filter-bar` 内控件 + 全局 `focus-visible` 3px `#8db0ed` | V2 搜索框样式统一但高度略不同 |
| Modal | 基础 modal 遮罩 + 白卡（radius 18px 级，`max-width` 断点 650px） | `styles.css` / `components/UI.tsx` | `UI Modal` + `ConfirmDialog`（`components.jsx:52,77`），有统一 `ui-modal-*` 类 | 旧 modal 内部表单有 `.recipe-editor-form` 专用样式；V2 为通用 `editor-modal` |
| ConfirmDialog | `.confirm-dialog-*`（`components/ConfirmDialog.tsx`） | `styles.css` | `ConfirmDialog`（`components.jsx:77`） | 逻辑等价，样式类不同 |
| 面包屑 | `.breadcrumb` 10px 灰、分隔符 `›`，位于主内容顶部 | `components/Breadcrumb.tsx` | 同结构 | V2 面包屑三项：首页 › section › title |
| 进度条 | `ProgressIndicator.tsx`（26 行，进度 + 当前阶段文案） | — | `Progress`（`components.jsx:86`）+ `<progress>` | 结构近似 |
| 统计卡 | 管理区：5 等分 `admin-stats-panel` 1156×84，数值 24px DM Mono；设备页 `device-monitor` 4 等分 280×56，小卡 radius 14px padding 14px 16px | `admin-redesign.css`；实测 | 首页 `StatCard` 316×116，radius 12px，padding 20px，图标在右 | 旧统计卡更矮更紧凑 |
| 空状态 | `processing-empty-large`（工艺查询空态） | `styles.css` | `Empty` / `EmptyState` | 文案与结构可映射 |

### 1.6 交互状态

- 旧版按钮 hover：`.btn.primary:hover { background:#1047d7 }`（基础层）；管理区 hover `#1d4ed8`；用户区 hover `#bf4723`；次按钮 hover 边框/文字变主色；首页 `.home-start:hover` 上浮 2px 并加深阴影（`home-redesign.css:81`）。
- 旧版输入焦点：表单控件 `border-color` 变蓝 + `box-shadow:0 0 0 3px #edf3ff`（`.recipe-search`、`.processing-select-label select`、`.cooking-composer input`、`.recipe-editor-form *` 等）；图谱画布 `focus-visible` 为 `2px solid #1b5cff`。
- 旧版未发现全局统一 `:focus-visible` 规则；V2 已建立全局 `outline:3px solid #8db0ed; outline-offset:3px`（`style.css:19`）与暖色覆盖 `#ddad72`（`style.css:466`）。**V2 的焦点样式应保留，旧版没有更强的规范可还原。**
- 旧版 `.nav-item.active`：带左侧高亮条与主色文字（截图可见）；V2 `.nav-item.active` 同样有高亮，具体色随 `--primary`。
- 旧版按钮/卡片过渡：未在旧 CSS 中提取到统一 `transition` token；不推测。

### 1.7 响应式断点

| 文件 | 旧版断点声明 |
| --- | --- |
| `styles.css` | `1250px`(3)、`1100px`(2)、`1000px`、`900px`(11)、`850px`、`760px`(2)、`700px`、`650px`(3)、`620px`、`600px`、`560px`、`480px` |
| `styles/unified.css` | `1200px`、`900px`、`850px`、`760px`、`560px`、`480px`；760px 下侧栏变横向 57px 条、topbar 64px、`.main-content` 顶部 padding 143px |
| `styles/home-redesign.css` | `min-width:1600px`、`1200px`、`900px`、`760px`、`480px` |
| `styles/admin-redesign.css` | `760px` |
| `styles/user-redesign.css` | `760px` |
| `styles/execution.css` | `850px`、`560px` |
| `styles/external-graph.css` | `650px` |
| V2 `style.css` | `min-width:1600px`、`1150px`、`900px`、`760px`、`650px`；另有 `reduced-motion` 覆盖 |

旧版首页关键断点行为（`home-redesign.css`）：1200px 收窄 hero 列与间距；900px hero 改单列；760px 工作区卡片单列、标题缩小；480px 进一步压缩内边距。V2 在 900px 以下把 hero 改单列、`stat-grid` 变 2 列（`style.css:348,355`），与旧版方向一致。

### 1.8 旧版明确不存在的规范（不得虚构）

- **无深色模式**：旧版所有 CSS 无 `prefers-color-scheme: dark` 媒体查询；V2 `style.css` 中存在深色相关规则（本轮不要求删除，保持 V2 现状即可，不作为视觉对齐项）。
- 无设计 token 文件（无 JSON/Figma 变量），全部为 CSS 变量 + 硬编码。
- 无本地字体文件：字体来自 Google Fonts `@import`（离线环境会回退 `ui-sans-serif`）。V2 若不能联网，不应强行引用远程 Google Fonts；应使用本机字体回退方案（见 §11 结论与 `V2-11_IMPLEMENTATION_PLAN.md`）。

### 1.9 最终范围对本规范的约束（2026-12-17 追加）

> 依据用户《V2-11 核心需求范围最终确认》，以下为**最终口径**，覆盖此前口头/报告中不一致之处：
>
> 1. 业务菜谱**只保留旧项目 53 道**（数据源 `D:/work/cooking-code/20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_*_graph.json`，核验为 53 个文件）。菜谱库、所有选择器、视频关联、流程查询、工艺查询均只能选择这 53 道；其余菜谱备份后归档/隐藏，不物理删除。
> 2. 三项核心资产必须重点实现：**A 知识图谱**（53 道全部可查看，恢复旧版分层图谱节点/关系/层级/展开/缩放/拖动/重置/全屏，同时保留 V2 投影能力且不丢失真实数据）；**B 标准工艺文件**（53 道范围，恢复旧版元信息/步骤/设备类型/版本/BTBU 与美的工艺；6 道缺失工艺优先用旧版文件与中间产物恢复，无法恢复明确标记，不伪造）；**C 设备执行函数**（恢复函数名称/说明/调用参数/执行顺序、菜谱工艺与设备函数对应关系、不支持项与警告、两类设备内容；保留真实 Adapter/Compiler；未连接设备时只展示执行方案）。
> 3. 管理功能区**完整恢复**：菜谱库（仅 53 道）、视频库（样本/卡片/上传/绑定/预览）、工艺文件库（跨菜谱列表/搜索/状态/详情）、设备库（展示/能力/管理界面）。保留 V2 的审核、版本、四层资产等真实功能。
> 4. 用户功能区**必须实现**：视频转菜谱、流程查询、工艺查询、执行中心（旧版布局/区块/流程/交互 + V2 真实数据/API）。
> 5. **例外**：智能问答、烹饪大师复刻本轮只保留接入接口（页面入口、路由、API 接入位置、扩展结构），不开发实际业务能力，不用模拟结果冒充真实能力。
> 6. 旧版为唯一视觉基准，优先复用旧 CSS/组件/布局；V2 新增功能以不破坏旧版视觉为原则融入。
> 7. 本轮仍只分析与制定方案，**不修改代码、数据库、配置**。

---

## 2. 旧版逐页布局说明（1440×900 实测）

> 除特别说明外，尺寸为 `getBoundingClientRect()` 四舍五入值；颜色/字号/圆角来自 computed style。旧版页面均无数据真实性约束（多为种子/模拟数据），这里只记录**布局与视觉结构**。

### 2.1 首页（`pages/Home/index.tsx` + `components/Home/*` + `HomeDashboard`）

整体：无侧栏；主内容横向 `padding:0 32px`（hero 起点 x=32，宽 1376）。自上而下 4 个区块，块间距 34px（`.home-section { margin:0 0 34px }`）。

| 区块 | 旧版结构 | 关键尺寸/样式（实测或源规则） |
| --- | --- | --- |
| 1. Hero 区 `.home-hero`（容器 `.home-hero-v2`） | 左文案 + 右任务日志两栏 | 1376×431；`grid-template-columns:830px 370px; gap:70px; padding:52px; border-radius:26px; border:1px solid #e7e2da; box-shadow:0 22px 70px rgba(76,61,43,.08)`；暖色三段渐变底 + 右上装饰圆环（`::before`） |
| Hero 左文案 | eyebrow `CULINARY MASTER / WORKSPACE` → h1 `把好味道，变成可执行的流程。`（`em` 为暖橙）→ 说明 1 行 → 主按钮 `home-start` 一键启动服务 → `home-ready-pill` 就绪胶囊 → `<details>` 查看服务明细 + 服务状态点 | eyebrow 11px/700 字距 .13em 暖橙；h1 64px/760，`width:630` 两行（630×150）；说明 14px 行高 1.8；`.home-start` 134×46、radius 8px、12px/700、`#d85a30`、投影 `0 8px 19px rgba(181,76,39,.2)`；`home-ready-pill` 116×14 |
| Hero 右栏 `TaskLogCard` `.home-task-log` | 标题 `任务日志` + 右侧 `最近 N 条`；列表（空态“暂无执行记录”，每行：任务名 + 状态/时间）；底部 `共 N 条任务记录 LOCAL TASK STREAM` | 370×297；`padding:21px 21px 15px; border-radius:18px; background:rgba(255,255,255,.92); border:1px solid rgba(231,226,218,.9); box-shadow:0 14px 38px rgba(76,61,43,.09)` |
| 2. 工作区域 `.home-section` | 区块标题 `WORKSPACE`/`选择工作区域` + 2 张 `NumberCard` | 区块 1376×269；标题下 17px 间距；`.home-number-grid` 2 列 `679.5+679.5 gap:17`；卡片 680×195，`border-radius:18px; border:1px solid #e7e2da; padding:22px 25px 20px`；左卡桃色 `.peach`、右卡鼠尾草绿 `.sage`；左上角 `01`/`02` 序号，标题，说明，右下箭头 |
| 3. 工作台概览 `HomeDashboard` | 区块标题 `WORKSPACE OVERVIEW`/`工作台概览`；`ResourceGrid` 6 张资源统计卡（菜谱数量/视频数量/精细化菜谱/工艺文件/设备数量/任务数量）3 列×2 行；其下 `StatusStrip` 4 格（Python 后端/智能处理/执行中的任务/在线设备）；底部环境说明 `Python 服务用于菜谱细化与工艺图谱，数据保存在当前浏览器。` | `.home-resource-grid` `3 列 434.7px gap:10px`；`.home-resource-card` 435×134，radius 12px，`padding:16px`，`border:1px solid #eee9e1`，白底无阴影；`.home-status-strip` 1324×58，4 列均分 `325px gap:8px`；环境说明 12px 灰 |
| 4.（旧版仅此三块） | — | — |

**旧版首页响应式**：1200px 缩小间距与 h1；900px Hero 单列、资源卡 2 列、工作区卡单列；760px 进一步压缩；480px 标题与内边距再缩小。

**与 V2 当前实现的主要差异（详见 §5）**：V2 首页 hero 为 1304×474、`h1 66px/700`、按钮 `.button.warm`（padding 13px 18px、无固定 46px 高）、右栏为静态“一份菜谱的工作流程”三步卡（旧为任务日志）；工作区卡片 `portal-card` 642×241（旧 680×195）；资源区仅 4 张 `stat-card` 316×116 单行（旧 6 张 3×2 + 状态条 4 格 + 环境说明）；V2 另有 `recent-activity` “最近处理结果”卡（旧版无）；V2 无“一键启动服务”及其本地服务插件。

### 2.2 菜谱库（`pages/Admin/RecipeLibrary/index.tsx`，143 行）

| 区域 | 旧版布局 | 关键尺寸/样式 |
| --- | --- | --- |
| 页面头部 `PageHeader` | eyebrow `RECIPE LIBRARY / 05` + h1 `菜谱库` + 描述；右侧 actions：`批量导入`（次按钮）+ `新增菜谱`（主按钮） | 1156×113；h1 34px/760；按钮高 40px、radius 9px、12px/650；主按钮 `#2563eb` |
| 统计面板 `.admin-stats-panel` | 5 张统计卡：总菜谱数 / 已就绪 / 草稿 / 分类数 / 已精细化（数值 + 标签） | 1156×84；5 等分 222px，gap 12；数值 24px DM Mono；卡片浅底细边 |
| 工具条 `.recipe-library-toolbar` | 左：`全部菜谱` + Badge `4 / 4 条` + hint；右：菜系分类 select（125×34）+ 搜索框 `搜索菜谱名称或分类`（245×34） | 1156×88；白底 radius 10px；`padding:14px 17px`；border `1px solid #dce5ef`；控件高 34px |
| 卡片网格 `.recipe-library-grid` | 3 列卡片 | 1156×675；3 列 `375.3px gap:15px` |
| 菜谱卡 `.recipe-library-card` | 上：封面 `.recipe-card-image`（154px 高，分类角标绝对定位左下，无图显示“暂无图片”）；下：标题 + 右侧 chevron、meta `N 种食材 / N 步`、两行状态小点（就绪/精细化等）+ `ID: dish_…`、底部 `编辑`/`删除` 小按钮 | 375×330；radius 12px；`border:1px solid #dce5ef`；shadow `0 4px 18px rgba(30,57,85,.043)`；封面 373×154；body 373×133；标题 14px/700 `#173655`；meta 10px `#75869d`；小按钮 54×27、radius 4px、9px；分类角标位于图上 |
| 菜谱详情（`RecipeDetail`） | `.recipe-detail-back`（返回菜谱库 + 面包屑，1156×15）→ PageHeader（eyebrow `RECIPE DETAIL / LIBRARY` + 名称 + Badge 状态）→ `.recipe-detail-hero` 两栏（左封面 260×188，右 kicker `RECIPE RESOURCE` + h2 25px + 说明 + 4 项 facts：食材/基础步骤/精细化步骤/工艺步骤）→ `.recipe-detail-actions`（编辑菜谱/删除菜谱）→ `.recipe-detail-grid` 2 列卡片：食材信息（`.recipe-ingredient-row` 名称/用量/类别，每行 32px）、烹饪步骤（`.recipe-step-line` 43px）、已保存的精细化步骤、`RecipeGraphPanel` 烹饪流程图谱（SVG 卡 + 放大 Modal） | hero 1156×228，`grid-template-columns:260px 831px; gap:25px`；facts 行 gap `12px 22px`；grid 2 列 570.5+570.5 gap 15；卡片 571×368；h2 31px 高；操作行高 40 |
| 菜谱编辑/新增 Modal | 虚线导入面板（`.recipe-import-panel` + 选择文件）+ 名称、分类、食材清单、烹饪步骤文本域；提交按钮 | 居中弹窗，断点 650px 下内边距缩小 |
| 旧版被排除内容 | 编辑弹窗中 `processing` 状态显示 `AI 优化处理中…`（模拟）；`recipeImages` 仅宫保鸡丁/西红柿炒鸡蛋两张图 | 不得在 V2 中复现模拟处理状态 |

**V2 当前实现**：无统计面板；无菜系下拉；筛选条 `.filter-bar` 含搜索/分类/标签/生命周期/工艺新鲜度/显示已删除/刷新（V2 自有真实筛选，需保留或收进工具条）；卡片网格 2 列 `547px`，卡片 547×125 仅显示名称/分类·第 N 版/Badge/逻辑删除按钮，无封面、无食材步骤数、无 ID、无编辑按钮（编辑在详情内）；详情为资本条 + 四层 `StepLayers` + `RefineComparison` + `RecipeGraphPanel`。

### 2.3 视频库（`pages/Admin/VideoLibrary/index.tsx`，91 行）

| 区域 | 旧版布局 | 关键尺寸/样式 |
| --- | --- | --- |
| 页面头部 | eyebrow `VIDEO LIBRARY / 02` + h1 `视频库` + 描述；右侧 `上传视频` 主按钮 | 与菜谱库同规格 PageHeader |
| 工具条 `.video-library-toolbar` | 左：`视频资产` + Badge `4 条` + hint；右侧：`搜索视频或菜谱` 搜索框 | 1156×88；白底 radius 10px；`padding:14px 17px` |
| 卡片网格 `.video-library-grid` | 2 列卡片 | 1156×361；`570.5px 570.5px gap:15px` |
| 视频卡 `.video-library-card` | 左：`.video-thumb` 220×143 深色底 `#13243b`、radius 7px、居中播放圆钮，`<video poster>` 可用时显示画面；右：标题 + `样本` Badge；meta `00:51 · 已绑定：宫保鸡丁`；`video-card-analysis` 识别进度行（**模拟，排除**）；`video-bind` 下拉 `选择此视频对应的菜谱`（286×31，10px，radius 5px）；底部删除按钮（31×31 浅红底 `#fff7f7`、红字） | 卡 571×173；`grid-template-columns:220px 304.5px; gap:16px; padding:14px; border-radius:18px`；标题 13px/700 `#173655`；meta 10px `#8a98aa` |
| 视频预览 Modal | `video-preview-modal` + 播放器 + `video-analysis-status` + `video-detection-grid`（切肉 96% / 调味 92% / 翻炒 94%，**模拟，排除**） | 弹窗内两栏信息 + 播放器 |
| 旧版数据来源（只读参考） | `services/videoStore.ts` 用 `mock/pipeline` 的 4 个菜谱生成 4 条样本：宫保鸡丁、西红柿炒鸡蛋、酸辣土豆肉丝、青椒炒肉丝；仅前两者有真实 mp4（`public/videos/kung-pao-chicken.mp4`、`tomato-eggs.mp4`）与两张菜品图；本地视频存 `URL.createObjectURL`，刷新失效 | V2 不能恢复 localStorage 与 Blob URL 语义；必须改为后端资产存储 |

**V2 当前实现**：**整页缺失**（无 `/api/videos` 路由；`video_recipe_link` 表存在但 0 行）。按最终范围需恢复为真实功能（见实现计划）。

### 2.4 工艺文件库（`pages/Admin/ProcessLibrary/index.tsx`，261 行）

**列表态**

| 区域 | 旧版布局 | 关键尺寸/样式 |
| --- | --- | --- |
| 页面头部 | eyebrow `PROCESS LIBRARY` + h1 `工艺文件库` + 描述 + Badge `N 个工艺文件` | 同规格 PageHeader |
| 工具条 `.process-library-toolbar` | `工艺文件列表` + hint + `搜索菜谱、设备或工艺文件` 搜索框 | 1156×65；白底 radius 10px；`padding:14px 17px` |
| 表格卡 `.process-library-table-card` | 7 列：文件编号 / 菜谱 / 设备 / 版本 / 创建时间 / 状态 / 操作；表头 `.process-library-head` 浅底 `#f5f8fb`；行 `.process-library-row` 最小宽 1040、行高 42；`process-file-name` 图标 + 名称 + `来源 · N 步`；状态 Badge；操作列 `查看`/`下载`/`删除` 小按钮 | 卡 1156×339，radius 18px，padding 0；表格文字 9px DM Mono（表头/元信息）；行底 `#f5f8fb`；行操作按钮 34×25 radius 4px 9px |
| 交互 | 点击行/查看进入详情态；删除有确认弹窗；下载文件 | 单页内列表态↔详情态切换 |

**详情态**

| 区域 | 旧版布局 | 关键尺寸/样式 |
| --- | --- | --- |
| 返回行 `.process-detail-back` | 返回工艺文件库 + 面包屑 | 1156×15，10px `#8998ab`，gap 14 |
| 元信息卡 `.process-detail-meta` | 4 卡：来源菜谱 / 关联设备 / 工艺版本 / 当前状态 | 4 等分 281.5px gap 10；高 61 |
| 操作行 `.process-detail-actions` | 下载工艺文件 / 发布版本 / 归档版本 / 删除文件 | 高 40，gap 9 |
| 图谱卡 `ProcessGraphCard` | `COOKING GRAPH` 烹饪流程图谱 + Badge `L0-L4` + `DynamicProcessGraph`（可展开/收回 L0–L4 节点 SVG） | 卡 1156×186 起（内容展开后更高）；`padding:20px` radius 18px |
| 版本卡 `.process-version-card` | `版本管理` 列表：版本名/时间·步数/状态 Badge/`加载版本` 按钮 | 1156×149；列表行 1114×51、radius 6px、`backgroundColor:#f2f6ff`（选中或当前项），gap 12 |
| 详情网格 `.process-detail-grid` | 1 列（1156）卡片：工艺步骤列表 `process-refined-list`（序号 25×25 浅蓝底 DM Mono）+ 设备执行分支：Midea 分支 `MideaWorkflowViewer`（`.midea-workflow-list > li` 渐变底、radius 7px）+ 执行文件原文；robot 分支 `ProcessFileViewer` 原始函数列表 + 深色终端块 `process-content-code`（`#15243a`、`#c8d8ed`、10px DM Mono、radius 6px、padding 15px 17px） | grid gap 15；步骤序号 25×25 radius 5 |

**V2 当前实现**：`files` 页仅“选择当前菜谱 → 标准工艺文件卡（result-strip + `StepLayers` 四层步骤树 + 可展开 `ProcessTree`/关联图谱）+ 资产版本记录卡（查询版本 → 三列表格：资产类型/状态/版本与文件+下载）”。缺跨菜谱列表/搜索/状态/详情页、缺元信息 4 卡、缺发布/归档/删除操作、缺 L0–L4 图谱、缺版本切换加载、缺设备执行函数展示（仅有 `SavedDeviceProcesses` 内嵌在执行上下文的 `DeviceProcessViewer`）。

### 2.5 设备库（`pages/Admin/DeviceLibrary/index.tsx`，83 行）

| 区域 | 旧版布局 | 关键尺寸/样式 |
| --- | --- | --- |
| 页面头部 | eyebrow `DEVICE LIBRARY / 03` + h1 `设备库` + 描述；右侧 `新增设备` 主按钮 | 同规格 PageHeader |
| 工具条 `.recipe-library-toolbar`（复用类名） | `设备资产 · N 台 · 在线 X` + hint；右侧 `SearchBox` `搜索名称、类型或能力` | 1156×65（实测）；白底 radius 10px；`padding:14px 17px` |
| 监控条 `.device-monitor` | 4 张小卡：在线设备 / 忙碌设备 / 维护设备 / 能力标识（`在 线/忙碌/维护` 为模拟状态，**排除**） | 1156×56；4 等分 280×56、gap 12；`radius:14px; padding:14px 16px; font-size:10px; border:1px solid #e2e8f0; box-shadow:0 14px 38px rgba(30,57,85,.08)` |
| 说明行 `.device-library-note` | 一行数据说明文字 | 1156×16 |
| 卡片网格 `.device-library-grid` | 2 列卡片 | 1156×301；`570.5px 570.5px gap:15px` |
| 设备卡 `.device-library-card` | 顶部：42px 圆角图标（浅蓝底 `#e9f1fd`、主色图标、radius 10px）+ h2 名称 + `类型 · 类别` 副标 + 状态 Badge；`device-runtime-state` 运行状态条 + 温度（**模拟，排除**）；`device-library-capabilities` 能力 Badge 组（取料/翻炒/装盘/蒸制/烘烤/保温/`BtbuCookingDeviceAPI` 等）；`device-library-id` `ID: …`；底部 `编辑`/`删除` 按钮 | 卡 571×301，`padding:17px; radius:18px; border:1px solid #e2e8f0; box-shadow:0 14px 38px rgba(30,57,85,.08)`；图标 42×42；能力区 535×59；ID 535×12；按钮 80×40 |
| 设备编辑 Modal | 表单：名称、类型、类别（select）、状态（select）、能力（textarea） | 居中弹窗 |
| 旧版数据来源（只读参考） | `deviceStore` 种子：BTBU 烹饪机械臂-01（`btbu`）、美的微蒸烤一体机-01（`midea`）等；为本地种子数据 | V2 设备实际来自 `/api/devices`：`btbu_robot`（北工商炒菜机器人）、`midea_steam_roast`（美的蒸烤设备） |

**V2 当前实现**：`devices` 页 2 张 `.device-card`（568×526，padding 26）显示“适配能力已接入”Badge、`h2` 设备名、描述、`device-facts`（工艺生成/菜谱适配/真实设备）+ 前往执行中心按钮 + 底部说明；无监控条、无设备图标、无类型/类别、无能力 Badge、无 ID、无新增/编辑/删除、无搜索。V2 设备名称与旧版种子不同（以 V2 真实 API 为准，不硬改设备真实名称）。

### 2.6 视频转菜谱（`pages/User/VideoToRecipe/index.tsx` 48 行 + `pages/PagesPipeline.tsx` `Replication` 86–321 行）

> 旧版用户导航项名为“烹饪大师复刻”（`video-to-recipe`），页头 eyebrow `VIDEO REPLICATION / 01`，标题“烹饪大师复刻”。**最终范围特别说明**：本轮“视频转菜谱”必须参照旧版布局真正实现；“烹饪大师复刻”只保留接入接口。两者在旧版共用同一页面/组件，方案中必须拆分为独立路由与能力边界（见 §8、§11 与实现计划）。下表记录旧版该页面整体布局。

| 区域 | 旧版布局 | 关键尺寸/样式 |
| --- | --- | --- |
| 页面外层 `.user-processing-page.user-video-to-recipe` | 顶部 `processing-select-label` 选择参考视频（下拉：`按菜谱继续，不选择视频` + 视频列表）→ `Replication` 主体 → 可选 `ResultComparison` → `WorkflowNavigation`（下一步：生成流程图） | 主区宽 1156（`main-content` padding 100 32 40，用户区底色 `#faf8f4`） |
| 顶部 PageHeader | eyebrow `VIDEO REPLICATION / 01` + 标题 + 描述 + 右侧 Badge（4 个真实案例） | 同用户区 PageHeader（34px/760 h1，暖色 eyebrow） |
| 菜谱样本条 `.replica-dish-strip` | 左标签块 `01 菜谱视频样本`（175px）+ 右侧 4 张 `replica-dish-card` 缩略卡（NO./分类/菜名/可播放或“无视频”）横向排列 | 1156×147；`grid-template-columns:175px 937px; gap:14px; padding:14px; radius:9px; background:#fff`；单卡 228×117、radius 14px、桃色底 `#faece7`、padding 6px |
| 工作区 `.replica-workspace` | 左视频面板 + 右结果面板 | 1156×881；`grid-template-columns:369.72px 770.28px; gap:16px`（源 `minmax(330px,.72fr) minmax(590px,1.5fr)`） |
| 左 `.replica-video-panel` | 视频播放区（`replica-video-wrap` 328×355 深底 `#121d2d` radius 7px）+ 3 格元数据（时长/来源/绑定）+ 来源注记；上传本地视频 | 卡 370×881、radius 18px、padding 20px、白底 + 暖阴影 |
| 右 `.recipe-result.replica-result-panel` | 工具条（tabs 简单菜谱/精细化菜谱 + 暂停/放大/全屏按钮）→ `replica-result-grid` 两栏：左索引 `replica-recipe-index`（事实 + 食材 chips），右步骤列表；下方操作行 `replica-result-actions`（生成精细化菜谱/保存精细化菜谱/生成外部工艺文件）；底部 `parse-status` 处理说明卡 | 卡 770×881、radius 18px、padding 20px；结果网格 728×606，`grid-template-columns:205px 523.28px`；索引 padding `18px 17px 12px 0` |
| `ResultComparison` `.processing-comparison` | 原步骤 vs 精细化步骤前后对照 | 表格/双栏对照布局 |
| 旧版被排除内容 | 解析进度、SSE 模拟识别、自动保存到 localStorage、按 4 个 mock 案例生成 | 不恢复；需用 V2 真实接口（视频资产、任务、菜谱资产） |

**V2 当前实现**：无该页。用户导航为 `compile 菜谱录入` 代替，页面为表单录入 + 任务进度 + `RecipeImportPanel` 批量导入（V2 真实能力，保留）。

### 2.7 流程查询（`pages/User/RecipeToGraph/index.tsx`，151 行）

| 区域 | 旧版布局 | 关键尺寸/样式 |
| --- | --- | --- |
| 页面外层 `.user-processing-page` | PageHeader（`PROCESS GRAPH / 02`，标题“流程查询”）→ `processing-layout-graph`（1 列）→ 输入卡 → `GraphViewer` → `processing-output-summary` → `WorkflowNavigation` | 主区 1156；布局高度 806（含卡片） |
| 输入卡 `.processing-control-panel.r2g-input-card` | 白卡内两栏：左 `r2g-input-left`（菜谱下拉 342×36 → `上传 / 新建菜谱` 按钮 + 批量导入 → `processing-recipe-summary` 摘要（342×109，底 `#f8fafc` radius 7）→ `生成流程图` 主按钮 → `ProgressIndicator`）；右 `r2g-input-right`（`RecipeDisplay` 可折叠菜谱输入卡：名称/分类 + 食材与步骤两栏） | 卡 1156×439、radius 18px、padding 20px；`r2g-input-grid` `341.94px 754.06px gap:18px`；select 高 36px/radius 6/11px；右卡 `processing-recipe` 754×331、radius 7px |
| 图谱查看器 `GraphViewer` `.processing-viewer.processing-graph-viewer` | 头部：`KNOWLEDGE GRAPH` + 菜名 + `Graph ID`；工具行：缩小/百分比/放大/`放大查看`/`下载 SVG`；画布 `.processing-graph-canvas` 点击打开 lightbox `r2g-lightbox`（滚轮缩放 0.5–5、拖拽平移、Esc 关闭、点击遮罩关闭）；空态 `processing-empty` | 查看器 1156×351；header 高 69、padding 16px 18px；工具按钮 33×30、radius 5px、10px；卡 radius 9px、`border:1px solid #dce5ef` |
| 输出摘要 `.processing-output-summary` | `PIPELINE OUTPUT` 指标行（节点/关系等） | 小号指标条 |
| 下一步 `WorkflowNavigation` | 下一步：工艺查询（对应 V2 的 4 步 workflow-nav） | — |

**V2 当前实现**：`graph` 页 = `context-bar`（当前菜谱下拉 + 刷新）→ `Card 菜谱知识图谱`（右上“更新本地图谱”）→ `GraphSummary`（按实体类型分组统计 + 表格）+ `LayerGraph`（`graph-viewer` 1108×532、radius 14；`graph-stage` 高 430；工具含缩小/百分比/放大/复位/下载矢量图/全屏查看 + 节点关系明细折叠）+ 4 步 `workflow-nav`。缺左侧输入卡与 `RecipeDisplay`、缺旧版 1 列“控制卡 + 图谱卡”结构、缺 `PIPELINE OUTPUT` 摘要；图谱非分层（实测 `dish_冬笋炒肉丝` 仅 15/68 个节点带 layer，渲染为通用类型分组）。

### 2.8 工艺查询（`pages/User/RecipeToProcess/index.tsx`，133 行）

| 区域 | 旧版布局 | 关键尺寸/样式 |
| --- | --- | --- |
| 页面外层 | PageHeader（`PROCESS FILE / 03`，标题“工艺查询”）→ `processing-layout-process` → 输入卡 `r2p-input-card` → 结果查看器 → 空态 → 输出摘要 | 同用户区页面结构 |
| 输入卡 | 两栏：左 `r2p-input-left`（菜谱 select + 设备 select（`名称 · DEVICE_TYPE_LABELS`）+ `processing-recipe-summary` + `生成工艺文件` 主按钮 + `ProgressIndicator`）；右 `RecipeDisplay` 工艺输入 | 与流程查询输入卡同规格（两栏、白卡 1156、padding 20、radius 18） |
| 结果区 | robot 分支 `ProcessFileViewer`：header/title/警告/调用列表/原文 `<pre>`；midea 分支 `MideaWorkflowViewer`（`midea-workflow-list` 渐变底条目、`dl` 字段）；空态 `processing-empty-large` | 查看器白卡 + 终端块 |
| 输出摘要 `.processing-output-summary` | 版本 / 步骤 / 状态 | — |

**V2 当前实现**：`process` 页 = `context-bar`（菜谱选择）+ `Card 标准工艺流程`（result-strip：名称/Badge/查询或更新工艺/下载工艺文件/前往执行中心 + `StepLayers` 四层步骤树 + 可展开 ProcessTree/关联图谱 + `SavedDeviceProcesses`）。缺设备选择、缺独立“生成工艺文件”输入卡、缺 `ProcessFileViewer`/`MideaWorkflowViewer` 主视图（仅在 SavedDeviceProcesses 内以 `DeviceProcessViewer` 出现）。

### 2.9 智能问答（`pages/CookingQA.tsx`，83 行）— 最终范围：例外，仅保留接口

| 区域 | 旧版布局 | 关键尺寸 |
| --- | --- | --- |
| 页面外层 | PageHeader（`COOKING AI / 04`，标题“智能问答” + Badge `本地规则 · 非 AI 服务`）→ `.cooking-qa-layout` 两栏 | 布局 1156×690；`grid-template-columns:798.55px 341.44px; gap:16px` |
| 左聊天卡 `.cooking-chat-card` | 头部（助手头像 + 标题 + 知识域 + `本地问答` Badge，高 70）→ 消息区 `.cooking-chat-messages`（渐变底、消息气泡 user/bot，padding `25px 29px`）→ `qa-thinking` 三点 → `cooking-suggestions` 3 个预设问题（130×29，10px，radius 5）→ 输入区 `cooking-composer`（670×37 输入框，radius 7，提示 `Enter 发送` + 发送按钮） | 聊天卡 799×690、radius 18px、`border:1px solid #e7e2da` |
| 右侧 `.cooking-qa-side` | 3 张卡：当前菜谱（`qa-dish-context` + `qa-context-stats` 3 项）、知识来源（`qa-source-row` ×3）、可提问范围（`qa-scope-tags` 6 个标签 52×23） | 侧栏 341×628；gap 15；来源行 299×53 |
| 最终范围处理 | **不开发实际业务能力、不还原旧版规则问答、不模拟回答**；保留入口、路由、API 接入位置（`/api/agent/jobs`、`/api/agent/chat` 已存在）与扩展结构 | — |

**V2 当前实现**：`agent` 页为真实 Agent 工具问答（`chat-layout` 836/300、`chat-card` 634 高、`chat-messages` 高 350、2 个快捷问题、右侧真实工具结果卡）。按最终范围：不做旧版视觉/业务还原；保留现有真实接口与最小入口，不新增模拟内容（详见 §8/§11）。

### 2.10 执行中心（`pages/ProcessExecutionV2.tsx`，244 行）

| 区域 | 旧版布局 | 关键尺寸/样式 |
| --- | --- | --- |
| 页面外层 | PageHeader（`PROCESS EXECUTION / TASK CENTER`，标题“执行中心” + Badge `本地任务 · 无真实设备通信`）→ 任务准备卡 → `dispatch-overview` → `dispatch-main-grid` → 任务记录 | 主区 1156 |
| 任务准备 `.execution-task-setup` | 标题 + 三列选择器：选择菜谱 / 选择设备 / 选择工艺版本（含 `execution-task-file-status` 匹配工艺文件）；下方按钮行：加载已有工艺文件 / 生成工艺文件 / 创建执行任务 / 准备新任务；notice/error | 卡 1156×270、radius 18px、padding 20；`execution-task-selectors` `327.88px 327.88px 426.23px gap:16px`；select 高 36px、radius 8px、13.3px；按钮行高 40 |
| 当前任务 + 任务关系 `.dispatch-overview` | 左当前任务卡（320×222）+ 右任务关系 `dispatch-flow` 3 节点流程（第 3 节点 `.active` 深蓝 `#10284f`，节点 241×78、radius 6、底 `#f8fafc`） | `grid-template-columns:320px 821px; gap:15px` |
| 主区 `.dispatch-main-grid` | 左 `dispatch-steps-card`（tabs 执行步骤/执行文件；`dispatch-steps-table` 5 列表格，行高 36、8px DM Mono；警告勾选 `execution-warning-ack`；开始执行/取消任务）；右 `dispatch-side`（任务详情卡 `execution-task-details` + 执行日志卡 `execution-task-logs`） | `grid-template-columns:791px 350px; gap:15px`；左卡 791×833、右 350；步骤行 `55px 250.56px 198.38px 167.06px 78px` |
| 任务记录 `.execution-task-history` | 任务历史列表卡 | 1156×179、radius 18px、padding 20 |
| 旧版被排除内容 | 任务自动推进、模拟日志、localStorage 任务种子、localStorage 任务持久化 | 不恢复模拟；以 V2 真实执行工艺生成/复用 API（`POST /api/recipes/{id}/execution`）和真实任务记录为基础 |

**V2 当前实现**：`execution` 页 = `context-bar`（菜谱）+ `.two-column`（左“设备与工艺”卡 361×499：目标设备 select、notice、当前菜谱/资产状态/真实设备指令 facts、生成或复用执行工艺按钮；右“执行工艺结果”卡 774 宽：`ExecutionResult` = result-strip/ExecutionStepsTable/DeviceProcessViewer）。缺任务准备三列选择区、当前任务/任务关系流程、左侧执行步骤区 + 右侧任务详情/日志双卡、任务历史卡。

---

## 3. 关键组件样式说明与旧 → V2 映射

| 旧版组件（文件/行数） | 旧版样式与结构要点 | V2 现有对应 | 迁移建议 |
| --- | --- | --- | --- |
| `WorkflowNavigation`（`components/Processing/WorkflowNavigation.tsx`，11 行） | `.processing-workflow-navigation`：右侧/底部“下一步：xxx”按钮条 | `main.jsx:208` `.workflow-nav` 4 步卡片（录入菜谱/流程查询/标准工艺/执行工艺），图标+名称+序号 | 保留 V2 四步卡片（用户区统一导航，视觉已接近旧版 4 步业务流），页内“下一步”按钮复用旧样式或映射到 `.workflow-nav` 的 active；不要把旧版 4 步（选择菜谱/视频与复刻/工艺准备/执行中心）覆盖 V2 4 步导航 |
| `RecipeDisplay`（`components/Processing/RecipeDisplay.tsx`，28 行） | 可折叠 `<details>`：名称/分类 + 食材与步骤两栏（`.processing-recipe` 754×331，radius 7px，无内边距或小内边距） | **无对应组件**（V2 仅 `Ingredients`、`StepLayers`、`ProcessTree`） | **新增 `RecipeDisplay`**（V2 数据源 `detail.layers.canonical`：name/category/ingredients/steps），用于流程查询/工艺查询输入卡右侧；折叠交互与旧版一致 |
| `RecipeGraphPanel`（`components/RecipeGraphPanel.tsx`） | 菜谱详情内图谱卡（SVG + 放大 Modal） | `graph.jsx:87 RecipeGraphPanel`（`<details>` + 更新按钮 + `LayerGraph`） | 改为旧版“卡片 + 图谱查看器”结构，内部复用增强后的 `GraphViewer` |
| `GraphViewer`（`components/Processing/GraphViewer.tsx`，117 行） | `.processing-viewer.processing-graph-viewer`：header（kicker + 名称 + Graph ID）、工具栏（缩小/百分比/放大/放大查看/下载 SVG）、画布点击放大 lightbox（`r2g-lightbox`，0.5–5 缩放、拖拽、复位、Esc、遮罩关闭）；缩放 0.5–2 | `graph.jsx:51 GraphViewer`（当前用 `graph-stage` + `<img>` data-URI、0.3–3、全屏用 `Modal`、`复用`） | **以旧版结构为主改造 V2 `GraphViewer`**：外层 `.processing-viewer`、header/工具行/画布、lightbox 全屏层（支持 Esc/遮罩/复位/下载）；保留 V2 的 data-URI 渲染与 SVG 生成逻辑；补齐 `Graph ID` 展示（真实 `recipe_id`） |
| `DynamicProcessGraph`（旧组件，`styles/external-graph.css` 144 行） | `.dynamic-process-graph`：L0–L4 可展开/收回节点 SVG；节点 rect 白底 `#fff` 描边 `#d8e2ed`，展开态 `#f0f5ff`；viewport svg min-width 780；容器边框 `#e6ebf1` radius 7、底 `#fbfcfe` | **无对应**（V2 `graph.jsx` 仅静态 SVG 布局 + `GraphViewer`） | **新增 `LayeredGraph`（或重写 `DynamicProcessGraph`）**：按真实层级（L0–L4）渲染可折叠节点；数据来自 V2 图谱投影/旧版 `dish_*_graph.json` 的层信息或服务端分层接口；不得补造层级 |
| `ProcessFileViewer`（`components/Processing/ProcessFileViewer.tsx`，18 行） | 标题 + 警告 + 调用列表 + `<pre>` 原文（深色终端样式 `.process-content-code`） | `process.jsx:26 ProcessFileViewer`（卡片列表 + 原始文本 details） | 样式对齐旧版（函数调用列表/警告框/深色原文块），结构可保留 V2 真实字段（`calls`、`unsupported`） |
| `MideaWorkflowViewer`（18 行，导入 `styles/midea-workflow.css`） | `.midea-workflow-list > li` 渐变底 `#fbfcfe→#f5f9f8`、radius 7px；`strong` 11px `#344d6b`；`dl` 9px | `process.jsx:35 MideaWorkflowViewer`（`midea-workflow-list` 卡片 + `dl`） | 复用旧 `midea-workflow.css` 规则，字段适配 V2（`step_id/action/executor/parameters/requires_confirmation`） |
| `ResultComparison`（`components/Processing/ResultComparison.tsx`，12 行） | `.processing-comparison` 前后对照（原步骤 vs 精细化步骤） | `recipe-diff.jsx:17 RefineComparison`、`.refine-*` | 保留 V2 组件与真实 diff，视觉对齐旧版两栏对照/表格（旧版无真实数据时不显示） |
| `DeviceCard`（旧 `components/DeviceCard` 规则 `.device-library-card`） | 571×301，icon 42、类型·类别、状态 Badge、能力 Badge、ID、编辑/删除 | `main.jsx:219` `.device-card`（568×526、Icon 52、说明、facts、按钮） | 按旧卡结构重排：icon 42 + 名称 + 类型·类别 + 状态/能力 Badge + ID + 操作；数据用 V2 `/api/devices` 真实字段；不可猜测旧设备名称 |
| `RecipeCard`（`.recipe-library-card`） | 375×330 竖卡：封面 154 + 标题 + meta + 状态 + ID + 编辑/删除 | `recipes.jsx` `.recipe-card`（547×125 横条：名称/分类·第 N 版/Badge/逻辑删除） | 改为 3 列竖卡（封面占位/真实图、标题+chevron、meta N 食材 N 步、状态、ID、操作）；保留 V2 真实状态/逻辑删除 |
| `TaskLogCard`（`components/Home/TaskLogCard.tsx`） | 370×297 白卡：`任务日志` + `最近 N 条` + 空态 + 底部 `LOCAL TASK STREAM` | `main.jsx:204` `recent-activity`（“最近处理结果”，仅在会话有任务时展示） | 首页右侧改回 `TaskLogCard` 视觉壳，数据绑定 V2 真实会话任务（或真实最近任务，若后端无持久化则空态）；不恢复旧 localStorage 任务种子 |
| `Home Stat/Resource/Number` 卡 | `NumberCard` 680×195（2 列）、`ResourceCard` 435×134（3×2）、`StatusStrip` 4 格 | `.portal-card` 642×241、`.stat-card` 316×116（4 列单行）、`.home-status` 单行 | 对齐尺寸/列数/卡片结构：2 张 portal 卡 195 高；资源 6 张 3 列（数量用 V2 真实统计：53 菜谱、视频数、精细化菜谱数、工艺文件数、设备数、任务数）；状态条 4 格（仅真实状态，不显示“智能处理 本地样本”模拟项或改真实语义） |
| `Modal`/`ConfirmDialog`（`components/UI.tsx`、`ConfirmDialog.tsx`） | 白卡弹窗 + 确认对话框 `.confirm-dialog-*` | `components.jsx:52,77` | 保留 V2 组件，补旧版视觉细节（圆角/间距/按钮排布） |
| `Breadcrumb`（13 行） | `.breadcrumb` 10px 灰、`›` 分隔 | `components.jsx:82` + `main.jsx:206` | 基本一致，仅字号/间距对齐 |
| `ProgressIndicator`（26 行） | 进度 + 阶段文案 | `components.jsx:86 Progress` + `<progress>` | 保留 V2，视觉微调 |
| `RecipeEntryPanel`（`components/RecipeEntryPanel.tsx`，149 行） | 菜谱录入/批量导入面板（弹窗内） | `recipes.jsx:102 RecipeImportPanel`（编译页内嵌） | 保留 V2 真实导入；如需入口按钮放入菜谱库工具条（批量导入） |
| `GraphViewer` 的 Lightbox vs V2 全屏 Modal | 旧 `r2g-lightbox` 全屏层 | V2 `Modal className="graph-fullscreen"` | 用旧版全屏层结构与样式替换（保留 V2 Modal 可访问性处理） |

---

## 4. 截图索引（证据）

**旧版（1440×900，`docs/audit/screenshots/legacy/`）**

| 文件 | 页面 | 备注 |
| --- | --- | --- |
| `01-home.png` / `01-home-full.png` | 首页（首屏 / 整页） | 含 Hero、工作区卡片、工作台概览/资源统计/状态条 |
| `02-recipe-library.png` | 菜谱库列表 | 5 统计卡 + 工具条 + 3 列卡片 |
| `03-recipe-detail.png` | 菜谱详情 | Hero 两栏 + 详情网格 + 图谱卡 |
| `04-video-library.png` | 视频库 | 2 列视频卡 |
| `05-process-library.png` | 工艺文件库列表 | 7 列表格 |
| `06-process-detail.png` | 工艺文件详情 | 元信息 4 卡 + 版本卡 + 图谱/执行文件 |
| `07-device-library.png` | 设备库 | 4 监控卡 + 2 设备卡 |
| `08-video-to-recipe.png` | 烹饪大师复刻/视频转菜谱 | 样本条 + 左右工作区 |
| `09-recipe-to-graph.png` | 流程查询 | 输入卡 + 图谱查看器 |
| `10-recipe-to-process.png` | 工艺查询 | 输入卡 + 工艺查看器 |
| `11-cooking-qa.png` | 智能问答 | 例外页（仅参考） |
| `12-execution.png` | 执行中心 | 任务准备/任务关系/步骤/详情/历史 |

**V2（1440×900，`docs/audit/screenshots/v2/`）**：`v2-home.png`、`v2-compile.png`、`v2-graph.png`、`v2-process.png`、`v2-agent.png`、`v2-execution.png`、`v2-recipes.png`、`v2-reviews.png`、`v2-files.png`、`v2-devices.png`、`v2-settings.png`。

> 截图均为只读访问当时页面状态；旧版含模拟数据，仅作布局/样式参照。

---

## 5. 旧版与 V2 逐页对照（最终范围）

> 列：项目 | 旧版实际设计 | V2 当前实现 | 需要修改（组件/文件/属性）。V2 新增页（compile/reviews/settings）单列，不要求还原为旧版不存在的页面。

### 5.1 首页

| 项目 | 旧版实际设计 | V2 当前实现 | 需要修改 |
| --- | --- | --- | --- |
| 页面结构 | 无侧栏；Hero（左文案 + 右任务日志）→ 工作区 2 卡 → 工作台概览（6 资源卡 + 状态条 + 环境说明） | 无侧栏；`home-hero`（左文案 + 右“一份菜谱的工作流程”）→ `portal-grid` 2 卡 → `stat-grid` 4 卡 + `home-status` → `recent-activity` | `frontend/src/main.jsx:200-204` 重排；新增任务日志卡/资源卡/状态条组件；保留 `recent-activity` 但样式降级融入（或并入任务日志），不删真实数据 |
| 布局比例 | Hero `830px 370px` gap 70 padding 52；Hello h1 630 宽 | `796px 370px` gap 40 padding 45px 48px；h1 796 宽（66px） | `style.css:236` `.home-hero` 改列宽/gap/padding；`main.jsx:201` 文案层级调整 |
| 颜色 | 暖色渐变 + 阴影 `0 22px 70px rgba(76,61,43,.08)`；按钮 `#d85a30` | 渐变同色系但 `border-radius:26;padding:45px 48px`；按钮 `.button.warm` 无固定高度 | `style.css` `.home-hero`、`.home-start`（新增类）设置 46px 高、radius 8、字重 700、hover 上浮 |
| 卡片 | 工作区卡 680×195 radius 18；资源卡 435×134 3 列×2 radius 12；统计/状态条 | `portal-card` 642×241 radius 17；`stat-card` 316×116 4 列 | `style.css:261-280` 与 `main.jsx:202-203`：`portal-grid`/`portal-card` 尺寸，`stat-grid` 改 3 列×2 六卡；`StatCard` 增宽高/图标位置对齐旧资源卡 |
| 字体 | h1 64/760；kicker 11/700 暖橙；数字 DM Mono | h1 66/700；kicker 10/400 `#d08769`；数字无 mono | `style.css` 首页 h1/kicker/font-family；`StatCard` 数值改用等宽回退栈 |
| 交互 | 一键启动服务（旧插件）不可迁移；任务日志静态列表 | 按钮跳转 agent；工作流程卡静态；`recent-activity` 真实本次任务 | 不恢复 `/__local-services`；首页主按钮保留为跳转（如“开始智能问答”入口只读跳转，不新增问答业务）；任务日志绑定真实 `recentTasks`/任务 API |

### 5.2 菜谱库与详情

| 项目 | 旧版实际设计 | V2 当前实现 | 需要修改 |
| --- | --- | --- | --- |
| 数据范围 | 旧种子 4 条 | 接口 264 条；53 道全部存在且未删除 | **后端范围策略**：仅 53 道对前端可见；其余备份归档（见实现计划）；`/api/recipes` 默认只返回 53（或带 scope 过滤），选择器只取该结果 |
| 页面结构 | PageHeader（批量导入/新增）+ 5 统计卡 + 工具条 + 3 列竖卡 | `recipes.jsx` 单卡标题 + `filter-bar`（7 控件）+ 2 列横条卡 + 选中后详情 | `recipes.jsx:13 RecipeLibrary` 重排：统计面板（真实统计：53 总数/已就绪/草稿或缺失/分类数/已精细化）、工具条（保留 V2 筛选控件但按旧版排布，增加分类/标签筛选入口）、3 列卡片网格 |
| 卡片 | 375×330：封面 154、标题 14/700、meta 10、状态点、ID、编辑/删除 | 547×125：名称/分类·第 N 版/Badge/逻辑删除 | `recipes.jsx` + `style.css` `.recipe-grid/.recipe-card` 改 3 列竖卡；封面用旧版规则（有真实图片则显示，否则“暂无图片”占位）；保留 V2 `asset_state/freshness/deleted` 真实字段与逻辑删除；新增编辑入口映射 `RecipeEditorModal` |
| 详情 | 返回行 + PageHeader + hero（260 封面 + 摘要 + 4 facts）+ 操作行 + 2 列卡片（食材/步骤/精细化/图谱） | `RecipeDetail`：result-strip + layer-tabs 四层 + `RefineComparison` + `RecipeGraphPanel` | `recipes.jsx:48 RecipeDetail` 重构为旧 hero + 2 列卡片；四层资产内容放入“食材/步骤/精细化/工艺”选项卡或保留在下方；`RecipeGraphPanel` 改旧版图谱卡样式；保留 V2 审核/版本/下载入口 |
| 颜色 | 蓝调（`#2563eb` 主色、卡 radius 12、旧卡 border `#dce5ef`） | 管理区主色 `#2563eb` 已对齐，卡 radius 18 / padding 23 | `style.css` 管理区卡尺寸/圆角对齐（列表卡 12/详情卡 18 按旧版区域），按钮 40 高/radius 9 |
| 字体/间距 | eyebrow 11/700 大写字距；h1 34/760；统计数字 24 DM Mono；card gap 15 | h1 28/700；eyebrow 10/400；无 mono | `style.css` `.page-heading`/`.section-kicker`/全局字体栈；或引入旧版通用 `.page-header` 类到 V2 壳层 |

### 5.3 视频库（V2 缺失）

| 项目 | 旧版实际设计 | V2 当前实现 | 需要修改 |
| --- | --- | --- | --- |
| 页面/路由 | `adminNav` 视频库页 `PageHeader VIDEO LIBRARY / 02` + 上传按钮 + 工具条 + 2 列视频卡 + 预览 Modal | 无路由、无页面、无 `/api/videos`；数据库表 `video_recipe_link` 存在 0 行；无视频文件 | 新增前端页面 `VideoLibrary`（新路由 `videos`，管理导航第 2 位），新增后端 `/api/videos`（列表/上传/删除/绑定/解绑/预览）与存储（文件 + 元数据）；**只绑定 53 道范围内的菜谱**；旧版 4 类样本中 2 个真实 mp4 可迁移为真实样本资产；不显示“识别进度/识别百分比”模拟条 |
| 视觉 | 卡 571×173 `220px 1fr`、缩略 220×143 深底 `#13243b`、radius 18、标题 13/700、meta 10 | — | 新增组件按旧版 class 与尺寸 1:1 实现；复用旧 `video-library-*` CSS 规则 |

### 5.4 工艺文件库

| 项目 | 旧版实际设计 | V2 当前实现 | 需要修改 |
| --- | --- | --- | --- |
| 页面结构 | 列表态（页头 Badge、工具条搜索、7 列跨菜谱表格）↔ 详情态（返回行、元信息 4 卡、操作 4 按钮、图谱卡、版本卡、步骤 + 执行文件） | 单菜谱：`context-bar` 菜谱选择 + 标准工艺卡 + 资产版本记录表 | `main.jsx:214-218` 增加“工艺文件库”列表/详情两态（无选中菜谱时显示列表）；新增后端跨菜谱工艺汇总接口 `/api/process-files`（可按菜谱/设备/关键词/状态筛选，范围仅 53 道；数据来自现有 `process` 资产/版本/执行 artifact，不新建假数据） |
| 列表 | 7 列、行高 42、9px DM Mono 表头/元信息、状态 Badge、查看/下载/删除 | 无 | 新增 `ProcessLibrary` 组件 + 旧 `process-library-*` CSS |
| 详情 | 元信息 4 卡 281.5 宽、操作行（下载/发布/归档/删除）、`ProcessGraphCard` L0-L4、版本管理列表（加载版本）、步骤列表 + `MideaWorkflowViewer`/`ProcessFileViewer` 深色终端 | `StepLayers` 四层树 + 版本表格（仅查询/下载） | 详情页按旧结构组合：保留 V2 `StepLayers` 作为“工艺步骤”展示（真实字段），新增 `ProcessGraphCard`+`DynamicProcessGraph`（分层图谱）、版本列表改为旧版行式并可加载版本；发布/归档/删除是否可用取决于后端是否有对应能力 → 无真实能力时按钮禁用并说明（不伪造） |
| 6 道缺工艺 | 旧版有中间产物 | 缺：宫保鸡丁、番茄炒鸡蛋、联调验证鸡肉土豆炖菜20261028B、西红柿炒鸡蛋、酸辣土豆丝、青椒炒肉丝 | 数据补齐清单见实现计划 §5；恢复失败或字段不全的条目标“工艺待补齐/不完整”，不补造 |

### 5.5 设备库

| 项目 | 旧版实际设计 | V2 当前实现 | 需要修改 |
| --- | --- | --- | --- |
| 页面结构 | PageHeader（新增设备）+ 工具条搜索 + 4 监控卡 + 说明 + 2 列设备卡 + 编辑 Modal | 2 张 `device-card`（568×526）+ 说明 notice | `main.jsx:219` + 新组件 `DeviceLibrary`：保留 V2 `/api/devices` 真实设备（2 台）；监控条显示真实可统计项（设备 2 台/已接入适配器/真实连接 0；旧版在线/忙碌/维护为模拟，不显示假数字，可改“适配器/工艺生成/真实连接/通信状态”四卡按旧版样式） |
| 卡片 | 571×301：icon 42 + 名称 + 类型·类别 + 状态 Badge + 能力 Badge 组 + ID + 编辑/删除 | 568×526：icon 52、适配能力 Badge、名称、描述、facts、按钮 | 重排为旧卡结构；类型/类别/能力/状态字段若 `/api/devices` 未提供需后端补充真实元数据（来自 `devices/btbu.py`、`midea.py` 的能力定义），不得硬编码假能力；设备名以 V2 真实 API 为准；编辑/删除若无持久化能力则不做假 CRUD（见实现计划后端接口决策） |
| 样式 | 蓝调、卡 radius 18 padding 17、icon 浅蓝底 42 radius 10 | 卡 radius 18 padding 26，icon 无底 | `style.css` 与组件样式对齐 |

### 5.6 视频转菜谱 + 烹饪大师复刻

| 项目 | 旧版实际设计 | V2 当前实现 | 需要修改 |
| --- | --- | --- | --- |
| 视频转菜谱 | 旧 `VideoToRecipe`/`Replication`：视频选择/上传 + 样本条 + 左右工作区（视频面板 + 菜谱结果/精细化对照/Tab/全屏）+ 下一步 | 无；用 `compile` 取代 | **必须实现**：新增 `#video-to-recipe` 页面（用户导航第一位，对应旧“烹饪大师复刻”位置/标题以最终范围为准），复用旧版 `replica-*` 布局样式；数据使用 V2 真实视频资产、53 道菜谱、真实编译/细化接口（不模拟识别进度；没有真实视频转菜谱能力时任务状态明确显示“该能力未接入”，不得伪造结果）；详见实现计划 |
| 烹饪大师复刻 | 旧版同名入口（与视频转菜谱同一 `video-to-recipe` 页） | 无 | **例外：只保留接入接口**（路由占位 `#replication`、入口、API 接入位、扩展结构），不开发业务、不模拟结果。注：旧版导航“烹饪大师复刻”与“视频转菜谱”为同一入口，最终范围将其拆分为两个能力边界，此处按最终范围执行（若 GPT 认为应统一入口，可在实施前调整路由命名） |

### 5.7 流程查询

| 项目 | 旧版实际设计 | V2 当前实现 | 需要修改 |
| --- | --- | --- | --- |
| 页面结构 | PageHeader + 1 列布局：输入卡（左选择/按钮/摘要，右 RecipeDisplay）+ GraphViewer + 输出摘要 + 下一步 | `context-bar` + Card（GraphSummary + LayerGraph）+ 4 步导航 | `main.jsx:214-216` + `graph.jsx`：增加输入卡（`r2g-input-card` 样式）与 `RecipeDisplay`；GraphViewer 移入独立卡/查看器；页面加 `processing-output-summary` 真实统计；保留 `context-bar` 可合并进输入卡左侧 |
| 图谱 | SVG 分层图（旧接口 `getLayeredGraphSvg` 返回 L0-L4 图层 SVG），缩放 0.5–2 + lightbox 0.5–5 + 拖拽/复位/下载/放大查看 | `LayerGraph`：通用类型分组（`graphLayout` 仅当全部节点显式 L0-L4 才分层），`GraphViewer` 0.3–3、全屏 Modal、无拖拽在非全屏时不可用?（V2 画布 onPointerDown 可拖） | 重做图谱渲染：读取 V2 投影 + 旧 `dish_*_graph.json` 的 phases/abstracts/steps 推导/展示 L0–L4 层级（真实数据）；实现可展开/收回节点；`GraphViewer` 对齐旧 `processing-viewer` 头部/工具/lightbox；保留 V2 “更新本地图谱”“节点与关系明细”“完整图谱原始数据”等真实功能；53 道全部可查看（6 道缺失投影需先补齐或用旧图谱 JSON 导入，不得丢失真实投影） |
| 视觉 | 工具按钮 33×30、radius 5、10px；卡 radius 9；页头 34/760 | `.graph-viewer` radius 14、`graph-stage` 432 高、按钮 `.button.small` 30 高 | `style.css`/`graph.jsx` 对齐旧查看器尺寸、颜色、工具条 |

### 5.8 工艺查询

| 项目 | 旧版实际设计 | V2 当前实现 | 需要修改 |
| --- | --- | --- | --- |
| 页面结构 | PageHeader + 输入卡（菜谱/设备选择 + 摘要 + 生成按钮 + RecipeDisplay）+ 结果查看器（robot/midea）+ 空态 + 输出摘要 | `context-bar` + 标准工艺流程卡（result-strip + StepLayers + SavedDeviceProcesses） | `main.jsx:215` + `process.jsx`：增加输入卡（设备选择：`btbu_robot`/`midea_steam_roast` + 生成工艺文件按钮调用 `POST /api/recipes/{id}/process` 现有真实接口）；右栏 `RecipeDisplay`；结果区按设备渲染 `ProcessFileViewer`（BTBU 函数调用）或 `MideaWorkflowViewer`（美的步骤），并保留 `StepLayers` 标准工艺树；缺省空态 `processing-empty-large`；输出摘要用真实版本/步骤/状态 |
| 视觉 | 查看器/输入卡尺寸同流程查询；终端块 `#15243a` | `process-node` 1108×450 暖白卡 | 复用旧 `process-content-code`、`midea-workflow-list` CSS；步骤树保留 V2 真实样式或按旧版步骤列表 `process-refined-list` 重排 |

### 5.9 执行中心

| 项目 | 旧版实际设计 | V2 当前实现 | 需要修改 |
| --- | --- | --- | --- |
| 页面结构 | 任务准备卡（3 选择器 + 4 按钮）→ 当前任务 + 任务关系流程（3 节点）→ 左步骤/执行文件 + 右任务详情/日志 → 任务记录 | `context-bar` + 左设备与工艺卡 + 右执行工艺结果卡 | `main.jsx:217` + 新组件：按旧版四段重排；任务准备 3 选择器（菜谱 53、设备 2、工艺版本来自 `/api/recipes/{id}/assets`）；步骤表调用 `ExecutionStepsTable`/`DeviceProcessViewer`（真实）；日志/历史/当前任务若无真实任务存储则新增执行任务 API（见实现计划），不恢复旧版模拟自动推进；未连接设备时“开始执行”只能展示执行方案/标记“设备指令未开放”，不得假装已执行 |
| 视觉 | 3 列选择器 327/327/426；`dispatch-overview` 320/821；主网格 791/350；卡片 radius 18 padding 20；步骤行 8px DM Mono | `.two-column` 361/774；卡 padding 23 | `style.css`/新组件按旧尺寸；`execution.css` 可复用 |

### 5.10 智能问答（例外）

| 项目 | 旧版实际设计 | V2 当前实现 | 处理 |
| --- | --- | --- | --- |
| 页面 | 799×690 聊天卡 + 3 卡侧栏（当前菜谱/知识来源/可提问范围） | 真实 Agent 问答页（`chat-layout` 836/300） | **不开发、不还原**：保留路由 `agent`、入口与 `/api/agent/*` 接口接入位；不新增问答 UI 功能/模拟；V2 现有真实能力保持不变即可（若需收敛，仅保留入口占位，见实现计划决策项） |

### 5.11 V2 新增页/能力（保留并融入旧版视觉）

| 页面/能力 | V2 现状 | 处理 |
| --- | --- | --- |
| `compile` 菜谱录入 | 表单录入 + 任务进度 + 提示 + `RecipeImportPanel` 批量导入；两栏 757/378 | 保留真实功能；视觉按旧版暖色卡片/字体规格融入（不新增旧版不存在的独立页还原要求） |
| `reviews` 人工审核 | `ReviewQueue` | 保留；视觉对齐旧版管理区卡片/按钮规格 |
| `settings` 系统配置 | 4 卡配置状态 | 保留；视觉对齐 |
| `RecipeImportPanel` / `RecipeGraphPanel` / `StepLayers` / `RefineComparison` / `SavedDeviceProcesses` | V2 真实组件 | 全部保留；`StepLayers` 用于工艺“步骤/四层资产”，`RefineComparison` 用于详情/视频转菜谱对照（有真实数据才显示） |
| 四层资产（raw/refined/canonical/process）与版本记录 | `layers` + `/assets` | 保留并接入新页面（版本卡、详情页） |

---

## 6. 需要修改的 V2 文件与位置（初步定位，供实现计划引用）

| 文件 | 现状 | 计划改动（最终范围） |
| --- | --- | --- |
| `frontend/src/style.css` | 570 行，现有 V2 主题与响应式 | ①文件头 `:root`（第 1–30 行区间）增加旧版基础 token（navy/blue/green/orange/red/soft）；②第 63–69 行 `.button` 尺寸/圆角/hover；③第 236–283 行首页区（hero/hero-workflow/portal/stat/home-status）按旧版重写；④第 84–94 行 `.two-column`/`.workflow-nav`；⑤第 106 行 `.context-bar`；⑥第 121 行 `.recipe-grid` 改 3 列；⑦第 160 行 `.device-grid`；⑧第 167 行 `.chat-layout`（仅保留）；⑨新增旧版移植块的命名空间（避免与现有类冲突） |
| `frontend/src/main.jsx` | 229 行 | ①`pages`（11–23 行）新增路由：`videos`（视频库）、`video-to-recipe`（视频转菜谱）、`replication`（占位）；`userPages`/`adminPages`（24–25 行）调整顺序与成员；②壳层（195–198 行）品牌副标/侧栏底部文案/图标复用旧版样式；③首页（200–204 行）重构为旧版结构；④页面头（207 行）与 `workflow-nav`（208 行）对齐旧版 `page-header` 规格；⑤`graph`（216）、`process`（215）、`execution`（217）、`files`（218）、`devices`（219）按 §5 替换页面组装；⑥`recipes`（212）与新详情；⑦`agent`（211）标记为例外页；⑧`context-bar`（214）并入对应输入卡 |
| `frontend/src/components.jsx` | 151 行 | `Badge`(33)、`Card`(43)、`Button`(47)、`Modal`(52)、`ConfirmDialog`(77)、`Breadcrumb`(82)、`Progress`(86)、`StatCard`(91) 对齐旧版规格；`StatCard` 用于新资源卡；新增/拆出 `PageHeader` 旧版结构（含 eyebrow/描述/actions） |
| `frontend/src/recipes.jsx` | 128 行 | `RecipeLibrary`(13)、`RecipeDetail`(48)、`RecipeEditorModal`(81)、`RecipeImportPanel`(102)、`Outcome`(8) 按 §5.2 重排；保留全部真实字段/审核/版本/下载 |
| `frontend/src/graph.jsx` | 102 行 | `GraphViewer`(51) 改旧版查看器/lightbox；`graphLayout`(15)/`graphSVG`(35) 支持分层 L0–L4（真实数据）；`LayerGraph`(77) 改为分层渲染 + 明细；`RecipeGraphPanel`(87) 对齐卡片 |
| `frontend/src/process.jsx` | 104 行 | `ProcessFileViewer`(26)、`MideaWorkflowViewer`(35)、`DeviceProcessViewer`(49)、`ExecutionStepsTable`(57)、`StepLayers`(71)、`SavedDeviceProcesses`(85) 样式对齐；新增 `DeviceFunctionList`（函数名称/说明/参数/顺序/对应关系） |
| `frontend/src/recipe-diff.jsx`、`reviews.jsx`、`presentation.js`、`api.js` | 27/43/93/41 行 | 保持逻辑；`api.js` 增补视频/工艺文件/执行任务接口封装；`presentation.js` 增补设备函数/工艺状态中文映射（仅真实枚举） |
| 新增前端文件（建议） | — | `home.jsx`（HomeHero/WorkflowNav 旧版结构）、`video-library.jsx`、`video-to-recipe.jsx`、`replication.jsx`（占位接口）、`process-library.jsx`、`device-library.jsx`、`execution.jsx`（执行中心重排）、`recipe-display.jsx`、`dynamic-process-graph.jsx`、`legacy.css`（旧版移植样式命名空间） |
| `backend`（`src/apps/api/main.py` 等） | 现有路由见附表 | 新增：视频资产 API、跨菜谱工艺文件 API、执行任务记录 API（若需要）、设备元数据补充、菜谱范围（53）过滤与归档；不改 Compiler/Agent/Adapter 架构（详见实现计划 §3） |

> 说明：后端路由清单在本轮只读核对到 `src/apps/api/main.py` 的 30+ 路由（health/agent/devices/config/assets/recipes/reviews/process/execution/graph/jobs）；`/api/videos`、`/api/process-files`、执行任务持久化接口目前不存在或未挂载，均列入实现计划的数据/接口补齐项。

---

## 7. 可直接复用的旧版代码与 CSS

| 旧版资产 | 路径 | 可复用内容 | 复用方式 / 限制 |
| --- | --- | --- | --- |
| 壳层与基础样式 | `src/styles.css`（190 行压缩 / 1528 规则） | `:root` 色板与字体、`.btn/.badge/.card`、表格、Modal、ConfirmDialog、表单、`recipe-library-*`、`video-library-*`、`process-library-*`、`device-library-*`、`recipe-detail-*`、`processing-*`、`replica-*`、`r2g-*`、`r2p-*`、`execution-*`、`dispatch-*` 规则 | 抽取必要块写入新 `legacy.css`（加作用域前缀避免与 V2 现有类冲突）；**剔除** `body{min-width:1100px}`（按最终验收视口决定，默认不引入）、旧模拟状态类（`video-card-analysis`/`device-runtime-state` 等） |
| 统一壳层 | `src/styles/unified.css`（243 行） | `:root` 的 `--radius:12px` 等 token；`.card/.recipe-library-card` 基础卡片规格；topbar/sidebar/main-content 尺寸参考 | 参考 token 覆盖到 V2 `:root`；不改变 V2 壳层 HTML 结构（仅尺寸/颜色/圆角） |
| 首页主题 | `src/styles/home-redesign.css`（232 行） | `.home-entry-page.home-v2` 下的 hero/start/number-grid/task-log/status 等全部规则；断点 1600/1200/900/760/480 | 改为 V2 作用域类（如 `.home-shell`）复用；不恢复 `.home-start` 的本地服务启动逻辑 |
| 用户区主题 | `src/styles/user-redesign.css`（85 行） | `--ua-*` 变量、`.user-area-page` 下的卡片/导航/按钮规则 | 复用到 V2 `.user-workspace`；替换 token 定义 |
| 管理区主题 | `src/styles/admin-redesign.css`（102 行） | `--ad-*` 变量、`.admin-area-page` 卡片/工具条/统计面板规则 | 复用到 V2 `.admin-workspace` |
| 组件样式 | `src/styles/execution.css`（39 行） | `.execution-task-selectors` 3 列 `1fr 1fr 1.3fr`、select 高 36 | 直接移植到执行中心 |
| 组件样式 | `src/styles/external-graph.css`（144 行） | `.dynamic-process-graph` 边框/底色、节点 `rect` 填充/描边、展开态 `#f0f5ff`、viewport `min-width:780px`、650px 断点 | 直接移植用于 `DynamicProcessGraph`/分层图谱 |
| 组件样式 | `src/styles/midea-workflow.css`（11 行） | `.midea-workflow-list > li` 渐变底/圆角/`strong`/`dl` 排版 | 直接移植到 `MideaWorkflowViewer` |
| 组件源码（结构参考） | `components/Processing/GraphViewer.tsx`（117 行） | 缩放 clamp、wheel 原生非 passive、拖拽、Esc、lightbox、下载 SVG 的交互实现 | 逻辑用 React 重写在 V2 `GraphViewer`（V2 已为 React，可直接移植事件处理）；注意 V2 当前全屏是 Modal，需改为旧版全屏层样式 |
| 组件源码（结构参考） | `components/Processing/RecipeDisplay.tsx`（28 行）、`ProcessFileViewer.tsx`（18 行）、`MideaWorkflowViewer.tsx`（18 行）、`ResultComparison.tsx`（12 行）、`WorkflowNavigation.tsx`（11 行）、`ProgressIndicator.tsx`（26 行） | JSX 结构与类名 | 移植为 V2 组件（JS 文件），绑定 V2 真实字段；`ResultComparison` 逻辑用 V2 `RefineComparison` |
| 组件源码（结构参考） | `components/Home/*`（HeroSection/NumberCard/ResourceGrid/StatusStrip/TaskLogCard/SectionHeading） | 首页区块结构、类名、空态文案风格 | 复刻到 V2 首页组件（真实数据绑定） |
| 组件源码（结构参考） | `components/UI.tsx`（15 行）、`ConfirmDialog.tsx`（17 行）、`Breadcrumb.tsx`（13 行）、`RecipeEntryPanel.tsx`（149 行） | 弹窗/确认/面包屑/导入面板结构与类名 | V2 已有等价组件，仅对齐样式；`RecipeEntryPanel` 不直接复用（V2 有真实 `RecipeImportPanel`） |
| 页面布局源码（只参考布局，不复制数据逻辑） | `pages/Admin/{RecipeLibrary,VideoLibrary,ProcessLibrary,DeviceLibrary}/index.tsx`、`pages/User/{RecipeToGraph,RecipeToProcess,VideoToRecipe}/index.tsx`、`pages/CookingQA.tsx`、`pages/ProcessExecutionV2.tsx` | 各页区块顺序/类名/空态/工具栏排布 | 作为 JSX 结构蓝本；数据层全部替换为 V2 API；**不得复制 `loadVideos/loadRecipes/loadProcesses/loadDevices/executionTaskStore` 等 localStorage 服务与模拟逻辑** |
| 静态资源（只读迁移） | `public/videos/kung-pao-chicken.mp4`、`public/videos/tomato-eggs.mp4`、`public/images/dishes/*.png`、`public/favicon.svg` | 2 个真实视频样本、2 张菜品图、favicon | 经后端上传/资产登记后作为视频库真实样本与菜谱封面；需确认版权/路径后在实施阶段拷贝（本轮不拷贝）。**禁止直接放到前端 public 绕过资产管理** |
| 旧 53 道图谱 JSON | `D:/work/cooking-code/20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_*_graph.json`（53 个） | `dish/device_type/ingredients/tags/phases/abstracts/steps`，与旧 mock pipeline graph 同构 | 作为 6 道缺失投影恢复与分层图谱渲染的数据依据；导入方式见实现计划 §5 |

**明确不可复用**：旧 `services/*Store.ts`（localStorage 种子/读写）、`services/simulation/*`（模拟事件/进度/遥测）、`services/localServices.ts` 与 `vite-local-services.cjs`、`mock/pipeline.ts` 等 mock 数据、`services/cookingProcessApi.ts` 的 `/__local-services` 调用、旧 `executionTaskStore` 的自动推进。

---

## 8. 必须重写适配的组件（不能用旧代码直接贴）

| 组件（V2 内） | 为什么必须重写/适配 | 数据来源（V2 真实 API/字段） | 视觉基准 |
| --- | --- | --- | --- |
| `RecipeLibrary` + `RecipeCard` | 旧版依赖 `recipeStore` 种子与固定 `recipeImages`；V2 有 264→53 范围、真实资产状态/新鲜度/逻辑删除/审核 | `GET /api/recipes`（过滤后 53）、`PATCH /api/recipes/{id}`、`POST /api/recipes/{id}/soft-delete|restore`、`GET /api/recipes/{id}` | 旧 `.recipe-library-grid/card` 3 列竖卡、统计面板、工具条 |
| `RecipeDetail` | 旧版数据字段（refinedSteps 等）与 V2 四层资产结构不同 | `GET /api/recipes/{id}` `layers.raw/refined/canonical/process` | 旧 `.recipe-detail-hero/grid` + 保留 V2 四层/审核/版本 |
| `VideoLibrary` | V2 无视频模块；旧版用 localStorage + Blob URL | 新 `/api/videos`（列表/上传/绑定/删除/预览）、`video_recipe_link`、文件存储 | 旧 `.video-library-*` 卡/工具条/Modal |
| `VideoToRecipePage` | 旧版 `Replication` 依赖 mock 数据/模拟 SSE/localStorage | 新视频资产 API + 现有菜谱/编译接口（如果真实视频转菜谱能力可用）；不可用则明确显示未接入 | 旧 `.replica-*` 布局（样本条/左右工作区/操作行） |
| `ReplicationPlaceholder`（烹饪大师复刻） | 最终范围只留接口 | 路由/入口/API 扩展位，无业务数据 | 无（最小占位） |
| `ProcessLibrary`（跨菜谱列表/详情） | V2 目前只有单菜谱工艺页 | 新 `/api/process-files`（53 范围）+ `/api/recipes/{id}/assets` 版本 + `/api/recipes/{id}/process` + 现有 `StepLayers` | 旧 `.process-library-*`、`.process-detail-*`、`.process-version-*` |
| `DynamicProcessGraph` | V2 无分层渲染；投影层级信息不全（仅 15/68 节点带 layer） | 图谱投影（`/api/recipes/{id}/graph`）+ 旧 `dish_*_graph.json`（仅用于缺失/分层映射，须与服务端/数据库对齐后注入 V2 资产，不前端硬塞假数据） | 旧 `external-graph.css`（L0-L4、展开/收回） |
| `GraphViewer` | 旧交互（lightbox、0.5–5、点击画布放大）与 V2 当前不同 | 同 `LayerGraph` 输出 SVG | 旧 `processing-viewer`/`r2g-lightbox` |
| `DeviceLibrary` | 旧版有 CRUD/编辑弹窗/监控条（模拟状态）；V2 设备是架构内固定 Adapter，无持久化编辑 | `GET /api/devices` + 后端补充真实能力元数据；CRUD 需后端支持，否则隐藏编辑/删除按钮或标“只读” | 旧 `.device-library-card`、`.device-monitor`、`.device-book-*` |
| `ExecutionCenter` | 旧版任务为 localStorage 模拟自动推进；V2 真实生成工艺但无任务持久化/日志 | `POST /api/recipes/{id}/execution`、`GET /api/recipes/{id}/assets`、新执行任务 API（若实现）+ 真实结果 | 旧 `.execution-task-*`、`.dispatch-*` |
| `DeviceFunctionList`（新增） | 旧版 `ProcessFileViewer` 只展示调用列表文本；最终范围要求展示函数名称/说明/参数/顺序/对应关系/警告 | 真实执行 artifact 的 `calls` / `cooking_workflow` + 设备能力元数据（Adapter 定义） | 旧 `ProcessFileViewer` + `process-content-code` 终端样式 |
| `Home` 区块（TaskLog/ResourceGrid/StatusStrip） | 旧版依赖 localServices 与 mock 统计 | 真实 `/api/recipes`（53）、`/api/devices`、任务结果/会话任务、`/api/health`、`/api/config/status` | 旧 `home-redesign.css` |
| 全局字体/变量桥接 | V2 无旧版 Manrope/DM Mono 与语义色 token | 无 | 旧 `:root` + 离线回退字体栈 |

---

## 9. 实施顺序与依赖（概要，详细阶段见 `V2-11_IMPLEMENTATION_PLAN.md`）

> 原则：先做“不改后端即可视觉对齐”的壳层/样式/组件；再做必须后端的三大资产（图谱/工艺/执行）与管理区视频库；数据范围（53）与备份归档必须最先完成且可回滚；6 道工艺补齐在工艺文件库之前完成并验收。

| 顺序 | 阶段 | 依赖 | 产出 |
| --- | --- | --- | --- |
| 0 | 备份与范围基线 | 无 | 数据库/资产/配置全量备份；53 道白名单快照（`.tmp/visual-parity/53_ids.json` 已有）；归档 211 道的迁移脚本设计（dry-run/幂等/回滚） |
| 1 | 设计基座（纯前端） | 0 | 引入旧版 token/字体栈/legacy.css 命名空间；壳层尺寸（topbar 72、侧栏 padding、主区 padding）；PageHeader/Badge/Button/Card/Modal 规格 |
| 2 | 管理区四库（菜谱库+详情；视频库前后端；工艺文件库前后端；设备库） | 0、1、范围过滤接口 | 四库页面/组件/接口；53 道菜谱库；视频上传/绑定/预览；跨菜谱工艺列表/详情（依赖阶段 4 的 6 道补齐或标注）；设备库展示/能力 |
| 3 | 首页与用户区壳层 | 1 | 首页旧结构（真实统计/任务日志/状态条）；用户区导航与 `workflow-nav`；compile/reviews/settings 视觉融入 |
| 4 | 数据补齐：6 道缺失工艺 + 6 道缺失图谱投影 + 分层图谱数据 | 0 | 6 道工艺资产恢复（优先旧中间产物/文件），失败条目明确标记；53 道全部有图谱可看（投影或真实旧图谱导入）；覆盖清单与证据 |
| 5 | 知识图谱（流程查询 + 详情图谱 + 工艺图谱） | 4 | 分层 `DynamicProcessGraph` + 旧版 `GraphViewer`；53 道可查；缩放/拖动/复位/全屏/展开 |
| 6 | 标准工艺文件（工艺查询 + 工艺文件库详情） | 2、4、5 | 设备选择与工艺查看（BTBU/美的）；元信息/步骤/版本/函数展示 |
| 7 | 设备执行函数（工艺页/执行中心） | 6 | 函数名称/说明/参数/顺序/对应关系/不支持项与警告；两类设备 |
| 8 | 执行中心（真实任务与日志） | 7 | 任务准备/任务关系/步骤/详情/日志/历史；真实任务记录；无设备连接时仅展示方案 |
| 9 | 例外接口：智能问答、烹饪大师复刻 | 1 | 入口/路由/API 接入位/扩展结构占位；不模拟 |
| 10 | 验收与回归 | 全部 | 逐页视觉验收 + 数据真实性验收 + 53 道全覆盖清单 |

---

## 10. 每页视觉验收标准（1440×900，对照旧版截图与测量 JSON）

> 统一要求：截图与 `measure-old.json` 中同一选择器的关键数值误差 ≤ 2px（字体/间隔/圆角），颜色误差为 hex 完全一致或 ΔE≤1；页面不得出现旧版不存在的“重新设计”式板块；V2 新增真实功能允许存在但视觉须服从旧版体系。

| 页面 | 验收项（逐条通过） |
| --- | --- |
| 首页 | ① 无侧栏，主内容 `padding:0 32px`（hero x=32、宽 1376）；② `.home-hero` 1376×431、`grid 830/370 gap 70`、padding 52、radius 26、阴影 `0 22px 70px rgba(76,61,43,.08)`；③ h1 64px/760 两行、kicker 11/700 暖橙、主按钮 46px 高 radius 8；④ 右栏任务日志 370×297、radius 18、标题结构一致（无假任务时展示空态）；⑤ 工作区 2 卡 680×195、radius 18、桃/绿底、序号 01/02；⑥ 资源统计 6 卡 3 列×2（435×134、radius 12、padding 16），数值等宽字体；⑦ 状态条 4 格（仅真实状态）；⑧ 无旧版不存在的“工作流程”右栏替换旧任务日志（若保留工作流卡需放入非 hero 区域） |
| 菜谱库 | ① PageHeader eyebrow 11/700 大写 + h1 34/760 + 右侧两按钮（40 高 radius 9）；② 5 统计卡 1156×84（5 等分、数值 24px 等宽）；③ 工具条 1156×88/radius 10、按钮/控件 34 高；④ 网格 3 列 375 宽 gap 15；⑤ 卡片 375×330 竖排（封面 154 高、分类角标、标题 14/700、meta 10、状态、ID、编辑/删除 27 高小按钮）；⑥ 仅显示 53 道；⑦ 详情 hero 260/831、facts 4 项、2 列卡片 570/570 gap 15 |
| 视频库 | ① 页头 `VIDEO LIBRARY / 02` + 上传按钮；② 工具条 1156×88（或 65）；③ 网格 2 列 570.5 gap 15；④ 卡片 571×173 `220px 1fr`、缩略 220×143 深底 `#13243b`、radius 18、标题 13/700、meta 10；⑤ 绑定下拉 286×31 且仅列 53 道；⑥ 上传/预览/删除真实可用；⑦ 无识别进度条/识别百分比模拟元素 |
| 工艺文件库 | ① 列表态 7 列（文件编号/菜谱/设备/版本/创建时间/状态/操作）min-width 1040、行高 42、表头 `#f5f8fb`、9px 等宽；② 工具条搜索 1156×65；③ 详情态返回行 + 元信息 4 卡 281.5 gap 10 + 操作行 + 图谱卡 + 版本卡（行 51 高 radius 6 `#f2f6ff`）+ 步骤 + 查看器；④ 终端块 `#15243a` 等宽 10px radius 6；⑤ 列表仅 53 道范围、状态/缺失标注真实；⑥ 无模拟数据/无假版本 |
| 设备库 | ① 页头 `DEVICE LIBRARY / 03`（新增按钮按后端能力决定显示/禁用）；② 工具条 1156×65；③ 监控 4 卡 280×56 radius 14（仅真实指标）；④ 网格 2 列 570.5 gap 15；⑤ 卡片 571×301、icon 42×42 radius 10 底 `#e9f1fd`、类型·类别、状态 Badge、能力 Badge、ID、操作；⑥ 设备名/能力与 `/api/devices` 真实一致；⑦ 无温度/在线假状态；⑧ 编辑弹窗仅在后端支持时可用 |
| 视频转菜谱 | ① 独立页面，用户导航入口第一位；② 页头 + 样本条 1156×147（175+937、单卡 228×117 radius 14 桃色底）；③ 工作区 `369.72/770.28 gap 16`，左视频面板 370×881（视频区 328×355 深底 `#121d2d`、radius 7），右结果卡 770×881、`205/523` 结果网格；④ 真实视频可播放/真实菜谱可选（仅 53 道）；⑤ 无模拟识别进度、无假步骤生成；无能力时明确“未接入”状态 |
| 流程查询 | ① PageHeader `PROCESS GRAPH / 02` + 用户区 4 步导航（或旧版下一步按钮）；② 输入卡 1156×439、`342/754 gap 18`、左侧控件 36 高 radius 6 11px、`RecipeDisplay` 754×331；③ 图谱查看器 1156 级、header 高 69、工具按钮 33×30 radius 5 10px、radius 9；④ 缩放 0.5–2、lightbox 0.5–5、拖拽、复位、Esc、遮罩关闭、下载 SVG、点击画布放大；⑤ 分层 L0–L4 展开/收回（真实层级）；⑥ 53 道均有图可看（缺失时明确标注，不空白假造） |
| 工艺查询 | ① 页头 `PROCESS FILE / 03`；② 输入卡两栏（菜谱+设备 select 高 36 + 摘要 + 生成按钮 + ProgressIndicator；右 `RecipeDisplay`）；③ 结果查看器按设备分支（BTBU 函数列表/终端 `#15243a`；美的 `.midea-workflow-list` 渐变卡）；④ 保留四层步骤树；⑤ 输出摘要 版本/步骤/状态真实；⑥ 空态 `processing-empty-large` 样式；⑦ 53 道范围、6 道补齐或明确缺失 |
| 执行中心 | ① 页头 `PROCESS EXECUTION / TASK CENTER` + Badge“未连接真实设备”语义；② 任务准备卡 1156×270（3 选择器 327/327/426 gap 16、select 36 高、按钮行 4 个）；③ dispatch-overview 320/821、流程 3 节点 active 深蓝 `#10284f`；④ 主网格 791/350：左步骤表（行 36 高、8px 等宽、警告勾选、开始/取消按钮），右任务详情 + 日志；⑤ 任务记录卡 1156×179；⑥ 无自动推进/假日志；未连接设备时“开始执行”不产生“已执行”假状态 |
| 智能问答 / 烹饪大师复刻（例外） | 不作为视觉验收项；仅验收：入口存在、路由可进入、API 接入位/扩展结构存在、无模拟结果冒充真实能力 |

**全局视觉验收（所有页面）**：字体族/字号阶梯/字重与旧版一致（含数字等宽回退）；主色与管理区/用户区/首页各自主题色一致；卡片圆角/内边距/阴影分层一致；按钮高度/圆角/字重与 hover 一致；输入控件 36px 高/radius 6/13px 级一致；focus-visible 可见且风格统一；断点行为（1600/1200/900/760/480 参考旧版，V2 现有 1150/900/760/650 可映射）不破版；无横向滚动条（桌面 1440）。

---

## 11. 结论：如何以最少代码改动恢复旧版视觉效果，同时保留 V2 全部真实业务能力

1. **先锁数据边界，再谈视觉**：V2 本地库现有 264 道菜谱（实测 `/api/recipes` 返回 264，53 道全部存在且未删除）。要让“菜谱库只展示 53 道、所有选择器/视频关联/图谱/工艺只允许 53 道”，**最小改动不是在每个前端页面过滤**，而是在后端增加“业务菜谱范围（allowlist）+ 归档标记”：备份后把非 53 道标记为归档（不物理删除、不改 blob），`/api/recipes` 默认只返回 53，`/api/recipes/{id}`、`/process`、`/graph`、`/execution`、视频绑定对范围外 id 返回 404/受控错误。前端所有下拉仍从 `/api/recipes` 取数，即自动只看到 53 道。这一步同时满足“只保留 53 道”和“不破坏 V2 现有数据”。
2. **视觉改动集中在“基座 + 页面组装 + 少量新组件”**：旧版与 V2 的壳层宽度（220 侧栏 / 1220 主区）已经一致，真正差异集中在 ① 字体/token、② 组件尺寸（按钮 40/46、徽章、输入 36、卡片 radius 12/18 与 padding 17/20）、③ 页面区块组装（首页 6 资源卡、菜谱库 3 列竖卡、设备卡 42 图标、流程/工艺输入卡与查看器、执行中心四段布局）。因此不需要重写 V2 前端框架，也不需要引入新依赖：以 V2 `style.css` 为基座，抽出旧版 CSS 中可复用的规则放入独立 `legacy.css` 命名空间，在 `main.jsx` 按旧版 DOM 结构重新组装页面，数据与事件继续调用 V2 现有 API（`api()` 封装）。
3. **旧组件按“可直接复用 / 必须重写”一刀切**：`GraphViewer`（交互实现可移植）、`RecipeDisplay`、`ProcessFileViewer`、`MideaWorkflowViewer`、`WorkflowNavigation`、`ProgressIndicator`、`Home/*`、`Modal/ConfirmDialog/Breadcrumb` 可移植结构/样式；凡是依赖旧 `*Store`/`simulation`/`mock/pipeline`/`localServices` 的组件（`RecipeLibrary`、`VideoLibrary`、`ExecutionCenter`、`Replication`、`RecipeToGraph` 的执行逻辑）**必须重写数据层**，仅借用 DOM 与 CSS；`GraphViewer` 的缩放/拖拽/lightbox 交互可以 1:1 移植到 V2 React 组件。
4. **三项核心资产按“数据先行、组件随后”推进**：
   - 图谱：53 道中 47 道已有投影（实测 6 道缺投影：宫保鸡丁、番茄炒鸡蛋、联调验证鸡肉土豆炖菜20261028B、西红柿炒鸡蛋、酸辣土豆丝、青椒炒肉丝），而这 6 道在旧 `graph_data/json` 均有完整 `dish_*_graph.json`；先补齐投影/导入真实旧图谱，再做 L0–L4 分层渲染与旧版查看器（保留 V2 “更新本地图谱”、节点明细、原始数据能力）。
   - 工艺：53 道中 47 道已有 process 资产，缺的 6 道与缺图谱完全同一集合；旧项目为这 6 道保留了 `intermediate/dish_*/01–04` 中间产物及部分 `graph_data/process/*.md`、`graph_data/svg/*.svg`，可逐道恢复；**无法完整恢复的字段/文件必须在 UI 与文档标记“待补齐”，绝不补造**。
   - 设备执行函数：53 道中已有 btbu 执行 artifact 30 道、midea 20 道（分别缺 23、33），且旧 `device_execution/btbu` 仅有 2 道、`midea` 2 道的真实旧文件。因此恢复“设备执行函数展示”必须以真实 artifact 是否存在为准：有则展示函数名称/说明/参数/顺序/对应关系/警告，无则显示“该设备工艺尚未生成/不支持的项”，不以旧版模拟执行文本填充。
5. **管理区与用户区的最终范围落地**：菜谱库/详情按旧版重排并保留 V2 审核/版本/四层；视频库全新前后端（V2 现无视频接口；`video_recipe_link` 表已存在但空），旧版仅 2 个真实 mp4 + 2 个无视频样本可迁移为真实样本；“视频转菜谱”实现为真实页面（真实视频/菜谱 API），**不恢复模拟识别进度**；“烹饪大师复刻”与“智能问答”按例外只留入口/路由/API 接入位/扩展结构，不做业务、不模拟；流程查询/工艺查询/执行中心按旧版布局 + V2 真实 API 重排，执行中心的任务/日志/历史需新建真实任务记录接口，无设备连接时只展示执行方案，不假装已执行。
6. **优先级与依赖**：0 备份与范围基线 → 1 设计基座（字体/变量/壳层/通用组件）→ 2 管理区四库（先菜谱库、设备库纯展示；视频库与工艺文件库需后端接口；6 道补齐前详情标注）→ 3 首页与用户区壳层 → 4 6 道工艺/图谱补齐 → 5 图谱分层与查看器 → 6 工艺查询/工艺库详情 → 7 设备执行函数 → 8 执行中心任务 → 9 例外接口 → 10 验收。**本轮只提交方案，不开始任何代码/数据/配置改动，待 GPT 审查后再进入实施。**
7. **范围边界**：不实现其他 200 多道菜谱（仅备份归档/隐藏）；不开发智能问答与烹饪大师复刻；不恢复识别进度、设备遥测、自动执行状态等模拟内容；不重构无关后端模块、不改 Compiler/Agent/Adapter 架构；不破坏 V2 现有数据与真实业务能力（审核、版本、四层资产、批量导入、真实图谱投影、真实执行工艺生成/复用等全部保留）。
