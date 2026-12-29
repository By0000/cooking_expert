# V2-14 交付与验收记录

2026-12-17，六道生产重编译 0/6。真实 DeepSeek 请求在宫保鸡丁 adapt 完成后的 standardize 阶段抛出 ConnectError → ConnectionRefusedError。未获得模型响应，无法判断凭据是否有效。没有用测试网关或回退骨架替代真实编译。没有生产入库或派发。

## 数据核验

py scripts/recompile_legacy_dishes.py --dry-run 的记录位于 .tmp/v2-14/20261217-130418-ee5d1994/execution.json。py scripts/recompile_legacy_dishes.py --apply 的隔离记录位于 .tmp/v2-14/20261217-130521-e2c6ae93/execution.json。同目录 before-assets.json 记录逐文件 SHA-256 和 mtime_ns。备份 var/graph-demo/backups/recompile-20261217-130521-e2c6ae93 通过 SQLite integrity_check 和资产复核。

运行库前后 SHA-256 均为 2bf5a6a9ee152ff2ca4afbffe9a0ec422bb241dd0e4187bd8a3b2bcff50b2329。recipe_metadata 全列按 recipe_id 排序后 JSON 摘要与备份一致，为 98749575df2ab7866933ca4aa801cb03899400592d0044d2eed7eec1b03a3f30。共 266 道，全部 1670 个资产文件与清单逐一核对，内容和修改时间不变，含其余 260 道。六道均保留原文与 legacy 状态，无新 process、快照或图谱。

|菜谱|前后版本|前后 recipe 内容哈希|隔离结果|
|---|---|---|---|
|dish_宫保鸡丁|1 → 1|sha256:9f97a837b52b60a8f8b2c80f1979d0d8d76e201546ccd89fddea88e2b4ca953b|standardize 连接被拒|
|dish_番茄炒鸡蛋|1 → 1|sha256:b86275d4a056081313d8a6c6cd32099d0279cc6eff328ecfaf1c88c053e989d1|未启动|
|dish_联调验证鸡肉土豆炖菜20261028B|1 → 1|sha256:f06e52160fe3711c9f2a1d377ac1c1a9d9d16f023d4d9616d2b678cdbab922c6|未启动|
|dish_西红柿炒鸡蛋|1 → 1|sha256:acfbaf3af0c7be135d001cbd02b0ae90219b5afe873df64d05fd1629db1ff29c|未启动|
|dish_酸辣土豆丝|1 → 1|sha256:df471a49cdcf750e2a58305414aee49ad38ae634b5e7b941467006322d864067|未启动|
|dish_青椒炒肉丝|1 → 1|sha256:1f5dad8d84b03f0777038937ddf1e4126f27c80e9d47e8c67089f0ebbd26d620|未启动|

脚本在副本中调用 RecipeService.refine_and_compile，拒绝未新增版本、无快照、非 llm、缺模型、图谱校验失败或不可渲染的结果。全部通过才在事务中追加并核对内容哈希。真实晋级、写入后五个 GET 接口、SVG 层标与真实模型元数据未验收。网络恢复后用上述 apply 命令重跑。

## 功能与文件

- src/cooking/infra/registry/schema.sql 追加 refined_recipes 与索引。recipes/refined_store.py 在同一事务分配并读取本次 revision。recipes/service.py、compiler/pipeline.py、src/apps/api/main.py 让导入、raw 和 POST /api/recipes/{id}/refine 共用保存点。202 后 refined_saved 先于结构化，失败或待审仍可 GET /refined。保留编辑续跑。
- config/app.toml 开启 process_llm_fill。process/service.py、process/prompts/fill.system.md、infra/asset_store.py、compiler/pipeline.py 在生成、保存、补建时按开关填充，限制六个字段，重试上限 2。GET /process 增补 metadata。测试网关覆盖 llm 与 deterministic_fallback/error，不代表线上成功。
- pyproject.toml、devices/schemas.py 与 schemas/*.json 提供接口、抽取、美的契约。devices/service.py 生成器 2.0、信封 1.0。agent/service.py 与 frontend/src/presentation.js 已有适配。本轮未修改页面。
- scripts/recompile_legacy_dishes.py、tests/conftest.py、tests/unit/phase1_helpers.py、test_recipe_management.py、test_refined_store.py、test_process_llm_fill.py、test_device_execution_schema.py 和 tests/fixtures/v214-device-differences.json 涵盖执行和回归。

## 旧规则核对

|旧规则|对应实现和验证|
|---|---|
|robot_function_mapper、btbu_robot_device|devices/robot_rules.py 以旧源码为准，实际别名 23、净菜 35、调料 7，与提示词 24/34/7 有差异。食用油、葱、生抽、猪肉、胡萝卜告警，不生成投料。|
|投料及动作|候选按位置和长度排序、名称映射，再依次翻炒、加热、等待、关火、装盘、洗锅。默认 60/30 秒，功率 1200/1500/1800。|
|standard_process/btbu|devices/btbu.py 按抽象步骤稳定拓扑，输出阶段、抽象步骤、函数注释。|
|lead_apply|devices/lead_apply.py 连续投料取 15/3 秒最大值，非正等待删除，重算校验。无前置等待或超白名单标为 needs_human。|
|standard_process/midea、midea_function_mapper|devices/midea.py、midea_rules.py 依次 PREHEAT、OPERATOR_CONFIRM、COOK，四类模式，时长累加。S 序号关联 source_function_id，人工或无时长 COOK 要确认。|

## 两道旧工艺对照

使用旧 standard_process 原文在新转换器运行。逐字段旧值、新值和缺失键见 tests/fixtures/v214-device-differences.json，测试对差异全集作相等断言。此处没有使用未获得的真实重编译工艺。临时库执行 API 测试使用替换菜名和编号的契约样本，验证两种 payload、dispatched=false、MISS 后 HIT。

- 酸辣土豆丝 48 行、青椒炒肉丝 41 行 calls 均完全一致。changes、skipped、verdict 一致。两份 warnings 及 audit.warnings 分别增加 P2 A1/A2 和 P2 A0/A1、P3 A0 的 s0 自引用提示。anomalies 根据 skipped 和白名单确定性生成，未沿用旧模型的解释和推测。
- 美的两道 warnings 一致。增加 schema_version。土豆丝 S1–S8、肉丝 S1–S7 未知 mode 从 null 变为省略，旧 Schema 不接受 null。土豆丝 S3、S4、S8 instruction 来自现存叶名称和 actions，S4 文本含 180℃ 因此提取温度。S3–S8 note 按现有祖先名，S4–S7 source_function_id 按现有叶编号。其余字段一致。

## 回归

Windows 默认 pytest 临时目录拒绝访问。PowerShell 设置 $env:PYTHONPATH='src;.tmp' 后运行 py -m pytest -p no:tmpdir -p no:cacheprovider -p pytest_plugin_v214 -q --tb=short。临时插件仅为每例分配独立 UUID 目录。三份专项测试 36 通过。全量 318 通过、7 失败，前后名单一致，见 .tmp/check214.log。四项边界检查涉及包、路径、根目录发现和长提示词，其余为缺少 secrets.toml.example、冻结七表断言与 neo4j 未声明。未改这些基线测试。

npm --prefix frontend run build 和 node frontend/check-interface.mjs 通过，本地服务未启动，跳过真实资产展示。未验证浏览器、真实设备和 Neo4j。
