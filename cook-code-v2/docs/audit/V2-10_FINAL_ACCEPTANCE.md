# V2-10 最终验收与交付收尾

## 2026-12-16 最小整改后补充

后续GPT已授权并实施最小整改，当前状态以 `V2-10_MINIMAL_REMEDIATION_REPORT.md` 为准。
冬笋冲突副本现为legacy/hit_eligible=0；valid Recipe由48变为47，主菜谱仍47。
错误关系已修复，总边由140变为94，process_to_artifact由92变为47。
必要工作台源码及API路由已提交，前文关于A+B源码未提交的限制是整改前历史记录。

正式豁免 `V2-10-WAIVER-LEGACY-GENERATIONS`：根据用户转述的GPT最终整改决策，不重建1257个Legacy归档，保留generations及254个缺失映射；3组重复gen_key分别涉及210、30、17个隔离资产，净缺失为209+29+16=254。
这些资产均legacy且hit_eligible=0，find_by_gen_key必须同时满足valid和hit_eligible=1，不能参与正常HIT。精确键值和定向验证见 `V2-10_MINIMAL_REMEDIATION_CHECK.json`。该豁免不宣称generation追溯完整。
浏览器、pytest、真实外部服务与6道自环菜谱的既有验证限制仍保留；等待GPT最终放行。

日期：2026-12-16。验收对象：当前工作区、现有迁移数据库及已提交审计材料。
迁移核心：`14dcd3d532f8ebe2077322f897e90fd899f8819e`；执行报告提交：`8d6ab4698dc60581ac7c4b2ebc8eab24fc32ac92`。
本轮未重新迁移、未修改旧工程或 Golden、未调用真实 LLM/Neo4j/设备、未写入运行资产。

## 1. 数据资产验收：PASS

统计由现有 SQLite 的只读连接取得，详见 `V2-10_FINAL_ACCEPTANCE_EVIDENCE.json`。

| 数量 | 口径与关系 |
| --- | --- |
| 265 个可查询 Recipe ID | AssetStore 菜谱列表排除 source_variant 副本后的主身份数量：210 数值 ID、53 个 final_json ID、2 个历史参考 ID |
| 266 个 Recipe 资产 | 265 个主资产加 1 个冬笋菜谱冲突副本；Asset ID 与 Recipe ID 分离 |
| 48 个 valid Recipe | Registry 状态为 valid 的 Recipe 资产数，包含冬笋冲突副本；不能直接解释为48道有效主菜谱 |
| 47 个有效主菜谱 | 当前列表状态 HIT；其余218个主身份为 legacy |
| 264 个 Raw 层记录 | 210个数值ID、53个dish ID、1个其他ID。不是独立原始菜谱数量，也不表示全部都是原始抓取文档 |
| 210 道独立原始菜谱 | 数值ID保持独立；不同来源/版本另行归档，不按名称挂到final_json身份 |
| 53 个 final_json | 53个Canonical当前可读取，其中47个可构建有效Process，6个自环Pending |
| 47 个有效 Standard Process | 迁移前1份、本轮新增46份；内容一致的既有冬笋Process复用 |
| 48 条 Graph Projection | 迁移前2条、本轮新增46条；冬笋占2条历史投影。当前查询覆盖47个有效主菜谱，不是48道菜谱 |
| 29份BTBU执行资产 | 当前valid执行文件总数；迁移前1份，本轮28份 |
| 18份Midea执行资产 | 当前valid执行文件总数；迁移前1份，本轮17份。不能解释为18道Midea菜谱 |

Raw 层唯一为空的主身份为 `dish_冬笋炒肉丝`：其既有主资产受到保护，历史带Raw版本保存在冲突资产中。其余53个dish身份包含该菜谱以外的53个带Raw身份，其中有只具备历史参考的dish身份，因此不能将该分组与53份final_json逐项等同。
其他ID `recipe-青椒炒肉丝-1794665913035` 来自历史执行文件快照，Raw为字符串；没有将它猜测关联到数值ID或dish ID。

所有1617个资产目前都只有revision 1。本次数字差异来自独立Asset、来源副本和历史投影，而不是重复计入同一资产的多个revision。总资产1617=266 Recipe+47 Process+1304 artifact；artifact包含1257 Legacy归档和47当前设备执行文件。
旧Raw归档中的644个成员条目包含210份`data/cooking_data`、210份`cooking-process/data/cooking_data`、210份集合原始资料及14份其他历史副本；不能当作644道菜谱。

## 2. 菜谱四层查询验收：PASS（数据范围限定）

现有GET接口可读取四层。非空层数：Raw 264、Refined 9、Canonical 53、Process 47。未补齐缺失历史层，未将final_json冒充独立Refined阶段。
本轮采样验证有效Canonical/Process、数值ID Raw、宫保鸡丁Refined和Pending空Process、冬笋冲突版本查询均通过。
历史原文件完整字节的全量SHA验证沿用 `V2-10_BUSINESS_CHECK.json`，本轮没有重复解码全库。

## 3. 图谱验收：PASS（离线范围）

当前图谱、食材冬笋查找接口返回正常。当前47道有效投影的去重节点1469、关系2991，沿用 `V2-10_GRAPH_SUMMARY.json`；本轮核对投影表48条均为upsert/pending，冬笋有2条。
210份raw_dag_v1只作为Legacy Graph归档，现有资产GET下载验证通过。Tool为空的原因是新版工艺没有显式工具声明，不能凭空补充。
Neo4j同步：NOT VERIFIED；本轮禁止连接，48条本地投影均pending，不能宣称已同步。

## 4. 设备执行资产验收：PASS（读取范围）

从Registry选择现有valid BTBU与Midea文件，经既有GET资产接口读取通过；历史设备执行归档GET读取通过。本轮没有重新生成设备工艺。
适配器输出存在警告或人工确认要求时仍需人工检查，valid表示当前资产状态，不代表设备已经执行。
真实设备执行：NOT VERIFIED，未访问设备。

## 5. 前端验收：PARTIAL

真实浏览器点击：NOT VERIFIED。已按computer-use技能初始化，识别到一个Microsoft Edge窗口；读取状态时工具返回：

> Computer Use has been stopped for this turn because it could not verify whether the current browser URL is allowed.

没有取得页面状态或截图，没有发送点击/输入，没有反复恢复环境。`http://127.0.0.1:8003/`及`/api/recipes`本轮均URLError，未启动、停止或重启用户服务。

| 使用项 | 验收状态 | 实际证据与边界 |
| --- | --- | --- |
| 菜谱列表、详情 | PARTIAL | 源码存在列表/详情、Raw回退，API通过；浏览器未验收 |
| Raw/Refined/Canonical/Process | PARTIAL | API通过；当前界面优先显示Canonical、Raw对象回退及Process，尚无独立四层浏览器；字符串Raw不能由表格完整展示 |
| 版本查看与下载 | PARTIAL | 当前工作区有类别、状态、下载按钮，API通过；未完成浏览器文件下载 |
| 图谱查看 | PARTIAL | GraphResult节点表存在，API通过；真实渲染/点击未验收 |
| 按食材查询菜谱 | PARTIAL | API通过；Agent图谱结果组件仅展示匹配数量，未形成可选择的匹配列表；未实际执行聊天，因为不能调用真实LLM |
| Legacy Graph下载 | PARTIAL | 版本API和归档下载API通过；按钮操作未验收；下载为带Base64原文的资产JSON信封 |
| BTBU/Midea已有执行资产查看 | PARTIAL | API可读取，版本记录可下载；执行中心主要是生成/复用入口，尚非独立已有执行资产浏览器 |

前端构建沿用上轮同一源码的成功证据；本轮源码未修改，不重复构建。不能把构建、静态源码或API通过当作浏览器端到端通过。

## 6. 必要回归：PARTIAL

- PASS：只读SQLite连接配合现有FastAPI TestClient执行14次GET检查，覆盖列表、四层、Process、冲突版本、图谱、食材查找、Legacy Graph/设备参考下载、BTBU/Midea读取与重复读取。
- PASS：读取前后assets1617、revisions1617、projections48、edges140、generations1363、attempts1保持不变；revision元信息逐条一致。只读连接从机制上禁止写入。
- PASS：重复迁移幂等沿用已有 `V2-10_IDEMPOTENCY.json`，本轮未重跑迁移。
- NOT VERIFIED：pytest测试执行。本机`.venv`没有pytest，未安装依赖、未调整环境、未运行全套历史测试。
- NOT VERIFIED：真实HTTP服务响应与浏览器点击；TestClient是进程内HTTP接口验证，不是常驻服务验收。

## 7. Git交付状态：PARTIAL

已检查status、diff stat、diff name-only及log；开始时HEAD为`8d6ab4698dc60581ac7c4b2ebc8eab24fc32ac92`。
本轮只提交验收报告、审查材料、只读证据、工作区清单和A类审查补丁，不提交运行数据。

| 类别 | 文件与处理 |
| --- | --- |
| A：明确V2-10补充 | main.jsx中的Raw对象回退、历史版本类别/状态/下载列；presentation.js中的Legacy与历史类别中文映射 |
| A+B混合 | 上述A内容嵌在此前整体中文界面改动中，无法在当前HEAD上独立应用而不带入B；源码保持原样，未整体提交，精确补丁保存为`V2-10_FRONTEND_A_ONLY.patch`供审查 |
| B：此前工作 | README.md、frontend/index.html、frontend/src/style.css、src/apps/api/main.py、src/cooking/agent/service.py，以及未跟踪components.jsx、check-interface.mjs；main.jsx及presentation.js的其他内容也属B，全部保持原样 |
| C：用户/本地 | config/graph.toml、config/llm.toml、用户已删除的secrets.toml.example不提交；secrets.toml、var、数据库、备份、venv被忽略，不进入Git |

本轮新增报告不是新的产品功能；允许作为验收交付提交。工作区文件SHA见 `V2-10_FINAL_WORKTREE_INVENTORY.json`，用于确认原修改未被改变。
迁移核心可追溯，但当前完整中文工作台仍依赖B类未提交源码和API适配。因此不能宣称从本轮Git HEAD单独检出即可重现当前完整工作台。
本报告所属最终提交可用 `git log -1 --format=%H -- docs/audit/V2-10_FINAL_ACCEPTANCE.md` 定位；最终SHA在交付回复中汇报，避免报告自引用SHA。

## 8. 未解决问题：PARTIAL

6道自环菜谱保持Pending：宫保鸡丁、番茄炒鸡蛋、联调验证鸡肉土豆炖菜20261028B、西红柿炒鸡蛋、酸辣土豆丝、青椒炒肉丝，原依赖未改。
前端、正在运行的HTTP服务及pytest仍有上述验证缺口。没有读取或核查密钥语法，旧会话的密钥错误不作为本轮结论。
A类源码未独立提交且B类依赖未交付，是Git可复现性限制，等待DeepSeek/GPT决定后续处理；本轮不擅自提交此前界面工作。

## 9. 回退与数据恢复：PASS（路径与方案），NOT VERIFIED（恢复演练）

迁移前完整备份：`var/backups/v2-10-20261216-190408-416275/registry.sqlite3`和同目录`assets`。
恢复需在确认后端已停止后，先另存当前数据库与Blob，再将同一时间点的Registry和assets一起恢复；不能只替换数据库或只替换Blob。本轮未执行恢复，也未删除任何资产。
代码回退应通过新的revert提交处理已确认范围，保持用户未提交改动；运行数据不受Git回退控制。报告、manifest和备份应一并保留。

## 10. 最终结论：PARTIAL

数据与现有API读取验收PASS，资产未发生变更。浏览器实际使用、完整工作台Git可复现交付和pytest执行尚未完成，不能作全面放行结论。
本轮到此停止，等待DeepSeek独立审查与GPT最终放行，不进入V2-11。
