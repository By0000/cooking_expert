# V2-18 家庭明火炒菜机交付记录

日期：2026-12-18（北京时间）。起止 HEAD：`1091c969e5bc7dc20373fd831ea499123c6be8d9`。按任务要求未暂存、未提交 Git。

## 1. 实施结果与设计决策

已新增 `openfire_household`，名称“家庭明火炒菜机”，adapter/device_type 为 `openfire`。沿用现有 AssetStore、执行文件信封、缓存、API、Agent 和执行任务状态机，不新增派发接口。

落实任务确认的四项决策：

1. 使用上述设备身份；generator 为 `device-adapter:openfire`，generator/schema 版本均为 `1.0`，schema_name 为 `openfire-execution`。
2. 信封内 payload 是单菜结构，不增加 meta/dishes 外壳。
3. 使用通用规则、真实字段和内置标定配置；未绑定内容保留 null、UNBOUND 或 PARTIALLY_BOUND。所有产物为 `PARTIALLY_ADAPTED`，所有步骤要求人工确认，device_calls 为空，不可直接下发。
4. 生产库仅生成冬笋炒肉丝一份样例；其余 46 道有效菜谱仅在隔离副本验证，没有在生产库预生成。

OpenFire 不调用 identity_tag，不生成 tag。机械臂与美的的转换器、版本、标签和缓存键维持本轮开始时行为。原有未提交改动全部保留，旧工程、Golden、secrets.toml、.workbuddy 均未修改；未连接真实模型、Neo4j 或设备，未启动/重启 8003。

## 2. 文件范围

新增：

- `config/openfire_rules.json`：14 条有序函数映射、5 项设备资源目录、PorkDonenessProfile_01 原始标定配置。
- `src/cooking/devices/openfire_rules.py`：配置加载校验、复合时长/温度解析，无缓存造成的配置替换问题。
- `src/cooking/devices/openfire.py`：确定性转换、局部依赖解析、物料/设备/状态/条件/观测/实现映射和中文警告。
- `scripts/generate_openfire_sample.py`：默认只读预检、备份、事务写入、逐行/逐文件保护、失败 Blob 清理及重复执行跳过。
- `tests/unit/test_openfire_execution.py`：21 项 OpenFire 定向测试。
- 本交付记录。

修改：

- `src/cooking/devices/schemas.py`：OpenFire 结构、枚举、唯一性及引用校验。
- `src/cooking/devices/service.py`：新增第三设备分支、身份校验、版本配置、旧 revision 失效处理和真实 Process 来源血缘。
- `src/apps/api/main.py`：设备输入白名单和设备能力列表。
- `src/cooking/agent/service.py`：设备登记和“明火”意图识别，沿用现有 requires_review 判断。
- `src/cooking/execution/tasks.py`：任务白名单和 OpenFire 执行文件类型校验。
- `frontend/src/presentation.js`：设备/动作/控制/绑定状态中文标签，保留 `[EXX]` 中文警告。
- `frontend/src/process.jsx`：OpenFire 专用查看器、下载名称和设备类型分流；通用步骤表保持复用。
- `frontend/src/legacy-pages.jsx`：仅对 OpenFire 隐藏不适用的标识标签行，保留已有文件库实现。
- `frontend/check-interface.mjs`：OpenFire 字段、引用、渲染和三设备/50 份文件统计断言。
- `tests/unit/test_device_execution_schema.py`：旧工艺 OpenFire 校验、三设备 API HIT/MISS、版本和 Process 来源检查；未改动 fixtures。

`frontend/src/execution.jsx` 无需修改，已有设备下拉和 cooking_workflow 步骤显示可直接复用。

## 3. 规则及数据约束

函数优先级依次为：PLATE、STOP_HEATING、REMOVE_FOOD、MARINATE、SLICE、WEIGH、MIX、STIR_FRY、PREHEAT、HEAT、ADD_MEDIUM、ADD_INGREDIENT、STIR、OPERATOR_CONFIRM。只使用原始叶节点名称、actions、times，复合动作保留原数组并输出警告。

保持 stage → abstract → leaf 原顺序；全局编号 E01 起，source_step_numbers 从 1 开始。局部 step_id 以 abstract 的结构位置区分，同一抽象内优先解析；只有全局唯一的已出现步骤可作为跨抽象回退。前向、歧义和缺失依赖忽略并记录警告，不修改原工艺。

材料来自 ingredients 和真实输入/输出名称；设备仅取规则中实际引用项，均未绑定。时长/温度缺失保留 null，不推断火力、功率、数量和硬件接口。配置缺失、损坏或重复函数/动作冲突报 ValueError，可由 API 返回 400。

标定配置仅匹配 `dish_辣椒炒肉`，输出 document，不携带 applies_to，不做插值。当前 53 道菜不触发该标定；单测验证命中场景。设备设计参考中的 2200 W 实验热源不能视为已验证燃气灶参数。

## 4. 生产样例与保护检查：PASS

资产：`artifact:dish_冬笋炒肉丝:openfire_household`，revision 1、status valid、hit_eligible=1。来源为当前持久化的 `process:dish_冬笋炒肉丝` r1，generator 为 `device-adapter:openfire` 1.0。

内容哈希：`sha256:64374817a380dd2e4c02a2f3077c3f2b22641b05484fb00261e2690a81133d31`。

payload 含完整 13 个顶层字段：device_type、schema_version、recipe_name、material_bindings、equipment_bindings、state_definitions、cooking_workflow、conditions、calibration_profiles、realization_mappings、warnings、validation。Schema/引用校验通过，8 个步骤，validation.errors 为空，validation.status 为 PARTIALLY_ADAPTED，无 tag。

警告共 8 条：6 条复合动作人工核对提示、E05 缺少温度提示、1 条不可直接下发的总体提示。未绑定资源为 CuttingImplement_01、IronWok_01、HeatingStove_01、OBS_03、OBS_04。calibration_profiles 为空，未伪造标定或观测资源绑定。

| 项目 | 生成前 | 生成后 |
|---|---:|---:|
| assets | 1450 | 1451 |
| revisions | 1480 | 1481 |
| generations | 1271 | 1272 |
| edges | 98 | 99 |
| graph_projections | 49 | 49 |
| assets 目录文件数 | 1529 | 1530 |

备份：`var/graph-demo/backups/openfire-sample-20261217T171418572766Z/registry.sqlite3`。

备份 SHA-256：`1c8d502c2d57fd0ed02beaabeae124d8a499e77e130c2552adac2142fc3a41c1`。

同目录 `manifest.json` 记录 before 计数、所有旧文件摘要、各表修复前记录和备份哈希，`after.json` 记录提交后状态。逐行比较确认所有旧表行保持原值，只有 assets/revisions/generations/edges 各新增一条；1529 个旧文件 SHA-256 全部不变。执行前后 integrity_check=ok、foreign_key_check=[]。复核备份文件哈希正确。

默认 `py -3.12 scripts/generate_openfire_sample.py --dry-run` 只读；本次使用 `--apply` 创建样例。随后再次 `--apply` 返回 already_exists/r1，仍为上述计数，没有新增版本或文件。脚本在数据库事务失败时只清理本次事前已确认不存在的两个目标路径，不删除旧 Blob。隔离副本受控注入“写入 Blob 后抛异常”，数据库各行和文件摘要均恢复至前值。

## 5. 隔离服务验收：PASS

隔离路径：`.tmp/v2-18/http-88884c2e1acf4308b19fa457ccd408c9`，独立端口 `127.0.0.1:8018`，验收后已停止。先在副本生成同一份样例进行 50 份执行文件验收，再进行全菜谱生成；不将副本的其他生成结果写回生产。

- 47 道 valid：POST execution 均 200，payload 校验全部通过，下载 API 可读取对应持久化结果。样例 HIT、其余 46 道 MISS，requires_review=true，dispatched=false。
- 6 道 legacy：均返回 409，没有生成无有效工艺的执行文件。
- 任务流程：prepared → 关联执行文件 → 未确认时 wait-for-device 返回 409 → acknowledge → waiting_device → cancelled。新资产的 artifact_generated 事件在定向测试覆盖；隔离实际接口复用已有资产。
- Agent：通过“家庭明火炒菜机”识别 build_execution 工具，真实工具执行 HIT、requires_review=true、dispatched=false。直接验证规则意图及工具调用，没有发起 Agent LLM 请求。
- 副本生成完成前后对比生产数据库 SHA-256 和所有行/文件摘要，确认没有生产写入；之后才单独执行获授权的一份生产样例写入。

记录：`.tmp/v2-18/acceptance.json`、`.tmp/v2-18/acceptance.log`、`.tmp/v2-18/production-apply.log`、`.tmp/v2-18/production-summary.json`。

## 6. 前端与回归

| 检查 | 结果 |
|---|---|
| 定向设备/OpenFire/任务测试 | PASS，52 passed |
| 最终 OpenFire 单测 | PASS，21 passed |
| 最终 API 版本、generator_id、Process 血缘断言 | PASS，2 passed |
| 全量 pytest | PARTIAL，346 passed、7 项既有基线失败；新增 21 项，无新增失败 |
| npm --prefix frontend run build | PASS，最终产物 index-2-SFWjyp.js |
| COOKING_CHECK_LIBRARIES=1 node frontend/check-interface.mjs（隔离 API） | PASS |
| git diff --check | PASS |
| 真实浏览器鼠标点击验收 | NOT VERIFIED，本轮执行 HTTP 与 React 服务端渲染断言 |

全量命令：`PYTHONPATH=src;.tmp` 环境下运行 `py -3.12 -m pytest -p no:tmpdir -p no:cacheprovider -p pytest_plugin_v214 -q --tb=short`。该已有插件只提供工作区可写临时目录。日志：`.tmp/v2-18/full-pytest.log`。

既有 7 项失败未修复、未弱化断言：test_devices_and_graph_packages_are_implemented_without_agent、test_b07_no_data_path_literals_outside_artifacts、test_no_sys_path_injection_or_parent_index_root_discovery、test_no_long_prompt_literals_in_python_sources、test_real_secret_file_patterns_are_ignored_but_templates_are_safe、test_registry_ddl_creates_frozen_seven_tables_and_integrity、test_runtime_dependency_check_passes。

前端验收读取真实副本 API，确认 53 道目录、47 道有效工艺、50 份有效执行文件（BTBU 29/Midea 20/OpenFire 1）和 3 台设备。OpenFire 详情存在 openfire-workflow-list、家庭明火炒菜机、部分适配提示和绑定/条件/标定分区，缺失参数显示未记录，无历史归档文案；原设备字段与查看器仍可渲染。日志：`.tmp/v2-18/frontend-check.log`。

## 7. 未验证项与交付边界

真实家庭明火设备联调、锅底/红外测温资源绑定、成熟度评价协议、标定适用性、真实指令下发均 NOT VERIFIED，派发能力仍为 false。当前文件是人工核对参考，不是已验证设备控制程序。其余 46 道未在生产预生成，6 道 Legacy 保持阻塞，未改变 53 道名单。

无阻断本轮“部分适配执行文件生成与展示”的遗留问题。需要真实硬件和评价协议验证后，才能讨论可执行性；本轮不将状态提升为 EXECUTABLE。

Git 工作区仍包含开始时的 V2-15/V2-16/V2-17 补丁、用户配置和审计文件；未清理、未混入提交。本轮触及的原有文件已存储修改前副本于 `.tmp/v2-18/before/`，开始时完整 Git diff 存于 `.tmp/v2-18/before.diff`；9 份不属于本轮修改范围的既有 diff 已逐段比较保持一致。运行库、备份和 .tmp 证据均未加入 Git。
