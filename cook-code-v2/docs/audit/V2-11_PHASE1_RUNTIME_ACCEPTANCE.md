# V2-11 Phase 1 实际运行验收与收尾

日期：2026-12-17。结论：运行服务、历史只读查询、受控HTTP业务闭环及一次真实模型编译通过；真实浏览器操作仍为NOT VERIFIED，等待负责人补验和GPT确认，不进入Phase2。

## 1. 启动与访问

- 当前系统已可访问：`http://127.0.0.1:8003/`，后端提供构建后的React页面，入口HTML和引用的脚本/样式均HTTP 200，无需再启Vite。
- 最初Get-NetTCPConnection没有返回监听记录，启动后端尝试因8003占用失败并退出。随后netstat确认已有PID 45744监听；没有留下第二个后端，没有结束原进程。
- 既有服务具备Phase1筛选、四层详情和审核路由；健康版本字段仍为2.9.0，因此版本判断依据实际路由/字段而非该字符串。进程完整命令行查询被Windows权限拒绝，路径可读为系统Python；未伪称掌握其启动终端。
- `/api/config/status`确认资产位置为`D:\work\cook-code-v2\var\graph-demo\registry.sqlite3`和同目录`assets`。
- LLM与Neo4j配置均存在；真实LLM通过下述一次编译验证。Neo4j仅核对配置状态，未连接或同步。没有输出密钥、覆盖配置或读取旧项目密钥。
- 本轮修复后的前端已经构建，现有8003会提供新静态产物；后端提前复用修复尚需在原服务终端重启加载，本轮未强行停止未知启动方式的既有进程。

## 2. 实际业务检查

| 项目 | 结果及证据边界 |
| --- | --- |
| 迁移菜谱列表 | PASS，实际8003 HTTP读取265个原有主身份，47有效、218 Legacy；本轮新增1个专用测试身份后列表为266 |
| 菜名搜索 | PASS，冬笋搜索返回2个身份（含独立Raw），没有把历史身份合并 |
| 分类、标签、生命周期、新鲜度筛选 | PASS，实际GET筛选有真实返回，Valid/Legacy与freshness分别生效；样例分类27条、样例标签28条 |
| 四层详情 | PASS（API），数值ID原始菜谱、宫保鸡丁Refined与空Process、冬笋Canonical/Process与空Raw均读取实际内容；没有补造层 |
| 历史版本入口 | PASS（API），冬笋隔离历史副本可查询，主资产未覆盖 |
| Raw/Refined编辑 | PASS（隔离实际HTTP），原Recipe ID不变，Raw追加revision 2，Refined仅恢复后续阶段并追加revision 3，旧版本保留 |
| TXT/MD导入 | PASS（隔离实际HTTP），实际适配器、异步job、原文及来源文件名正常；并非浏览器文件选择验收 |
| JSON录入/批量状态 | 结构化新建、job和SSE通过；前端批量入口及逐文件状态经源码/静态渲染检查，实际浏览器文件选择与批量点击NOT VERIFIED |
| 逻辑删除、回收站恢复 | PASS（隔离实际HTTP），列表隐藏、详情保留deleted、恢复后重现；没有删除正式历史资产 |
| 人工审核闭环 | PASS（隔离实际HTTP），新建→pending_review→查询问题→修改保存→批准恢复→四层保存→详情查询；审核及历史写入隔离SQLite |
| 拒绝、失败重试 | PASS（隔离实际HTTP），rejected终态、受控恢复异常落resume_failed、再次恢复成功；前端有对应状态/按钮，实际点击NOT VERIFIED |

受控场景复用既有演示及模型替身，但本轮通过真实uvicorn监听和HTTP请求运行，不是TestClient。临时随机端口55129上的完整14步骤演示结束后已停止；额外状态检查的临时服务也已停止。所有写入都在`.tmp/phase1-demo/23fa285678d54dadbb4130c5390a5af1`隔离资产中，不与历史资产混写。没有重复并发审核/事务崩溃测试。

## 3. 发现并修复

1. **相同原文再次提交先调用模型才复用**：在RecipeService中，对原始内容哈希完全一致、Canonical记录同源、Process有效的已有资产提前复用，不再进行模型请求。原文变化继续走编译和既有冲突策略。定向新增测试1项通过；以真实模型生成的测试资产重复调用业务服务返回HIT，Compiler被拦截为“调用即失败”，确认没有再次请求模型或增加revision。此修复在当前源码中通过，既有8003内存代码须重启后生效。
2. **编辑结果跳转仍被编辑弹窗遮住**：同一Recipe ID不触发组件重新挂载，结果“查看菜谱”原回调没有关闭编辑器。现在跳菜谱先关闭并刷新，跳审核先关闭再导航。代码路径核对通过；浏览器点击仍待负责人验收。
3. **批量导入后端错误被误报为连接中断**：共享SSE工具现在读取后端error事件中的具体message，真正断连才使用通用提示。定向模拟error/网络断连/complete事件通过，且都关闭订阅。

## 4. 修改文件

- `src/cooking/recipes/service.py`：相同来源有效资产在模型调用前复用。
- `tests/unit/test_recipe_management.py`：仅新增上述修复的定向用例。
- `frontend/src/api.js`：保留后端任务错误原因。
- `frontend/src/recipes.jsx`：编辑结果跳转关闭弹窗并刷新。
- 本报告。没有新增业务模块、修改数据契约、设备算法或图谱逻辑。

最终`npm.cmd run build --prefix frontend`通过。`node check-interface.mjs`通过19项已有静态检查及3项真实HTTP资产渲染检查（食材、工艺、图谱）；这不等于浏览器验收。只运行新修复相关的1项pytest、SSE工具定向检查，没有全量Replay或历史验收套件。

## 5. 一次真实模型最小验收

- 使用当前V2配置，在实际8003提交一次新菜谱：`运行验收专用20261217清炒西葫芦`，结构化输入含西葫芦、油、盐及三条做法。
- job：`2828a502852e40aab89e4ad04c97432e`。没有替换线上Gateway/模型，经过已有Gateway真实标准化、精细化、结构化流程。
- SSE实际返回adapt、standardize、refine、structure、validate五阶段及complete；结果MISS，Recipe/Process均revision 1。
- Recipe ID：`dish_运行验收专用20261217清炒西葫芦`。真实GET确认Raw/Refined/Canonical/Standard Process全部保存且可查询，生命周期valid、新鲜度current。
- 已通过API标记分类“运行验收测试”、标签“验收专用”“20261217”，方便负责人辨认；未再次真实编译，未污染历史菜谱。页面真实进度显示因浏览器限制NOT VERIFIED，API/SSE进度已验证。
- 对该资产的修复后来源复用返回HIT，模型调用0、revision不增加；没有为了验证复用再次消费模型。

日志仅留在本地`.tmp/runtime-20261217`：real-job.json、real-result.json、real-events.txt、real-reuse.json、controlled-http.json及live-readonly.json。当前库修复前快照before.sqlite3和原Blob摘要亦在此目录，不提交Git。本报告不包含密钥或提供者凭据。

## 6. 浏览器与剩余限制

computer-use技能初始化、列举Edge成功，但首次get_window_state返回`could not capture accessibility state for browser window 199396`。没有取得截图或可操作状态，没有点击/输入，没有重试宿主或调整权限。浏览器交互、页面视觉、文件选择与下载、审核完成自动跳转均NOT VERIFIED。
静态HTML、脚本、样式和真实API可访问，但不能据此宣称页面无任何视觉/点击异常。
原有非dish_历史ID编译限制、缺Refined provenance不可恢复等边界保持原样。本轮没有修改它们，也没有补造旧Refined。Neo4j真实同步不在验收范围。
原有所有资产记录、revision元信息和Blob字节与本轮前快照核对一致；只新增专用真实模型测试资产、其元数据和测试资产离线投影。旧工程、Golden、用户未提交文件及配置未修改。

## 7. 负责人操作

1. 在原后端终端停止旧进程，再在`D:\work\cook-code-v2`运行`.\.venv\Scripts\python.exe -m apps.api.main`，加载本轮后端复用修复。若8003仍占用，先确认原进程，勿重复启动。浏览器强制刷新`http://127.0.0.1:8003/`。
2. 菜谱库搜索“运行验收专用20261217”，验证筛选和四层；选择历史菜谱只读确认空层提示、历史版本下载。
3. 用新建的另一份验收专用测试菜谱或复制后测试Raw/Refined编辑，确认同编号、新版本、关闭弹窗跳转；勿编辑历史正式菜谱。模型写入会有实际调用成本，本轮已经完成一次代表性真实编译，无需重复验证模型本身。
4. 选取各一份TXT/MD/JSON测试文件及一份无效文件批量导入，检查逐文件阶段和具体错误；仅对测试菜谱执行逻辑删除、回收站恢复。
5. 人工审核选择受控场景任务，确认修改、保存、批准恢复、完成跳详情；拒绝及恢复失败重试状态已有API证据，浏览器操作仍需补验。现有受控HTTP演示数据保存在隔离库，未添加生产调试入口；负责人若需浏览器连接该场景，应由项目维护者明确指定隔离启动方式，勿将生产服务静默切到测试库。

## 8. Git与停止状态

问题修复提交：`4c6ac9c8172be6cd33b0d4b19c5fcd6e10da3c92`。最终报告交付提交以`git log -1 --format=%H -- docs/audit/V2-11_PHASE1_RUNTIME_ACCEPTANCE.md`定位，完整SHA在交付回复给出。
原有README、config/graph.toml、config/llm.toml、secrets.toml.example删除和未跟踪的用户审查/方案文件保持不动；密钥、数据库、var、.tmp和备份未提交。
收尾到此停止，等待GPT确定Phase2范围。
