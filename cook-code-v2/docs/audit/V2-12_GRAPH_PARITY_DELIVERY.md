# V2-12 旧格式图谱 JSON 与分层 SVG 交付

日期：2026-12-17。开工基线：`3ce9544d4d9def389691a995953b49d7ad5d9075`。

## 结论与未达成项

实现完成，数据兼容验收为 **PARTIAL / BLOCKED**，不能宣布“53 道全部默认出图”。

- 已建立旧 JSON 严格校验、编译审核拦截、Recipe `graph_json` 保存、权威历史源选择、JSON 下载、服务端分层 SVG 与默认前端接入。
- 53 份权威历史文件全部满足既有结构 schema，但仅 **韭菜花炒肉 1 份**满足提示词更严格的语义规则，**52 份**不满足。46 份存在固定阶段描述/状态类别差异，另 6 份有历史自环；不修复、不覆盖、不换源，不放宽规则。
- 隔离复制库中实际验证：53 道都找到权威历史资产；分层接口 1 个 200、52 个 409。宫保鸡丁、西红柿炒鸡蛋返回明确 409，Legacy 原始 JSON 下载仍为 200；冬笋等 valid 菜谱因固定阶段/状态规则不通过返回 409，而不是伪造 compiled 成功结果。
- 因此提示词“严格拒绝脏数据”和“53 道均能出图、宫保鸡丁 200、冬笋等 valid 200”的预期无法同时成立。需要负责人决定后续兼容政策；本轮未擅自处理历史数据。
- 有效的隔离新编译样本能够保存 `graph_json`，JSON/SVG 均 200，重复读取不增加 revision；不合规组装结果进入 pending_review，不保存 Recipe/Process。

## 文件与职责

| 文件 | 职责 |
| --- | --- |
| `src/cooking/cdm/legacy_graph.py` | 旧 JSON 规范化、递归去内部字段、序列化、schema 与跨字段严格校验、历史空输出 warning |
| `src/cooking/cdm/phase_contract.py` | 原有三个固定阶段定义的共享位置，值不变 |
| `src/cooking/compiler/constants.py` | 重新导出相同 PHASE_DEFINITIONS，所有既有调用保持可用 |
| `src/cooking/graph/legacy_json.py` | 公开 graph 契约入口，重新导出 CDM 实现 |
| `src/cooking/compiler/pipeline.py` | assemble 后、canonical/process 生成前执行严格校验，错误进入已有人工审核链 |
| `src/cooking/infra/asset_store.py` | 新成功 Recipe payload 增加 `graph_json`；比较业务内容时排除该派生副本，兼容旧 revision 幂等复用 |
| `src/cooking/graph/legacy_source.py` | 权威历史版本稳定选择、base64 解码、有效/Legacy 数据导出分支，不回写 |
| `src/cooking/graph/layered_svg.py` | 从旧 server.py 移植的纯 Python 布局、锚点、避让路由、颜色和独立 SVG |
| `src/apps/api/main.py` | 新增 `/api/recipes/{id}/graph/layered` 与 `/graph.json`；404/409/500 中文错误及下载头 |
| `frontend/src/layered.jsx` | 默认服务端旧版 SVG、JSON 下载、唯一历史原文入口、可选语义关系图及具体错误 |
| `frontend/src/main.jsx` | 图谱页/关联工艺图谱接入；选菜谱不再预先请求语义投影 |
| `frontend/src/recipes.jsx` | 详情图谱改为默认旧版服务端 SVG |
| `frontend/src/graph.jsx` | 既有 GraphViewer 增加明确下载文件名，其它缩放/拖拽/全屏能力复用 |
| `frontend/src/presentation.js` | 409 优先显示后端 detail.message，避免所有图谱错误误报为缺工艺 |
| `frontend/check-interface.mjs` | 根目录可运行、默认分层入口断言、可配置隔离 API 地址，保留原检查 |
| `tests/unit/legacy_graph_helpers.py` | 旧仓库只读参考位置与明确标识的隔离合法样本 |
| `tests/unit/test_legacy_graph_json.py` | 53 份 schema/语义检查、规范化往返、非法输入、脚本模型编译与落库拦截 |
| `tests/unit/test_layered_svg.py` | 网格/尺寸/层/边/颜色、旧源码参考对照、五份快照规则、转义与拒绝脏输入 |
| `tests/unit/test_legacy_graph_api.py` | 临时库权威优先级、原文下载、合法 SVG、缺失/不合规错误及读取幂等 |
| `README.md` | 仅追加 V2-12 图谱说明与接口；用户原有未提交内容保留 |

共享实现放在 CDM 而非让 Compiler 直接 import graph，是为了保留既有 B01/B04 依赖边界；graph 公开函数位置仍存在。未改变 schema、LLM 提示词、设备逻辑、Standard Process 契约和 `frontend/src/legacy/*`。

## JSON 规则映射

唯一结构 schema 仍是 `src/cooking/cdm/schemas/structured_recipe.schema.json`，没有放宽或改名。

| 契约 | 实现 |
| --- | --- |
| 顶层顺序、可选 device_type、ingredients/tags 原顺序 | `to_legacy_graph_json`，Canonical 复用既有 `to_legacy_final_json`；persisted canonical dict 同样可导出 |
| phases 按 ord、abstracts 字符串键、steps 按阶段/下标 | 规范化函数稳定排序，不补造缺组，不修复非法依赖 |
| 递归禁止内部字段 | 校验拒绝 `_` 前缀；规范化导出移除内部字段；编译先校验 assembled 结果 |
| 固定三阶段与准确描述 | 与共享 PHASE_DEFINITIONS 完全比较，原 compiler.constants 继续导出 |
| abstracts 阶段范围、1/2 非空、steps 一一对应 | expected_keys 与实际键集合比较及 key 正则 |
| 每组连续 s0/s1、字符串数组、同组引用/无自环 | schema + 步骤编号列表比较 + 依赖成员检查 + 非递归拓扑消除 |
| state 字段/类别、输入输出非空 | schema + 三种允许类别与非空检查；仅 historical 空输出名称转 warning，本次未发现该情况 |
| ingredient/tag 精确字段、amount number/null、标签不限定维度 | 原 schema + 标签维度/值非空检查；明确覆盖“设备”维度 |
| 输出格式 | UTF-8，`ensure_ascii=False, indent=2`；JSON 下载带 attachment 与 UTF-8 filename* |

新 Recipe 通过现有 AssetStore/Blob Store 保存 `graph_json`，没有新建数据存储架构或额外散落文件。旧 revision 缺字段时只在内存从 canonical 导出，完全不回填。Legacy 下载解析原文件后返回等值 JSON，即使历史语义不合规也保留原证据；渲染仍严格拒绝。

## SVG 与旧 server.py 对照

旧参考：`D:/work/cooking-code/20260707-cooking-v3/cooking/server.py` 的 `_render_layered_graph_svg` 与 `_standalone_layered_svg`，只提取纯函数，没有导入或启动旧服务。

| 规则 | 实现结果 |
| --- | --- |
| L0→L4 自上而下 | 五层固定标题，不画食材和状态节点 |
| 节点尺寸/间距 | 240×58、rx=8；row_gap=130、layer_gap=200、margin=(280,90)、col_gap=100、每行最多 5 |
| 画布 | 宽 `max(1700,560+min(max_count,5)*340)`；高度按每层至少一行的旧公式 |
| 节点身份 | dish_id；tag_dimension_value；phase_ord_dish_id；dish_phN_abI；abstract_id/step_id |
| 标签 | 标签半角冒号、阶段 `ord. name`、28 字符截断、完整 title；html.escape 防止文本注入 |
| 排序 | L2 label；L3/L4 按父分组并组内 label；孤儿 label |
| 配色 | 原十色板、菜品 #1f7a5a、L1/L2 顺序分色、L3/L4 继承父色；节点类型 CSS 保留旧规则 |
| 边 | 原独立锚点分配、相邻层三次贝塞尔、跨层间隙/路点避让、分支色箭头 markerWidth=9/refX=8 |
| 根节点 | xmlns/version/class/viewBox/width/height/preserveAspectRatio/role/aria-label 与旧格式一致 |
| CSS | 旧 standalone 全部规则紧随根节点内嵌；补保留 edge-tag/phase/abstract/step/input/output 兼容类，不改变几何 |

**已知旧源码差异**：旧 `layer_children_by_parent` 写成 `pid in list[dict]`，字符串 ID 无法命中，实际使 L3/L4 全部进入孤儿名称排序。这与提示词明确要求的按父分组矛盾。本轮按提示词的按父规则实现，唯一算法修正是将该条件改为节点 ID 集合成员判断。已提前询问并说明采用此规则；并未把结果宣称为旧 bug 输出逐字节相同。

一致性测试分别提取旧纯函数：一个保留原 bug，确认与分组实现不同；另一个仅修正这一处成员判断，与新实现使用同一输入、去掉新增兼容 CSS 后完整 SVG 字符串相等。其它几何、路由和样式算法均直接移植。

## 验证命令与结果

原要求 `py -3.12 -m pytest ... --basetemp=...` 首次因 Windows 临时目录 WinError 5 失败，复用项目原有 `scripts/run_phase1_checks.py` 的 UUID 隔离目录插件，无新增依赖或环境权限调整。

| 命令/范围 | 结果 |
| --- | --- |
| `py -3.12 scripts/run_phase1_checks.py tests/unit/test_legacy_graph_json.py tests/unit/test_layered_svg.py tests/unit/test_legacy_graph_api.py` | 31 passed，52 xfailed；52 是数据不合规，不能计作合规通过 |
| 同上加 B01/B04 两项模块边界检查 | 33 passed，52 xfailed |
| `py -3.12 scripts/run_phase1_checks.py tests/unit/test_graph.py tests/unit/test_core.py tests/unit/test_agent_integration.py` | 15 passed，1 failed（用户开工前已删除 secrets.toml.example） |
| `py -3.12 scripts/run_phase1_checks.py tests -ra` | 211 passed，7 failed，52 xfailed；失败基线对照见下 |
| `node frontend/check-interface.mjs`（项目根） | PASS；默认分层来源、下载按钮、无预取语义投影、原页面与真实历史数据渲染检查通过 |
| `cd frontend; npm run build` | PASS；无新增第三方依赖 |
| 隔离 HTTP 8012 + 复制库 | 8 项实际 GET；两道 legacy JSON 200 / SVG 409，冬笋 JSON/SVG 409，韭菜花 JSON/SVG 200；隔离服务已停止 |
| 生产文件保护 | Registry + assets 共 1671 文件，SHA-256 与 mtime 均不变，无新增文件 |
| 浏览器截图/键鼠 | NOT VERIFIED；本轮使用 SVG XML 结构断言、旧算法与五份快照规则对比，未声称实际浏览器截图通过 |

本轮新出现的 Compiler↔graph 依赖边界问题已通过 CDM 共享契约解决。全量剩余七个失败在从 `3ce9544` 导出的隔离基线也逐项重现（7 failed、11 passed），不是本轮修改产生：

1. `test_devices_and_graph_packages_are_implemented_without_agent`：旧断言要求不存在已实施的 Agent。
2. `test_b07_no_data_path_literals_outside_artifacts`：已有 legacy_migration 路径字面量。
3. `test_no_sys_path_injection_or_parent_index_root_discovery`：已有 API 根路径定位。
4. `test_no_long_prompt_literals_in_python_sources`：已有 Agent 长提示词。
5. `test_real_secret_file_patterns_are_ignored_but_templates_are_safe`：用户已删除 secrets.toml.example，未恢复。
6. `test_registry_ddl_creates_frozen_seven_tables_and_integrity`：旧断言未包含 Phase 1 追加业务表。
7. `test_runtime_dependency_check_passes`：已有 neo4j 可选依赖被旧脚本判为未声明运行依赖。

没有更改上述断言来伪造全绿。未调用真实 LLM、Neo4j 或设备。提示词不要求改动的旧 LLM prompts 没有修改，因此没有提示词 diff。

本地执行证据位于 `.tmp/v2-12/`：`production-before.json`、`production-after.json`、`historical-validation.json`、`authority-results.json`、`snapshot-rules.json`、`http-results.json`、`full-tests-final.log`、`baseline-regression.log`。这些运行缓存与临时数据库不提交。

## 运行与剩余限制

- 当前已有 8003 后端没有被强制重启，尚需负责人在原终端重启以加载新增 API；前端构建已经更新。隔离验收服务不代替生产部署。
- 未新增全量 `/api/graph/layered` 或 `/api/graph/expand`，动态展开仍是 TODO。
- Legacy 中空输出名称 warning 豁免只适用于历史读取，不适用于新编译；状态类别及依赖错误仍不能出图。
- 并非所有旧 SVG 快照来自这 53 份 JSON 同一代数据；宫保鸡丁快照是 40 节点而权威 JSON 为 27 节点。未将旧快照节点数强行作为当前数据 oracle。
- 对宫保鸡丁的合法隔离几何样本，使用明确标识的测试副本调整阶段/依赖仅用于验证算法，不是修复历史资产；权威原文通过公共渲染函数仍被拒绝。
- 用户 README、config、已删 secrets 模板、其它未跟踪报告/截图与 .workbuddy 保留。README 提交只包含本轮追加节，不混入用户原有未提交内容。

下面列出五份旧快照的规则统计、53 道菜权威选择与具体不合规分类。


## 五份旧 SVG 快照规则统计

| 快照 | viewBox | 节点 | 层标题 | 边 |
| --- | --- | --- | --- | --- |
| `dish_宫保鸡丁_graph.svg` | `0 0 2260 2280` | 40 | L0 菜品 / L1 标签 / L2 阶段 / L3 抽象步骤 / L4 具体步骤 | 39 |
| `dish_番茄炒鸡蛋_graph.svg` | `0 0 2260 2150` | 30 | L0 菜品 / L1 标签 / L2 阶段 / L3 抽象步骤 / L4 具体步骤 | 29 |
| `dish_联调验证鸡肉土豆炖菜20261028B_graph.svg` | `0 0 2260 1630` | 19 | L0 菜品 / L1 标签 / L2 阶段 / L3 抽象步骤 / L4 具体步骤 | 18 |
| `dish_青椒炒肉丝_graph.svg` | `0 0 2260 2020` | 27 | L0 菜品 / L1 标签 / L2 阶段 / L3 抽象步骤 / L4 具体步骤 | 26 |
| `dish_韭菜花炒肉_graph.svg` | `0 0 2260 1760` | 20 | L0 菜品 / L1 标签 / L2 阶段 / L3 抽象步骤 / L4 具体步骤 | 19 |

五份快照的节点均为 240×58、rx=8，x 坐标遵循 280+340×col；层标题和虚线元素各五个，分支色来自旧色板，边都有箭头。新 renderer 的独立 CSS 与参考移植比较通过。

## 53 道菜权威历史源

路径均是旧工程相对路径，实际读取已迁移的 Blob，不读取/修改旧工程数据库；以下资产全部选中 `graph_data/json` 优先级。分层结果列按各菜谱当前资产状态走真实 API 分支：valid 使用 canonical/graph_json，legacy 使用原图。

| Recipe ID | 选中路径 | Asset ID / revision | 分层结果 | 问题分类 |
| --- | --- | --- | --- | --- |
| `dish_冬笋炒肉丝` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_冬笋炒肉丝_graph.json` | `artifact:legacy:1696af237da9b7fcf2b25838c5272f2281ce8331906cb7b34771e3ba49aee23a` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_南瓜粉蒸排骨` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_南瓜粉蒸排骨_graph.json` | `artifact:legacy:ea0684a9c81db304450175102d1ab753528971bf076792d70fb8fdd35ab73749` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_发酵酸奶` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_发酵酸奶_graph.json` | `artifact:legacy:a9082da6d1d8f717155dafb7d06c3af2779393842a135cc1fd83dbd771a432c2` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_吉祥如意八宝饭` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_吉祥如意八宝饭_graph.json` | `artifact:legacy:6f3794033f7544dbab2bd7abc03d6e36f1d8e844740cbfb1ff54d36956566350` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_和风柚子酱烧鲷鱼` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_和风柚子酱烧鲷鱼_graph.json` | `artifact:legacy:69daeead3a1ced73db7fd114a781c66a378703770bf823a6460c6a221f6bb259` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_地三鲜` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_地三鲜_graph.json` | `artifact:legacy:5f1a2dc31f4997983f042ab1e425da0d544679cf842711fb3db479992c236d17` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_宫保鸡丁` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_宫保鸡丁_graph.json` | `artifact:legacy:c956af114f20b9a1a0d4400225973eaee238bc6d0a775264eb35f26161769cba` / 1 | 409 | 历史自环/依赖非法 |
| `dish_川味烤鱼` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_川味烤鱼_graph.json` | `artifact:legacy:29e692ad80616ac0917b2f1bc59873d195914fd4a17048fecdd6b463f4d7c331` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_干煸豆角` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_干煸豆角_graph.json` | `artifact:legacy:6d47a033fa0ca842edf3f53e433875dd66c8eca24d80cd811eb0f027011b74e1` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_干豆角炒腊肉` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_干豆角炒腊肉_graph.json` | `artifact:legacy:e9047c4adfb0e98aa6d56bf298b70bcc9226a5b1094ffa47ccfa4f95f0ac535c` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_意大利水果派` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_意大利水果派_graph.json` | `artifact:legacy:8afa6f07103237c5fc82e0ae8576a43206a30f94175c7b70af40a7bac4a892d9` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_手撕包菜` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_手撕包菜_graph.json` | `artifact:legacy:fe9f67f1d42e499ef9dce090d3c5c8eb3d980348e2301517b6909a82322db1aa` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_枸杞百合蒸鸡` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_枸杞百合蒸鸡_graph.json` | `artifact:legacy:a97dff01b5c957a53f7064c50f4f92c68c3e80316195dc0d4153bdf44ca8aaad` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_桃胶雪燕糖水` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_桃胶雪燕糖水_graph.json` | `artifact:legacy:b9dcc8864061bece73be9655276dda350f68274aaea90a88cc4482635e7bb75f` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_泡椒猪皮` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_泡椒猪皮_graph.json` | `artifact:legacy:30e165e9dff1daa1631fb66b473d9458d43946e52c65d456ef260f36612d4ed0` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_洋葱炒肉片` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_洋葱炒肉片_graph.json` | `artifact:legacy:40b91814b669ad56f5d76336d98196cd21405b2954c6b05da3b98c4b4c776561` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_清炒小菜` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_清炒小菜_graph.json` | `artifact:legacy:6d9ee8b04f9071d05d62c290392a5299f30aa72339aeaa5bb2cc82a26bebec62` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_清炒山药` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_清炒山药_graph.json` | `artifact:legacy:62b0d72ab3af34d0a13971acef0037a5b72d730b56d36e3bfd4c312c86bf57af` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_清炒时蔬` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_清炒时蔬_graph.json` | `artifact:legacy:5a9ea7f6caa9edee647b047191e1b568dc55edaf430f73f51f809aaf3082fe4f` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_清炒油麦菜` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_清炒油麦菜_graph.json` | `artifact:legacy:de270ab22959f500c54bd7f1e50e5e08861f4cab631115b6ec979f9e924bb802` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_清炒西兰花` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_清炒西兰花_graph.json` | `artifact:legacy:61242866657373f5c2eff37852e78a1f9ad9dec63c989a141e2e169c684c496d` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_港式菠萝包` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_港式菠萝包_graph.json` | `artifact:legacy:95cf8d301fb96e287438b5cff938c671add1139cd6eade753acf9d54a22c825e` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_烤秋刀鱼` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_烤秋刀鱼_graph.json` | `artifact:legacy:3a880a5495c13f6974da89861407d8f915f8b21c0cc98f9aa36956f4ca69f48b` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_焗口蘑配鱼子酱` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_焗口蘑配鱼子酱_graph.json` | `artifact:legacy:53c7ca6dc7cf1e16b8c82207febb622f3ca0c4433f1f6df63dc6f4981a2e615a` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_番茄炒鸡蛋` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_番茄炒鸡蛋_graph.json` | `artifact:legacy:4a237ed3602fe66d47582884f7364d05faa0dba261245f2ba44bbe96e3d85dd5` / 1 | 409 | 历史自环/依赖非法 |
| `dish_白灼生菜` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_白灼生菜_graph.json` | `artifact:legacy:6de21b3c5f91180890700c0fe6ea32a2a35d8a21d2c20dd23415a75e2d06438d` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_笋尖炒肉` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_笋尖炒肉_graph.json` | `artifact:legacy:811f713b1083509d731b590fe531b59ebcdf5d531782455a1483eb3b362f803c` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_糟卤鸭` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_糟卤鸭_graph.json` | `artifact:legacy:5a0395a4d9e97189069fb3e5419243790d17b9e2c7a62fd04fd235afb9d6392b` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_联调验证鸡肉土豆炖菜20261028B` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_联调验证鸡肉土豆炖菜20261028B_graph.json` | `artifact:legacy:bca3be4b1915d9d06e53c81604a310c8d299e4606e99b12b5002e0dae07cbbe7` / 1 | 409 | 历史自环/依赖非法 |
| `dish_脆皮乳鸽` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_脆皮乳鸽_graph.json` | `artifact:legacy:74767a3925fef0086fe504004bb91ac20c691fc0bb3d9f994a08692f21c98784` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_芝士虾仁披萨` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_芝士虾仁披萨_graph.json` | `artifact:legacy:bacd708acfd5d445fd36ae03b4688bebcda6463a669de269e7ce757f4de500d3` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_花旗参炖鸡汤` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_花旗参炖鸡汤_graph.json` | `artifact:legacy:a74f45316512c02a87df0a3e1d72df1c0e269a17ee72e3306a84efb96740e12a` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_芹菜炒肉丝` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_芹菜炒肉丝_graph.json` | `artifact:legacy:aacb401abd6191594ff4f8598c563914d65750d84511dfae58eb87b30ac19652` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_苹果烤猪排` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_苹果烤猪排_graph.json` | `artifact:legacy:f30bc79fda8dc7a37764996d19d46c80b71e93341f1f2ea62f6f5e33f46ef9d2` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_茭白丝炒肉丝` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_茭白丝炒肉丝_graph.json` | `artifact:legacy:a6de5de3af42daad333b20adea942942a2f7895d0cfb75687b53289d7c553dda` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_荷兰豆炒腊肉` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_荷兰豆炒腊肉_graph.json` | `artifact:legacy:0f904e1bd900b1ae57c9c6b9748d699f193100699f621e3263670c4168b39e12` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_蒜苗炒腊肉` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_蒜苗炒腊肉_graph.json` | `artifact:legacy:fbdb9f03e3fe6d99eaae92c48b165b31e5b6b40a58c3d55ac288e46a6a4af163` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_蒜蓉上海青` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_蒜蓉上海青_graph.json` | `artifact:legacy:845ec432230e3ccaa55dc65f6d6018a292ebd387ddd5172eacbaace1aea5e146` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_蒜蓉空心菜` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_蒜蓉空心菜_graph.json` | `artifact:legacy:926f968535d6f725b9930b9775505c3a43a56216c2937fb47f4d3546d15f254c` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_蒜蓉西兰花` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_蒜蓉西兰花_graph.json` | `artifact:legacy:a761f28c473fdb32ad2a76d7b89274bbae94b05685367684379ff5369fdbbf5f` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_蚝油包生菜` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_蚝油包生菜_graph.json` | `artifact:legacy:eaac6a30689cde59e4aa2e2ac3172f1ed39d59a280945b1886c75cbb7db88fb4` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_西红柿炒土豆片` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_西红柿炒土豆片_graph.json` | `artifact:legacy:adb2f45c9be806ddce42e16d7f677251bec9847782f48ec8923c394de7694f85` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_西红柿炒鸡蛋` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_西红柿炒鸡蛋_graph.json` | `artifact:legacy:bb8bb14361a152c2404eccd1f786649daf0552f7699d1214592e16315dd90b50` / 1 | 409 | 历史自环/依赖非法 |
| `dish_酱爆茄子` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_酱爆茄子_graph.json` | `artifact:legacy:2afa6f2c7724e51aee0c4040c522a59406b001b8d06452b0b0c8c33f0cbbe163` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_酸辣土豆丝` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_酸辣土豆丝_graph.json` | `artifact:legacy:ed39fb8702c6a21b4e0e84e2aaacf2a451d0a6235c3410ea23578157622654c8` / 1 | 409 | 历史自环/依赖非法 |
| `dish_酸辣土豆肉丝` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_酸辣土豆肉丝_graph.json` | `artifact:legacy:ce2d5de4efe2add0b5eea64b541af7c00b57c13e1b1884827eec872744c3da71` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_醋溜图土豆丝` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_醋溜图土豆丝_graph.json` | `artifact:legacy:23f24272950986f688546f34ede1b7ea8551565404b52edc44702edeffce1d8e` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_青椒炒土豆片` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_青椒炒土豆片_graph.json` | `artifact:legacy:f2545c6bd53bace2302418f720e57af898d468ff45c26c9281b07a4a3e548041` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_青椒炒肉丝` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_青椒炒肉丝_graph.json` | `artifact:legacy:c317bd603895844fe13fdeea7c88041d5a1052b7be84ee34d57dd3848e709d4e` / 1 | 409 | 历史自环/依赖非法 |
| `dish_韭菜花炒肉` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_韭菜花炒肉_graph.json` | `artifact:legacy:e78962caa362251458adaa936c9027eea6d6b75629eafa7c3351371a39208001` / 1 | 200 | 通过 |
| `dish_鱼香茄子` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_鱼香茄子_graph.json` | `artifact:legacy:a0097c2247f473deea5d833431f9b2fc0af4e511d1d1ef91991869fe36702c7b` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_鸡头米浓汤烩羊肚菌` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_鸡头米浓汤烩羊肚菌_graph.json` | `artifact:legacy:c2f6e25c1201f6d080bba1d59f329ba12481007635e80d7ff25a33082b5fb6ff` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |
| `dish_黑木耳炒山药` | `20260707-cooking-v3/Auto_Recipe/data/graph_data/json/dish_黑木耳炒山药_graph.json` | `artifact:legacy:5b930aadb74e94c6b5e54e4eebdc9a976e53a5e251dbb34c3956a25576ba096b` / 1 | 409 | 固定阶段定义不一致；状态类别不合法 |

## 历史严格校验具体问题

这些问题是权威原文件的校验结果，未换源、未删除依赖、未改写字段。

### dish_冬笋炒肉丝

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_冬笋炒肉丝_ph3_ab0/s0/output_state: 状态类别不合法

### dish_南瓜粉蒸排骨

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_南瓜粉蒸排骨_ph3_ab0/s0/output_state: 状态类别不合法

### dish_发酵酸奶

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_发酵酸奶_ph3_ab0/s0/output_state: 状态类别不合法

### dish_吉祥如意八宝饭

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_吉祥如意八宝饭_ph3_ab0/s0/output_state: 状态类别不合法

### dish_和风柚子酱烧鲷鱼

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_和风柚子酱烧鲷鱼_ph2_ab0/s0/input_state: 状态类别不合法
- steps/dish_和风柚子酱烧鲷鱼_ph3_ab0/s0/output_state: 状态类别不合法

### dish_地三鲜

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_地三鲜_ph3_ab0/s0/output_state: 状态类别不合法

### dish_宫保鸡丁

- steps/dish_宫保鸡丁_ph2_ab2/s0/depends_on: 只能引用同组其他步骤：s0
- steps/dish_宫保鸡丁_ph2_ab2/depends_on: 组内存在循环依赖
- steps/dish_宫保鸡丁_ph2_ab3/s0/depends_on: 只能引用同组其他步骤：s0
- steps/dish_宫保鸡丁_ph2_ab3/depends_on: 组内存在循环依赖
- steps/dish_宫保鸡丁_ph3_ab0/s0/depends_on: 只能引用同组其他步骤：s0
- steps/dish_宫保鸡丁_ph3_ab0/depends_on: 组内存在循环依赖

### dish_川味烤鱼

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_川味烤鱼_ph2_ab0/s0/input_state: 状态类别不合法
- steps/dish_川味烤鱼_ph3_ab0/s0/output_state: 状态类别不合法

### dish_干煸豆角

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_干煸豆角_ph3_ab0/s0/output_state: 状态类别不合法

### dish_干豆角炒腊肉

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_干豆角炒腊肉_ph3_ab0/s0/output_state: 状态类别不合法

### dish_意大利水果派

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_意大利水果派_ph2_ab0/s0/input_state: 状态类别不合法
- steps/dish_意大利水果派_ph3_ab0/s0/output_state: 状态类别不合法

### dish_手撕包菜

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_手撕包菜_ph3_ab0/s0/output_state: 状态类别不合法

### dish_枸杞百合蒸鸡

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_枸杞百合蒸鸡_ph3_ab0/s0/output_state: 状态类别不合法

### dish_桃胶雪燕糖水

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_桃胶雪燕糖水_ph3_ab0/s0/output_state: 状态类别不合法

### dish_泡椒猪皮

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_泡椒猪皮_ph2_ab0/s4/output_state: 状态类别不合法
- steps/dish_泡椒猪皮_ph3_ab0/s0/input_state: 状态类别不合法
- steps/dish_泡椒猪皮_ph3_ab0/s0/output_state: 状态类别不合法

### dish_洋葱炒肉片

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_洋葱炒肉片_ph3_ab0/s0/output_state: 状态类别不合法

### dish_清炒小菜

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_清炒小菜_ph3_ab0/s0/output_state: 状态类别不合法

### dish_清炒山药

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_清炒山药_ph3_ab0/s0/output_state: 状态类别不合法

### dish_清炒时蔬

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_清炒时蔬_ph3_ab0/s0/output_state: 状态类别不合法

### dish_清炒油麦菜

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_清炒油麦菜_ph3_ab0/s0/output_state: 状态类别不合法

### dish_清炒西兰花

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_清炒西兰花_ph3_ab0/s0/output_state: 状态类别不合法

### dish_港式菠萝包

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_港式菠萝包_ph2_ab0/s0/input_state: 状态类别不合法
- steps/dish_港式菠萝包_ph3_ab0/s0/output_state: 状态类别不合法

### dish_烤秋刀鱼

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_烤秋刀鱼_ph2_ab0/s0/input_state: 状态类别不合法
- steps/dish_烤秋刀鱼_ph3_ab0/s0/output_state: 状态类别不合法

### dish_焗口蘑配鱼子酱

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_焗口蘑配鱼子酱_ph2_ab0/s0/input_state: 状态类别不合法
- steps/dish_焗口蘑配鱼子酱_ph3_ab0/s0/output_state: 状态类别不合法

### dish_番茄炒鸡蛋

- steps/dish_番茄炒鸡蛋_ph2_ab0/s0/depends_on: 只能引用同组其他步骤：s0
- steps/dish_番茄炒鸡蛋_ph2_ab0/depends_on: 组内存在循环依赖
- steps/dish_番茄炒鸡蛋_ph2_ab1/s0/depends_on: 只能引用同组其他步骤：s0
- steps/dish_番茄炒鸡蛋_ph2_ab1/depends_on: 组内存在循环依赖
- steps/dish_番茄炒鸡蛋_ph2_ab3/s0/depends_on: 只能引用同组其他步骤：s0
- steps/dish_番茄炒鸡蛋_ph2_ab3/depends_on: 组内存在循环依赖
- steps/dish_番茄炒鸡蛋_ph2_ab4/s0/depends_on: 只能引用同组其他步骤：s0
- steps/dish_番茄炒鸡蛋_ph2_ab4/depends_on: 组内存在循环依赖
- steps/dish_番茄炒鸡蛋_ph3_ab0/s0/depends_on: 只能引用同组其他步骤：s0
- steps/dish_番茄炒鸡蛋_ph3_ab0/depends_on: 组内存在循环依赖

### dish_白灼生菜

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_白灼生菜_ph3_ab0/s0/output_state: 状态类别不合法

### dish_笋尖炒肉

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_笋尖炒肉_ph3_ab0/s0/output_state: 状态类别不合法

### dish_糟卤鸭

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_糟卤鸭_ph3_ab0/s0/output_state: 状态类别不合法

### dish_联调验证鸡肉土豆炖菜20261028B

- steps/dish_联调验证鸡肉土豆炖菜20261028B_ph2_ab0/s0/depends_on: 只能引用同组其他步骤：s0
- steps/dish_联调验证鸡肉土豆炖菜20261028B_ph2_ab0/depends_on: 组内存在循环依赖
- steps/dish_联调验证鸡肉土豆炖菜20261028B_ph2_ab1/s0/depends_on: 只能引用同组其他步骤：s0
- steps/dish_联调验证鸡肉土豆炖菜20261028B_ph2_ab1/depends_on: 组内存在循环依赖
- steps/dish_联调验证鸡肉土豆炖菜20261028B_ph2_ab2/s0/depends_on: 只能引用同组其他步骤：s0
- steps/dish_联调验证鸡肉土豆炖菜20261028B_ph2_ab2/depends_on: 组内存在循环依赖
- steps/dish_联调验证鸡肉土豆炖菜20261028B_ph3_ab0/s0/depends_on: 只能引用同组其他步骤：s0
- steps/dish_联调验证鸡肉土豆炖菜20261028B_ph3_ab0/depends_on: 组内存在循环依赖

### dish_脆皮乳鸽

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_脆皮乳鸽_ph2_ab0/s0/input_state: 状态类别不合法
- steps/dish_脆皮乳鸽_ph3_ab0/s0/output_state: 状态类别不合法

### dish_芝士虾仁披萨

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_芝士虾仁披萨_ph2_ab0/s0/input_state: 状态类别不合法
- steps/dish_芝士虾仁披萨_ph3_ab0/s0/output_state: 状态类别不合法

### dish_花旗参炖鸡汤

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_花旗参炖鸡汤_ph3_ab0/s0/output_state: 状态类别不合法

### dish_芹菜炒肉丝

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_芹菜炒肉丝_ph3_ab0/s0/output_state: 状态类别不合法

### dish_苹果烤猪排

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_苹果烤猪排_ph2_ab0/s0/input_state: 状态类别不合法
- steps/dish_苹果烤猪排_ph3_ab0/s0/output_state: 状态类别不合法

### dish_茭白丝炒肉丝

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_茭白丝炒肉丝_ph3_ab0/s0/output_state: 状态类别不合法

### dish_荷兰豆炒腊肉

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_荷兰豆炒腊肉_ph3_ab0/s0/output_state: 状态类别不合法

### dish_蒜苗炒腊肉

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_蒜苗炒腊肉_ph2_ab0/s4/output_state: 状态类别不合法
- steps/dish_蒜苗炒腊肉_ph3_ab0/s0/input_state: 状态类别不合法
- steps/dish_蒜苗炒腊肉_ph3_ab0/s0/output_state: 状态类别不合法

### dish_蒜蓉上海青

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_蒜蓉上海青_ph3_ab0/s0/output_state: 状态类别不合法

### dish_蒜蓉空心菜

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_蒜蓉空心菜_ph3_ab0/s0/output_state: 状态类别不合法

### dish_蒜蓉西兰花

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_蒜蓉西兰花_ph3_ab0/s0/output_state: 状态类别不合法

### dish_蚝油包生菜

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_蚝油包生菜_ph3_ab0/s0/output_state: 状态类别不合法

### dish_西红柿炒土豆片

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_西红柿炒土豆片_ph3_ab0/s0/output_state: 状态类别不合法

### dish_西红柿炒鸡蛋

- steps/dish_西红柿炒鸡蛋_ph2_ab1/s0/depends_on: 只能引用同组其他步骤：s0
- steps/dish_西红柿炒鸡蛋_ph2_ab1/depends_on: 组内存在循环依赖

### dish_酱爆茄子

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_酱爆茄子_ph3_ab0/s0/output_state: 状态类别不合法

### dish_酸辣土豆丝

- steps/dish_酸辣土豆丝_ph2_ab1/s0/depends_on: 只能引用同组其他步骤：s0
- steps/dish_酸辣土豆丝_ph2_ab1/depends_on: 组内存在循环依赖
- steps/dish_酸辣土豆丝_ph2_ab2/s0/depends_on: 只能引用同组其他步骤：s0
- steps/dish_酸辣土豆丝_ph2_ab2/depends_on: 组内存在循环依赖

### dish_酸辣土豆肉丝

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_酸辣土豆肉丝_ph3_ab0/s0/output_state: 状态类别不合法

### dish_醋溜图土豆丝

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_醋溜图土豆丝_ph3_ab0/s0/output_state: 状态类别不合法

### dish_青椒炒土豆片

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_青椒炒土豆片_ph3_ab0/s0/output_state: 状态类别不合法

### dish_青椒炒肉丝

- steps/dish_青椒炒肉丝_ph2_ab0/s0/depends_on: 只能引用同组其他步骤：s0
- steps/dish_青椒炒肉丝_ph2_ab0/depends_on: 组内存在循环依赖
- steps/dish_青椒炒肉丝_ph2_ab1/s0/depends_on: 只能引用同组其他步骤：s0
- steps/dish_青椒炒肉丝_ph2_ab1/depends_on: 组内存在循环依赖
- steps/dish_青椒炒肉丝_ph3_ab0/s0/depends_on: 只能引用同组其他步骤：s0
- steps/dish_青椒炒肉丝_ph3_ab0/depends_on: 组内存在循环依赖

### dish_鱼香茄子

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_鱼香茄子_ph3_ab0/s0/output_state: 状态类别不合法

### dish_鸡头米浓汤烩羊肚菌

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_鸡头米浓汤烩羊肚菌_ph3_ab0/s0/output_state: 状态类别不合法

### dish_黑木耳炒山药

- phase_definition:1: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:2: 阶段名称和描述必须与固定阶段定义一致
- phase_definition:3: 阶段名称和描述必须与固定阶段定义一致
- steps/dish_黑木耳炒山药_ph3_ab0/s0/output_state: 状态类别不合法
