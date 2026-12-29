# 烹饪知识库数据库管理系统 · CKBMS

Cooking Knowledge Base Management System 是独立运行的 React + Vite + FastAPI 管理系统。管理后端位于 `backend/`，默认 8004；它安装共享 `cook-data-core` 包后直接访问同一 SQLite 注册表和 JSON 资产，不转发到专家系统 8003，不依赖原项目前端、`node_modules`、`/#kb` 或 iframe。

## 启动

要求 Node.js 22 LTS（22.12 以上；本机验证为 22.23.2）与 npm。

```bat
cd /d D:\work\cook-database
npm install
npm run dev
```

- 新管理前端：<http://127.0.0.1:5174>
- 管理后端：<http://127.0.0.1:8004>
- 原专家前端和 8003 后端可以关闭，管理端仍可使用共享数据。
- 双击 `start.bat` 会检查 Node/npm/Python、启动本项目后端、检查健康后启动前端。不会创建第二份正式数据库。

后端未启动时，在另一个终端启动原服务：

```bat
cd /d D:\work\cookingsystem\cook-database
set PYTHONPATH=..\cook-data-core\src;.
python -m backend.main
```

PowerShell 对应命令为 `$env:PYTHONPATH = 'src'; python -m apps.api.main`。后端实际使用哪个运行库，以原服务配置为准；新前端不改变它。

如需修改代理，复制 `.env.example` 为 `.env`，填写：

```dotenv
CKBMS_BACKEND_URL=http://127.0.0.1:8004
CKBMS_PORT=5174
```

修改后重启 Vite。后端地址仅用于 Vite 服务端 `/api` 代理，不在组件内分散配置。默认严格占用 5174；端口冲突直接报错。`npm run build` 生成静态文件至 `dist`；正式静态服务器也需要配置 `/api` 反向代理，单独 `vite preview` 不提供正式后端代理。

## 页面与操作

| 页面 | 当前实现 |
|---|---|
| 数据总览 | 四层真实记录总数、三设备分布、健康状态；未开放的统计显示暂不可用 |
| 原始菜谱管理 | 名称/编号搜索、分类/标签过滤、分页、新增、TXT/Markdown/JSON 导入、原文编辑、整菜删除恢复、关联资产与历史 |
| 精细化菜谱管理 | 原文对照、食材名称/用量/单位编辑、步骤编辑、来源权限判断、独立归档恢复；无新增入口 |
| 标准工艺管理 | 独立详情、真实函数树 SVG、contains/depends_on、缩放/平移/复位/全屏、阶段描述编辑、按新 key 重读、JSON/修订历史 |
| 设备工艺管理 | BTBU机械臂/美的微蒸烤一体机/家庭明火炒菜机 查看与筛选、真实流程 SVG、条件及设备绑定；美的微蒸烤一体机 操作说明编辑；其他未核实字段只读 |
| 知识图谱管理 | 已保存旧图/语义资产节点关系、来源版本和同步登记；不调用自动生成接口 |
| 回收站与版本管理 | 四层当前可查询归档、恢复、历史修订与字段差异、来源追溯；未开放归档字段如实显示 |

保存菜谱通过现有异步任务：任务执行期间禁止重复提交；成功持久化后刷新。任务失败、网络中断、409 冲突保留当前草稿。标准/美的微蒸烤一体机 编辑先显示差异，PATCH 成功使用返回的 **新 key** 重读。历史版本仅查看；精细化只提交 `name`、`ingredients`、`steps`，保留合法的 0 和 null。

原始菜谱删除沿用原系统“整菜”软删除语义。其他三层调用独立归档接口。删除确认前读取引用与活动任务；最终是否允许仍由后端决定。恢复旧版本不将它自动提升为当前。管理前端没有执行任务、设备控制或下发按钮，调用字符串仅作为文本绘制。

## 现有后端限制

这些限制没有通过创建新业务后端规避，详见 [接口缺口](docs/BACKEND-GAPS.md)。

1. V2 `/api/recipes/{id}/graph` 可能在缺失时写投影，故本项目不调用它。已有不可变图谱资产可以绘制，V2 仅有注册表登记时显示需要严格只读内容接口。
2. BTBU机械臂 后端 PATCH 只替换整条字符串，没有参数级范围、派生文件或历史审核失效校验；当前 BTBU机械臂 参数编辑禁用。家庭明火炒菜机 写入契约尚未独立核实，保留工作流、条件与绑定可视化，编辑禁用。美的微蒸烤一体机 只编辑后端允许的 instruction。
3. 全库修改审计、历史版本总数、图谱总数、全部历史归档数量、历史归档时间/原因没有完整列表 API，统计不虚构。
4. 原后端某些 legacy / 精细化快照的来源或编号不兼容，可能只读或详情 404，页面显示错误及重试。
5. 原后端 raw/refined 的共享修订异步并发保护、工艺 PATCH 事务/审核和归档旧入口一致性仍需后端补齐。当前前端不能替代服务端原子约束。

## 测试

```bat
cd /d D:\work\cook-database
npm test
npm run build
npm run test:e2e
```

`npm test` 运行纯前端解析、校验与独立性测试。浏览器测试使用本机 Chrome，通过 Playwright 操作真实 React 页面。

`npm run test:e2e` 自动启用 **测试专用** 的原 FastAPI app 实例 `18003`，数据库/资产均位于 Python 新建临时目录；Vite 测试端口为 `15174`。测试服务导入原项目的仓库与业务服务，固定编译阶段输出，真实执行 SQLite/JSON 保存、追加版本、归档与恢复。它不使用运行库、不请求付费模型、不执行设备字符串。`tests/isolated_backend.py` 不是正式后端，不参与 `npm run dev`。通过 `CKBMS_EXPERT_ROOT` 可指定原后端源码路径；通过 `CKBMS_BROWSER_PATH` 可指定已安装浏览器可执行文件。

正式数据共享只读验证：

```bat
npm run dev
node scripts/verify-shared-data.mjs
```

该脚本只发 GET，对比直接请求原 8003 接口、新前端代理以及原 `/api/assets` 接口的 asset_id/revision。结果保存在 `docs/shared-data-verification.json`。本次测试截图位于 [docs/screenshots](docs/screenshots)，来自明确隔离的测试数据。

## 目录

```text
src/api/           HTTP 封装、菜谱、知识库、图谱请求
src/layouts/       独立导航与工作台布局
src/pages/         七类功能页面与独立资产详情
src/components/    SVG 图谱、JSON、状态标签、菜谱导入
src/hooks/         异步任务轮询
src/utils/         数据校验、差异比较、图谱适配和布局
src/styles/        独立浅色管理后台样式
scripts/           后端健康检查、共享数据只读验证
tests/             前端单元测试、真实隔离后端与浏览器测试
docs/              API、后端缺口、验证结果及截图
```

本轮所有新增文件位于 `D:\work\cook-database`，没有修改或删除原专家系统前端模块。
