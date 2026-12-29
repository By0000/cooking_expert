# V2-19 / V2-19B 上传三步落库与独立图谱交付

日期：2026-12-18（北京时间）。依据 V2-19 主指令及优先补充 V2-19B。未提交 Git，HEAD 维持 `1091c969e5bc7dc20373fd831ea499123c6be8d9`。

## 1. 实施结果

PASS：上传/新建及批量导入的编译保存链路，在既有精细化快照之外，将独立图谱文件与 recipe/process 纳入同一保存事务。审核恢复复用同一路径。精细化快照先提交；待审核或后续失败保留快照，不保存菜谱/图谱/工艺半成品。图谱或工艺写入异常使用保存点回滚，并清理本次新建 Blob。

PASS：流程查询按钮先 POST `/graph/generate`，再 GET `/graph/layered`；已保存则展示，缺失才补齐。上传和批量导入显示“① 精细化菜谱 → ② 图谱生成 → ③ 标准工艺生成”。成功结果提供精细化、图谱、工艺三个下载入口，下载失败有独立提示。

PASS：生产库已实际补建 47 份独立图谱，6 道 legacy 未生成。53 道图谱文档和 SVG 前后完全一致，旧行及旧文件摘要不变，工艺和执行文件数量不变。再次执行 apply 待补 0、创建 0、无新增版本或文件。

## 2. 图谱文件模型与校验政策

- asset_kind：artifact；asset_id：`artifact:{recipe_id}:structured_graph`。
- natural_keys：`{recipe_id, category: structured_graph}`，无 device_id；不会进入标准工艺库或执行文件库。
- Blob 为纯旧版图谱 JSON 文档，无额外 payload 包装。revision.schema_name 沿用 artifact。
- provenance：`recipe-graph-exporter` 1.0，inputs 指向真实 recipe AssetRef；兼容补齐还记录 validation_profile、strict_errors、tolerances、warnings。
- gen_key：artifact + recipe_ref，generator `recipe-graph-exporter`/1.0，schema `legacy-graph`/1.0，params `{category: structured_graph}`，config_digest=null。
- 血缘：recipe_ref → graph_ref，关系类型 recipe_to_graph。新 revision 产生后，旧 valid 图谱转 legacy、hit_eligible=0；相同内容和生成键复用旧 revision。

按 V2-19B 区分写入场景：

1. 新编译写入调用 `save_graph_file` 默认严格校验，不因存量政策放宽。严格失败整体保存回滚。
2. 已有 valid 菜谱补齐、POST generate 缺失路径、编译 HIT 的补齐路径使用 historical=True，保留原文，强制归属和历史结构校验。
3. 已持久化图谱的只读检查使用 historical=True。损坏文件返回 409，不覆盖、不静默重建。
4. legacy 菜谱仍使用原有权威历史图谱选择；没有独立文件时 GET 仍允许内嵌/Canonical 回退，读取不补写。

存量 47 道：1 道严格通过（韭菜花炒肉）、46 道仅历史兼容通过。兼容问题为 phase_definition 138 处、state_category 59 处；没有 schema 结构错误、依赖自环或空输出名容忍项。每道具体严格错误、容忍项及计数已写入备份 manifest.json 和 after.json 的 compatibility 字段，没有规范化或改写原文。

## 3. 接口契约

POST `/api/recipes/{id}/graph/generate`：

| 条件 | HTTP / status | 写入行为 |
|---|---|---|
| 不存在 | 404 / recipe_missing | 无 |
| legacy | 200 / LEGACY，created=false | 无，沿用历史图谱 |
| valid 且已保存合法文件 | 200 / HIT，created=false | 无新增版本/边/文件 |
| valid 且缺文件、可导出 | 200 / MISS，created=true | 新增独立文件及血缘 |
| 导出无效或已有文件损坏 | 409 / graph_json_invalid，errors | 无半成品、不覆盖 |

MISS 返回历史 validation_profile、strict_errors、tolerances、warnings。GET layered 新增 graph_asset（null 或 asset_id/revision）；GET graph.json 仍是纯 JSON 下载。语义图谱 GET graph、POST graph/project 逻辑未改，未新增或修改 graph_projections 行，也未写 Neo4j。

## 4. Registry 兼容升级

发现旧 edges 表 CHECK 只允许四种关系，INSERT OR IGNORE 会静默丢弃 recipe_to_graph。已在 schema.sql 扩展允许值，并在 SQLiteAssetRepository 初始化中为旧库追加兼容升级。SQLite 不支持直接 ALTER CHECK，升级在事务内替换 edges 表，保留原列、行值、rowid、索引及触发器；有外部外键引用则拒绝自动升级。

该升级已在隔离旧库测试；生产升级在本次备份之后、补建之前执行。旧边逐行摘要不变，未改关系含义。没有重新设计 Registry 或新增平行存储。

## 5. 生产基线及补建

V2-19B 确认新增的 `artifact:dish_清炒山药:openfire_household` r1 是真实手工执行流程产物。本次脚本重新只读核对：generator 为 device-adapter:openfire 1.0，来源 process:dish_清炒山药 r1；任务 `bb26dc487aa246e78feecc15d7250547` 为 waiting_device，4 条事件仍在。该资产、任务、事件和 process_to_artifact 边全部保留，未重新生成设备文件。

服务来源依据 V2-19B：此前 8003 为旧后端进程，不能用于新代码写入验证。本次未启动、重启或结束它。补建前 Node HTTP 探测明确返回 ECONNREFUSED，未接受连接；系统进程查询因环境权限受限，未将其伪报为已完成。基线再次核对后执行补建，保存事务使用 BEGIN IMMEDIATE 串行化写入，比较备份前后快照拒绝并发漂移。

执行命令：

```powershell
py -3.12 scripts/backfill_recipe_graph_files.py --dry-run
py -3.12 scripts/backfill_recipe_graph_files.py --apply
py -3.12 scripts/backfill_recipe_graph_files.py --apply
```

dry-run：pending=47、skipped=6、blocked=[]；首次 apply：created=47；再次 apply：pending=0、created=0、skipped=53（只读返回，status 字段沿用 dry_run）。

| 项目 | 补建前 | 补建后 |
|---|---:|---:|
| assets | 1452 | 1499 |
| revisions | 1482 | 1529 |
| valid revisions | 147 | 194 |
| legacy revisions | 1335 | 1335 |
| generations | 1273 | 1320 |
| edges | 100 | 147 |
| graph_projections | 49 | 49 |
| Blob 文件数 | 1531 | 1578 |
| valid 独立图谱 | 0 | 47 |
| 53 道名单内 valid/legacy | 47 / 6 | 47 / 6 |
| 标准工艺 | 47 | 47 |
| 执行文件 | 51 | 51 |

执行文件仍为 BTBU 29 / Midea 20 / OpenFire 2。

备份：`var/graph-demo/backups/graph-files-backfill-20261217T183455606173Z/registry.sqlite3`。

备份 SHA-256：`873f231b133b6bab4a848e1dd5625daa6c743e11b2653a7dd847f49d1aecac2b`。

同目录 manifest.json 记录基线、全部旧行和旧文件哈希、目标清单、兼容信息、53 道 JSON/SVG 摘要及清炒山药来源证据；after.json 保存完整结果。复核备份哈希正确，integrity_check=ok、foreign_key_check=[]。所有旧表行哈希逐条保留，只有 assets/revisions/generations/edges 各新增 47 条；1531 个旧 Blob SHA-256 全部不变；新增文件恰好为 47 个图谱 r1。

53 道 graph.json 文档摘要相等、53 道 layered SVG 摘要相等（使用同一业务函数直接生成）；47 份图谱读取与历史校验通过、无 device_id，6 道 legacy 没有 valid 图谱文件。再次 apply 后数据库 SHA-256 与首次提交后完全一致。

运行证据：`.tmp/v2-19/backfill-dry-run-v19b.log`、`.tmp/v2-19/production-apply.log`、`.tmp/v2-19/production-repeat.log`、`.tmp/v2-19/production-summary.json`。

## 6. 隔离 HTTP 与前端验收

使用完整副本 `.tmp/v2-19/http-ae576ee31d104199b8aab11acb62ccc3`、独立端口 8019；验收后已停止，不写生产。

- 副本补建 47 份并检查幂等；逐一通过真实 HTTP 读取 53 道图谱，valid 的 graph_asset 为 r1，legacy 为 null；generate 对 47 道返回 HIT、对 6 道返回 LEGACY，没有新增写入。
- check-interface 启用 COOKING_CHECK_LIBRARIES=1，确认 53 道目录、47 份图谱、47 道工艺、51 份执行文件、3 台设备。图谱/工艺/执行文件分类互斥，历史原图下拉排除 valid 图谱。
- 脚本化模型替身只用于隔离验收，通过真实 POST /api/jobs 上传“V219隔离上传测试”，结果 MISS；GET refined、graph.json、process 均 200，独立图谱与 graph.json 相等，SSE 含 refined_saved 和 process 阶段，再次 generate 为 HIT。
- 隔离“待审核测试”返回 pending_review；受控图谱持久化失败作业为 failed。两者精细化快照均可查询，均没有 recipe/process/graph 资产残留。
- SSR 断言覆盖三步文案、三份文件下载入口、流程查询新说明和生成按钮；未进行真实浏览器鼠标点击验收。

记录：`.tmp/v2-19/acceptance.json`、`.tmp/v2-19/acceptance.log`、`.tmp/v2-19/frontend-check.log`。早期验收脚本曾因 urllib 未编码中文资产 URL 失败，修正测试脚本编码后重新通过；未因此修改后端资产 URL 契约。

## 7. 测试与构建

| 检查 | 结果 |
|---|---|
| 新增图谱文件定向测试 | PASS，11 passed |
| 图谱文件、AssetStore、旧图谱 API、审核定向检查（补充前） | PASS，24 passed |
| 原图谱及 Agent 测试（严格测试输入调整后） | PASS，11 passed |
| 全量 pytest | PARTIAL，357 passed、7 项既有基线失败，无新增失败 |
| npm --prefix frontend run build | PASS，index-DIbKidAZ.js |
| check-interface + 隔离 API / libraries=1 | PASS |
| git diff --check | PASS |
| 真实浏览器点击、用户重启后 8003 验收 | NOT VERIFIED |

全量命令沿用 PYTHONPATH=src;.tmp 与 `py -3.12 -m pytest -p no:tmpdir -p no:cacheprovider -p pytest_plugin_v214 -q --tb=short`。日志 `.tmp/v2-19/full-pytest-v19b.log`。7 个既有失败分别是四项导入/边界检查、缺失 secrets.toml.example、冻结七表断言、运行依赖声明检查；未通过弱化它们消除失败。

受影响既有测试的调整逐项说明：

1. test_review_workflow 的两处成功恢复总 revision 断言从 2 改为 3，新增版本是独立图谱；崩溃后 0 版本、并发仅保存一次等断言保持。
2. test_asset_store 的通用保存测试改用已有严格契约样例，因为新的保存链路必须拒绝不合严格契约的历史输入；重开、四层读取和 HIT 断言保持。
3. test_graph、test_agent_integration 的新写入测试输入在测试内制作严格派生副本：使用固定阶段定义和合法状态类别，保留菜谱身份、食材、步骤、时间、依赖及全部断言。仅更改测试内对象，不改 Golden 或历史文件。历史读取容忍项继续由未改动的历史 API 测试覆盖。

新增测试覆盖身份优先级、provenance/gen_key、独立文件优先读取、版本退位、幂等、归属/损坏拒绝、历史补齐与严格写入分离、保存异常清理、SSE 三份文件及旧 CHECK 升级。

## 8. 文件范围与工作区

新增：`src/cooking/graph/store.py`、`scripts/backfill_recipe_graph_files.py`、`tests/unit/test_recipe_graph_file.py`、本报告。

后端修改：`src/cooking/infra/asset_store.py`、`src/cooking/infra/registry/sqlite.py`、`src/cooking/infra/registry/schema.sql`、`src/cooking/graph/legacy_source.py`、`src/apps/api/main.py`、`src/cooking/compiler/pipeline.py`。

前端修改：`frontend/src/pipeline-pages.jsx`、`frontend/src/entry.jsx`、`frontend/src/recipes.jsx`、`frontend/src/presentation.js`、`frontend/src/graph.jsx`、`frontend/check-interface.mjs`。

测试支持调整：`tests/unit/legacy_graph_helpers.py`、`tests/unit/test_asset_store.py`、`tests/unit/test_graph.py`、`tests/unit/test_agent_integration.py`、`tests/unit/test_review_workflow.py`。

旧项目、Golden、设备适配器、scope_53、identity_tags、用户配置、.workbuddy 未改。15 份与本轮无关的既有 Git diff 已逐段核对保持一致，记录 `.tmp/v2-19/preserved-workspace.json`。已有 V2-15~18 补丁未清理，数据库、备份、运行资产和 .tmp 证据未加入 Git。

## 9. 剩余操作与边界

由项目负责人重启 8003 加载新后端及当前前端，然后检查上传/批量导入、流程查询按钮和下载。Codex 未操作 8003 生命周期。真实模型、真实浏览器点击、Neo4j 和设备联调均不属于本次已验证结果。

非 53 道范围未批量补建；符合现有契约的已有 valid 菜谱可通过 generate 补齐，缺 Canonical 或图谱不合法时返回 409。历史文件不规范化，兼容问题仍在并明确记录。

如需数据恢复，应先由负责人停止写入并保留当前库，再使用上述补建前备份；1531 个旧 Blob 保持原位置和内容。新增图谱文件不会覆盖旧文件，恢复前需先确认目标状态，不自动删除或回退运行数据。
