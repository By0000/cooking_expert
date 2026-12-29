# V2-11 Phase 1 实施与验收交付

日期：2026-12-16。依据用户正式指令及 `V2-11_PHASE1_IMPLEMENTATION_PLAN.md` 实施。本轮只完成 Phase 1，等待 GPT 验收，不进入 Phase 2。

## 实际实现

### 第一批：底层接线

- CompileResult 返回真实 refined 内容；完整编译、细化阶段恢复、审核恢复成功后均携带该层，保存时不再丢弃。
- 内存文本输入透传 source_ref，保留来源文件名；source_hash仍由实际原文内容计算，source_name不冒充来源凭证。
- 编辑当前契约兼容的已有菜谱时保留recipe_id，标准化、分组、Canonical中的编号一致。改名不会静默生成另一主身份。
- 新建/导入同名相同业务内容复用，同名不同内容返回duplicate_conflict；只有明确目标的编辑才追加版本。业务请求比较剔除审计时间/来源标签，未改持久化指纹算法。
- 新建RecipeService与ReviewService。schema.sql仅追加recipe_metadata、reviews、review_events及索引，原资产表定义不变。
- Registry增加可嵌套事务边界，原put/add_edge/record_attempt在业务事务内不提前commit。保存Recipe、Process、关系及审核完成标记共享一个BEGIN IMMEDIATE事务。

### 第二批：后端业务

- 列表支持名称/编号搜索、分类/管理标签/编译器标签、资产生命周期、工艺新鲜度和已删除筛选；详情返回四层、版本、可编辑性、元数据、关联待审核任务。
- 生命周期字段asset_state为valid/legacy/deleted；freshness为current/stale/unverified。兼容旧响应status，但界面不把HIT/MISS作为永久生命周期筛选。
- 分类/标签独立metadata管理；软删除与恢复只改metadata，不删除资产、revision、图谱或设备文件。
- Raw异步编辑全流程重新编译；Refined异步编辑只恢复structure/validate/finalize，要求已有真实refine provenance，保留原Raw。
- TXT/MD/JSON经已有适配器和异步job处理；前端逐文件顺序提交，后端统一并发限制、超时、SSE结果与单文件错误。
- 审核创建/列表/详情/结构化修改/批准/拒绝/恢复/历史持久化。批准本身不写资产，恢复重新校验成功才写Canonical和Standard Process。
- 校验失败返回pending_review；异常或冲突成为resume_failed可重试；completed重复恢复返回已提交版本。
- Agent编译与普通同步API、异步job共用RecipeService结果持久化，包括pending_review落库和refined保存。没有新增Agent工具。
- API拒绝客户端传入服务端file_path，不从用户指定路径读取文件。输入类型受限，单份业务输入上限两兆；source_name只保留文件名。

### 第三批：React工作台

- 菜谱管理：服务端筛选、生命周期与新鲜度、分类和标签、逻辑删除、回收站恢复。
- 四层详情：原始文本/对象、细化层、Canonical、Standard Process独立页签；缺失层明确说明，Canonical/Process只读。
- Raw/Refined编辑器、异步结果及待审核入口；保留原结构化录入表单与单JSON预览导入。
- 批量JSON/TXT/MD导入：逐文件状态、阶段、失败原因、冲突、审核或菜谱跳转；失败继续后续文件。卸载关闭订阅，不声称取消已开始的后端任务。
- 人工审核页：状态队列、问题、结构化对象编辑、保存/格式化、批准并恢复、拒绝确认、恢复重试、历史快照、完成后跳菜谱详情。
- 保留原Agent、设备、图谱、工艺、文件和设置页面。未引入新框架、路由库或localStorage。

## 实际业务流程演示：PASS（隔离环境）

复现：`python scripts/demo_phase1_workflow.py`。
结果：`docs/audit/V2-11_PHASE1_DEMO.json`。14个业务步骤经过真实FastAPI TestClient、Compiler、AssetStore和SQLite，模型响应由脚本化测试提供者返回，没有真实网络请求。

1. 新建菜谱，实际Compiler生成带错误自环的结构化结果，校验后进入持久审核队列。
2. GET审核详情，修改自环与步骤名称，保存、批准。
3. 恢复重新校验，保存Recipe revision 1和Process revision 1，四层重新查询全部非空。
4. 重复恢复返回同一版本，revision数量不变。
5. Raw编辑保持原recipe_id，追加Recipe revision 2，重新查询Raw为修改原文。
6. Refined编辑仅恢复后续阶段，保持编号并追加Recipe revision 3。
7. TXT、MD经真实适配器与异步job导入，Raw正文保留，Canonical source_ref为文件名，source_hash来自正文。
8. 修改分类/标签并筛选；逻辑删除后默认列表隐藏、详情仍可读；恢复后列表重新出现。

演示数据库位于证据记录的`.tmp/phase1-demo/...`，不是运行库。测试替身验证接线与业务行为，不等于真实模型生成质量通过，也不是浏览器点击演示。

## 定向验收

| 检查 | 结果 |
| --- | --- |
| 新菜谱/审核服务、受影响AssetStore/Agent/Graph、Compiler恢复及边界测试 | PASS：38项 |
| 并发审核恢复 | PASS：两个连接恢复同任务仅一对revision |
| 恢复保存资产后、完成标记前注入异常 | PASS：事务回滚，恢复失败可重试，最终revision 1 |
| 校验失败、拒绝、目标删除后恢复、同名冲突 | PASS：状态正确、资产不被错误覆盖 |
| Refined恢复只调用structure任务 | PASS |
| 前端生产构建 | PASS：20模块，React/Vite原架构 |
| 中文静态渲染 | PASS：19项，包括人工审核、筛选、四层、编辑器、批量导入与原有页面 |
| 现有工作区与运行库保护 | PASS：原用户文件和运行数据库SHA保持一致；已有界面检查原断言保留，仅增量补充 |
| 浏览器实际点击、真实模型结果 | NOT VERIFIED：本轮未进行真实浏览器或外部模型验收 |

测试命令：

```powershell
python scripts/run_phase1_checks.py tests/unit/test_recipe_management.py tests/unit/test_review_workflow.py tests/unit/test_asset_store.py tests/unit/test_agent_integration.py tests/unit/test_graph.py tests/compiler_legacy/test_pipeline_recovery.py tests/compiler_legacy/test_pipeline_branches.py tests/boundary/test_no_destructive_routes.py
cd frontend
node check-interface.mjs
npm.cmd run build
```

现有`.venv`没有pytest，但系统Python有pytest 9.1.1，无须安装依赖。默认pytest临时目录因Windows权限失败，测试入口提供普通工作区隔离目录，不放宽业务断言。唯一警告为Starlette现有httpx TestClient弃用提示，不是测试失败。前端检查检测不到常驻服务，明确跳过真实HTTP资产展示。

## 实际修改文件清单

| 文件 | 用途 |
| --- | --- |
| src/cooking/compiler/pipeline.py | refined返回、稳定编辑编号、来源标签透传 |
| src/cooking/compiler/stages/adapt.py | 内存输入来源传给已有适配器 |
| src/cooking/compiler/standardize/standardizer.py | 可选目标recipe_id |
| src/cooking/infra/asset_store.py | 同名冲突/复用、refined默认保存、事务保存Recipe与Process |
| src/cooking/infra/registry/sqlite.py | 可嵌套应用事务边界，保留put语义 |
| src/cooking/infra/registry/schema.sql | 仅追加三张业务表和索引 |
| src/cooking/recipes/__init__.py、service.py | 菜谱管理业务服务 |
| src/cooking/reviews/__init__.py、service.py | 审核持久化、历史、幂等恢复 |
| src/apps/api/main.py | 管理/审核路由、统一同步与异步结果处理 |
| src/cooking/agent/service.py | 复用统一结果保存 |
| frontend/src/api.js | 共享API、异步订阅、错误与卸载处理 |
| frontend/src/recipes.jsx | 菜谱管理、四层、编辑器、批量导入 |
| frontend/src/reviews.jsx | 人工审核工作台 |
| frontend/src/main.jsx、presentation.js、style.css | 页面接入、中文状态、响应式样式 |
| frontend/check-interface.mjs | 保留原检查，增量增加Phase1组件检查 |
| tests/unit/phase1_helpers.py、test_recipe_management.py、test_review_workflow.py | 网络隔离的定向测试 |
| scripts/run_phase1_checks.py、demo_phase1_workflow.py | 工作区临时目录测试入口与业务演示 |
| docs/audit/V2-11_PHASE1_DELIVERY.md、V2-11_PHASE1_DEMO.json、V2-11_PHASE1_VALIDATION.json | 交付说明、演示和保护验证 |

## 启动方式

后端（新终端）：

```powershell
cd D:\work\cook-code-v2
.\.venv\Scripts\python.exe -m apps.api.main
```

访问`http://127.0.0.1:8003/`即可使用已构建的前端。不要在已有服务占用8003时启动第二个后端；确认原进程后在原终端停止再启动。

前端开发模式（另一个终端，可选）：

```powershell
cd D:\work\cook-code-v2\frontend
npm.cmd run dev -- --host 127.0.0.1
```

开发页默认`http://127.0.0.1:5173/`，Vite已有代理指向8003。前端修改后用`npm.cmd run build`更新后端静态页面。
首次业务连接通过现有Registry初始化自动追加三张空表，无需删除或迁移运行库；本轮未连接运行库写入新DDL，未批量改写Legacy。正式使用前可成套备份Registry和assets。

## 未实现与真实限制

- 210道数值ID和其他不以dish_开头的历史身份不能在保持原编号的同时编译为当前Canonical，因为现有契约要求dish_编号。本阶段不修改契约、不静默重命名，界面禁用这类编译编辑并说明可保留历史后作为新菜谱导入；元数据和删除恢复仍支持。这是有意暴露的历史契约限制。
- 无Refined层或缺少真实refine provenance的旧资产不能直接进入Refined编辑恢复；必须显式编辑Raw重新编译。未补齐45份旧资产的Refined层。
- 历史Legacy Review归档不会自动导入新审核队列；此轮只处理新产生的审核任务。拒绝为终态，重新提交可创建新任务，没有新增reopen功能。
- 业务演示使用可编程模型替身；未验证真实模型、生产服务或浏览器点击。实际新建/Raw/Refined结构化需要已配置模型服务，审核恢复本身不调用模型。
- JSON导入仍要求当前简单菜谱结构，不新增旧包装格式适配；文件逐份最多两兆，后台任务状态仍沿用现有内存job，进程重启后job进度不保留。审核和完成资产已持久化。
- SQLite事务保证资产记录与审核完成标记共同提交；Blob沿用既有文件写入。回滚可留下未被Registry引用的临时生成Blob，重试覆盖同一未提交版本路径，不会增加已提交revision。本轮不引入Blob垃圾回收。
- 图谱、Neo4j、设备Adapter、Standard Process V1.2模块及Golden均未修改。新编译后已有图谱/设备派生资产可能变旧，继续使用原有显式查询/生成能力处理，没有自动同步或派发。

## Git与停止条件

原有README、本地config、用户删除secrets.toml.example、.workbuddy、独立审查/方案文件保持原样，不混入提交。check-interface.mjs此前为未跟踪已有文件，本轮保留其原检查并加入必要新检查，作为Phase1验收源码提交。
运行数据库、assets、备份、依赖和密钥不提交。实现提交SHA在交付回复给出，也可用`git log -1 --format=%H -- docs/audit/V2-11_PHASE1_DELIVERY.md`定位。
Phase1实现及限定验收完成，等待GPT验收，不进入Phase2。
