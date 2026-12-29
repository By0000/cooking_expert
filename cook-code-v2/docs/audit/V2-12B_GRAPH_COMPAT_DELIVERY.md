# V2-12B 图谱排序与历史兼容交付

日期：2026-12-17。前置提交：`b32d91120b0fee32bfd97a6428db0903f0cdd9fb`。

## 结论

**PASS：V2-12 的 53 道出图阻断已解除。** 隔离复制库实际逐道 HTTP 验收结果：53 个分层 SVG 200、53 个图谱 JSON 200 且与权威历史原文件 JSON 等值。新编译和审核恢复的严格门槛保持；全量回归没有新增失败。

本报告取代 V2-12 报告中的两项阶段结论：不再使用“仅修正一处成员判断”的按父分组口径；“1 道出图、52 道 409”是 V2-12 严格读取政策下的历史结果，不代表本轮实现。旧报告原样保留作为审计记录。

## 决定 1：旧版实际排序

- L0 单菜品，L1 保持输入顺序；L2 按 label；L3/L4 按 label 的 Python Unicode 升序全局排序。
- 已删除父节点分组辅助函数和成员判断逻辑。注释明确：旧代码用字符串 ID 与节点字典列表比较，实际全部走孤儿排序，本轮有意保持这一实际输出，不修正其设计意图。
- 测试 `old_renderer()` 原样提取旧 server.py 三个纯函数，不替换任何源码、不启动旧应用。对同一输入，去掉 V2-12 已有的额外兼容 CSS 类声明后，新旧完整 SVG 字符串逐字节相同。
- 除测试合法样本外，隔离 HTTP 读出的 **全部 53 份**实际文档，也逐一完成与原样旧函数的完整 SVG 等值比较。
- 旧宫保鸡丁 SVG 快照的 L3 顺序已增加明确断言：**加入果仁 → 快炒配菜 → 撒入花生 → 滑炒鸡丁 → 热锅起油 → 盛出装盘 → 调味翻炒 → 辅料切配 → 鸡肉腌制**，恰为 Unicode 升序。测试同时断言当前样本 L3/L4 的全局升序。
- 节点尺寸、分支色、锚点、跨层路由、标题、CSS、下载方式等其余规则保持 V2-12 实现。

## 决定 2：严格写入 / 兼容读取

| 范围 | 严格档：新编译与审核恢复 | 历史档：所有已持久化资产读取 |
| --- | --- | --- |
| 默认校验入口 | `validate_legacy_graph_json(document)`，默认 `historical=False` | 读取服务明确传 `historical=True`；SVG 默认读取档 |
| 结构 schema、字段类型/额外字段、内部 `_` 字段 | 硬错误 | 硬错误 |
| dish 编号格式、名称；查询归属 | 硬错误 | 硬错误，身份不一致 409 |
| 阶段数量、ord 连续 1/2/3 | 硬错误 | 硬错误；阶段名称为空仍拒绝 |
| 阶段名称/描述与固定定义不同 | 硬错误 | `phase_definition` 告警，按原样渲染 |
| abstracts 范围、1/2 非空、名称；steps 键/非空组/连续编号/步骤名称 | 硬错误 | 硬错误 |
| 依赖不存在于同组 | 硬错误 | 硬错误 |
| 自依赖 | 硬错误 | `depends_on_self` 告警，不修改原始数组；分层图不读取该字段 |
| 非自身的多节点依赖环 | 硬错误 | 继续硬错误，未扩大豁免范围 |
| 状态类别不在三类枚举中（state schema 原本是字符串） | 硬错误 | `state_category` 告警；ingredient 等原 schema 枚举仍严格 |
| 输入状态名称为空 | 硬错误 | 硬错误 |
| 输出状态名称为空 | 硬错误 | 保持 `output_state` 告警 |

兼容校验只影响“读取路径”，不依赖 Revision 的 valid/legacy 状态。冬笋等 V2-10 迁移 valid 菜谱也来自历史文档，因此同样走 `profile="historical"`，保留自定义阶段和历史状态类别。`source="legacy"/"compiled"` 继续表示原有数据来源分支，和校验 profile 相互独立；冬笋 `source="compiled"` 并不宣称其文档通过新写入严格档。

Compiler 的 compile、refined 恢复、`resume_from_review` 继续汇入同一个 `_finalize_result`，assemble 后执行默认严格校验，未给写入调用增加 historical 参数。新增审核恢复测试确认不合规文档仍回到 pending_review，无 Recipe/Process/graph_json 写入；合法新编译的读取结果 tolerances 为空。

历史自环仅在非递归拓扑检查的本地工作集合中忽略自身元素，没有删除或覆盖文档内的 `depends_on`。规范化函数、schema、阶段定义、Blob 和生产资产均未改动。硬错误在 SVG/JSON 读取接口仍返回 409；允许的告警不会阻断下载。

## API 与前端

- `/api/recipes/{id}/graph/layered` 增加 `profile: "historical"` 与 `tolerances: [{code,count,examples}]`，每个 code 最多三条 examples。
- `warnings` 至多一条中文聚合说明，不再逐条刷屏。真实汇总：46 道阶段定义差异共 138 处，状态类别差异共 **59 处（dish 50、device 9）**；6 道历史自环共 **18 处**；韭菜花炒肉无告警。未发现需要空输出名称豁免的历史文件。
- 前端只增加一条非阻断说明和可折叠 examples；不显示“校验通过/严格合规”，不改变页面结构、来源切换、下载按钮、次要语义图入口，不改 `frontend/src/legacy/*`。
- 读取和导出过程中没有回填 `graph_json`、替换阶段定义、修复状态类别、删除自环或切换权威副本。

## 文件清单

| 文件 | 修改 |
| --- | --- |
| `src/cooking/cdm/legacy_graph.py` | 两档读取规则、聚合 tolerances、兼容 warnings |
| `src/cooking/graph/legacy_json.py` | 重导出新的 tolerances 函数 |
| `src/cooking/graph/legacy_source.py` | 所有持久资产统一历史读取档、返回 profile/tolerances；硬错误继续拒绝 |
| `src/cooking/graph/layered_svg.py` | L3/L4 全局 label 排序、读取默认 historical=True |
| `src/apps/api/main.py` | 分层接口透出 profile/tolerances，SVG 明确使用读取档 |
| `frontend/src/layered.jsx` | 非阻断聚合提示和可折叠 examples |
| `frontend/check-interface.mjs` | 聚合提示渲染断言及可选隔离 API 三道代表菜检查 |
| `tests/unit/test_layered_svg.py` | 原样旧函数比较、全局排序与旧快照顺序证据 |
| `tests/unit/test_legacy_graph_json.py` | 原 52 xfail 改正向断言；审核恢复严格拦截、历史硬错误检查 |
| `tests/unit/test_legacy_graph_api.py` | 历史/valid 导入读取兼容、无回填、合法新编译无告警、硬错误 409 |
| 本报告 | 交付与逐菜谱证据 |

## 检查结果

| 命令 / 检查 | 结果 |
| --- | --- |
| `py -3.12 scripts/run_phase1_checks.py tests/unit/test_legacy_graph_json.py tests/unit/test_layered_svg.py tests/unit/test_legacy_graph_api.py` | **100 passed**（首次定向运行），无 xfail |
| `py -3.12 scripts/run_phase1_checks.py tests -ra` | **282 passed、7 failed**，无 xfail；相同七项基线失败，无新增失败 |
| `py -3.12 scripts/run_phase1_checks.py tests/unit/test_layered_svg.py` | **10 passed**，包含最终新增的旧快照 L3 顺序断言 |
| `node frontend/check-interface.mjs` | **PASS**；使用 `COOKING_CHECK_API=http://127.0.0.1:8012`、`COOKING_CHECK_GRAPH_COMPAT=1`，对宫保鸡丁、西红柿炒鸡蛋、冬笋实际 GET 默认分层接口，SVG 非空且有聚合告警 |
| `cd frontend; npm run build` | **PASS**，无新增依赖 |
| 53 道实际 HTTP：SVG | **53/53 HTTP 200**，profile 均 historical |
| 53 道实际 HTTP：JSON | **53/53 HTTP 200**，分别与权威历史 JSON 完全等值 |
| 同一 53 份输入：新旧 SVG | **53/53 完整字符串等值**，仅排除已说明的兼容 CSS 声明 |
| 同一 53 份输入：严格校验 | **52 份仍拒绝，1 份通过**，新写入门槛未放宽 |
| 生产 Registry + assets | **1671 文件** SHA-256、mtime 前后完全一致，无新增/删除 |
| 用户已有工作区修改 | 与开工快照 diff 完全相同，没有暂存或提交 |
| 浏览器视觉截图 | **NOT VERIFIED**；沿用 SVG 结构/旧函数等值证据，未反复调整浏览器宿主 |

最后补充了文档或 dish 字段类型错误仍返回 409 的边界用例，定向 API 检查 7 passed；最终全量结果为上表 282 passed、7 failed。

七项失败与 V2-12 完全相同：旧“不能有 Agent”断言、已有数据路径字面量、已有根路径定位、已有 Agent 长提示词、用户开工前删除 secrets 模板、旧七表断言、neo4j 可选依赖检查。本轮没有修复、隐藏或跳过它们。

验收通过只读 SQLite backup 和文件复制建立 `.tmp/v2-12b/http-<UUID>/` 隔离库，启动本轮临时 8012 HTTP 服务；验收后服务已停止。没有让验收 API 连接生产库，没有调用真实 LLM、Neo4j 或设备。

本地证据（不提交临时数据库/运行资产）：`.tmp/v2-12b/production-before.json`、`production-after.json`、`user-before.diff`、`http-results.json`、`summary.json`、`frontend-check.log`、`full-tests.log`、`full-tests-final.log`。重现脚本为同目录 `accept.py`；它只在 UUID 临时目录写入。

## 收尾与未做项

- 原有 8003 后端未被强杀或重启。**需要负责人在原服务终端重启后端，才能加载 V2-12 新路由及本轮兼容行为**；之后强制刷新前端。
- 未新增动态展开、全量图谱接口或 Neo4j 同步；真实浏览器视觉截图仍 NOT VERIFIED。
- 旧项目、生产资产、原 schema、新编译严格规则、LLM 提示词、设备功能与其它页面保持原样。停止在 V2-12B 范围。

## 53 道逐项验收

下面路径均为旧工程相对路径，表示已迁移 Blob 的来源；实际 HTTP 验收读取隔离复制库。P=阶段定义差异，S=状态类别差异，D=历史自环；无告警记为 0。

| Recipe ID | SVG | JSON / ???? | P | S | D | ????? |
| --- | --- | --- | --- | --- | --- | --- |
| `dish_冬笋炒肉丝` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_冬笋炒肉丝_graph.json` |
| `dish_南瓜粉蒸排骨` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_南瓜粉蒸排骨_graph.json` |
| `dish_发酵酸奶` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_发酵酸奶_graph.json` |
| `dish_吉祥如意八宝饭` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_吉祥如意八宝饭_graph.json` |
| `dish_和风柚子酱烧鲷鱼` | 200 | 200 / True | 3 | 2 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_和风柚子酱烧鲷鱼_graph.json` |
| `dish_地三鲜` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_地三鲜_graph.json` |
| `dish_宫保鸡丁` | 200 | 200 / True | 0 | 0 | 3 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_宫保鸡丁_graph.json` |
| `dish_川味烤鱼` | 200 | 200 / True | 3 | 2 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_川味烤鱼_graph.json` |
| `dish_干煸豆角` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_干煸豆角_graph.json` |
| `dish_干豆角炒腊肉` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_干豆角炒腊肉_graph.json` |
| `dish_意大利水果派` | 200 | 200 / True | 3 | 2 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_意大利水果派_graph.json` |
| `dish_手撕包菜` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_手撕包菜_graph.json` |
| `dish_枸杞百合蒸鸡` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_枸杞百合蒸鸡_graph.json` |
| `dish_桃胶雪燕糖水` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_桃胶雪燕糖水_graph.json` |
| `dish_泡椒猪皮` | 200 | 200 / True | 3 | 3 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_泡椒猪皮_graph.json` |
| `dish_洋葱炒肉片` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_洋葱炒肉片_graph.json` |
| `dish_清炒小菜` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_清炒小菜_graph.json` |
| `dish_清炒山药` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_清炒山药_graph.json` |
| `dish_清炒时蔬` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_清炒时蔬_graph.json` |
| `dish_清炒油麦菜` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_清炒油麦菜_graph.json` |
| `dish_清炒西兰花` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_清炒西兰花_graph.json` |
| `dish_港式菠萝包` | 200 | 200 / True | 3 | 2 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_港式菠萝包_graph.json` |
| `dish_烤秋刀鱼` | 200 | 200 / True | 3 | 2 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_烤秋刀鱼_graph.json` |
| `dish_焗口蘑配鱼子酱` | 200 | 200 / True | 3 | 2 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_焗口蘑配鱼子酱_graph.json` |
| `dish_番茄炒鸡蛋` | 200 | 200 / True | 0 | 0 | 5 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_番茄炒鸡蛋_graph.json` |
| `dish_白灼生菜` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_白灼生菜_graph.json` |
| `dish_笋尖炒肉` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_笋尖炒肉_graph.json` |
| `dish_糟卤鸭` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_糟卤鸭_graph.json` |
| `dish_联调验证鸡肉土豆炖菜20261028B` | 200 | 200 / True | 0 | 0 | 4 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_联调验证鸡肉土豆炖菜20261028B_graph.json` |
| `dish_脆皮乳鸽` | 200 | 200 / True | 3 | 2 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_脆皮乳鸽_graph.json` |
| `dish_芝士虾仁披萨` | 200 | 200 / True | 3 | 2 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_芝士虾仁披萨_graph.json` |
| `dish_花旗参炖鸡汤` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_花旗参炖鸡汤_graph.json` |
| `dish_芹菜炒肉丝` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_芹菜炒肉丝_graph.json` |
| `dish_苹果烤猪排` | 200 | 200 / True | 3 | 2 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_苹果烤猪排_graph.json` |
| `dish_茭白丝炒肉丝` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_茭白丝炒肉丝_graph.json` |
| `dish_荷兰豆炒腊肉` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_荷兰豆炒腊肉_graph.json` |
| `dish_蒜苗炒腊肉` | 200 | 200 / True | 3 | 3 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_蒜苗炒腊肉_graph.json` |
| `dish_蒜蓉上海青` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_蒜蓉上海青_graph.json` |
| `dish_蒜蓉空心菜` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_蒜蓉空心菜_graph.json` |
| `dish_蒜蓉西兰花` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_蒜蓉西兰花_graph.json` |
| `dish_蚝油包生菜` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_蚝油包生菜_graph.json` |
| `dish_西红柿炒土豆片` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_西红柿炒土豆片_graph.json` |
| `dish_西红柿炒鸡蛋` | 200 | 200 / True | 0 | 0 | 1 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_西红柿炒鸡蛋_graph.json` |
| `dish_酱爆茄子` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_酱爆茄子_graph.json` |
| `dish_酸辣土豆丝` | 200 | 200 / True | 0 | 0 | 2 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_酸辣土豆丝_graph.json` |
| `dish_酸辣土豆肉丝` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_酸辣土豆肉丝_graph.json` |
| `dish_醋溜图土豆丝` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_醋溜图土豆丝_graph.json` |
| `dish_青椒炒土豆片` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_青椒炒土豆片_graph.json` |
| `dish_青椒炒肉丝` | 200 | 200 / True | 0 | 0 | 3 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_青椒炒肉丝_graph.json` |
| `dish_韭菜花炒肉` | 200 | 200 / True | 0 | 0 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_韭菜花炒肉_graph.json` |
| `dish_鱼香茄子` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_鱼香茄子_graph.json` |
| `dish_鸡头米浓汤烩羊肚菌` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_鸡头米浓汤烩羊肚菌_graph.json` |
| `dish_黑木耳炒山药` | 200 | 200 / True | 3 | 1 | 0 | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_黑木耳炒山药_graph.json` |
