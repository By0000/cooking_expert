# V2-10 独立审查报告（DeepSeek）

- 审查日期：2026-12-16
- 审查对象：最终提交 `d4322c330e443339de72a72bf0db5965dfeb4397`
  - 迁移核心：`14dcd3d532f8ebe2077322f897e90fd899f8819e`
  - 执行报告提交：`8d6ab4698dc60581ac7c4b2ebc8eab24fc32ac92`
- 审查角色：独立技术审查（不代替 GPT 作最终放行决定）

## 1. 审查依据

本次仅做只读审查，未重新执行迁移，未修改代码、数据库、Golden 或运行资产，未连接真实 LLM、Neo4j 或设备。

已阅读并交叉核对：

- `docs/audit/V2-10_FINAL_ACCEPTANCE.md`
- `docs/audit/V2-10_DEEPSEEK_REVIEW_PACKET.md`
- `docs/audit/V2-10_FINAL_ACCEPTANCE_EVIDENCE.json`
- `docs/audit/V2-10_MIGRATION_EXECUTION_REPORT.md`
- `docs/audit/V2-10_MIGRATION_MANIFEST.json`
- `docs/audit/V2-10_BUSINESS_CHECK.json`、`V2-10_GRAPH_SUMMARY.json`、`V2-10_IDEMPOTENCY.json`
- `docs/audit/V2-10_FINAL_WORKTREE_INVENTORY.json`、`V2-10_FRONTEND_A_ONLY.patch`
- 代码：`src/cooking/infra/legacy_migration.py`、`src/cooking/infra/asset_store.py`、`src/cooking/infra/registry/sqlite.py`、`src/cooking/graph/service.py`、`src/cooking/graph/projector.py`、`src/cooking/devices/service.py`、`src/apps/api/main.py`、`scripts/migrate_legacy.py`、`frontend/src/*`
- 运行数据：以 SQLite `mode=ro` 只读连接核查 `var/graph-demo/registry.sqlite3` 与 `var/graph-demo/assets`，并读取 `var/backups/v2-10-20261216-190408-416275` 中的迁移前备份。
- Git：核对提交内容、工作区状态、已跟踪/忽略文件、配置与密钥风险；按清单重新计算工作区文件 SHA-256。

验证限制：未执行 pytest，未运行真实浏览器/常驻 HTTP 服务，未调用真实模型、Neo4j 或设备，未执行恢复演练。这些属于本轮验证环境限制，不等同于数据迁移失败。

## 2. 关键证据

### 2.1 数据库、资产与备份独立复核

| 核查项 | 独立读取结果 | 判断 |
| --- | --- | --- |
| SQLite 完整性 | `PRAGMA integrity_check` 返回 `ok` | 通过 |
| 资产与版本总量 | `assets=1617`、`revisions=1617`，全部资产仅 revision 1 | 与报告一致 |
| Blob 完整性 | 1617 个 revision blob 均存在，字节数与 `bytes` 字段全部一致 | 通过 |
| Recipe 资产 | 266 个 Recipe 资产 = 265 个主资产 + 1 个冬笋冲突副本；主资产 ID 无重复 | 主身份数量正确 |
| 主身份 ID 构成 | 265 主身份 = 210 数值 ID + 54 个 `dish_` ID + 1 个 `recipe-青椒炒肉丝-1794665913035`；其中 53 个有 canonical，另有 1 个 `dish_端到端联调测试菜20261028土豆胡萝卜炖鸡` 只有历史层、1 个历史参考 ID | 与“265/53/2 历史参考”口径可对账 |
| 四层（主资产） | Raw 264、Refined 9、Canonical 53、Process 47；53 个 canonical 与 47 个 process blob 均可解析 | 与证据 JSON 一致 |
| Raw ID 分组 | 主资产 Raw 264 = 210 数值 ID + 53 个 `dish_` ID + 1 个其他 ID；`dish_冬笋炒肉丝` 主资产 Raw 为空 | 与报告一致；其 Raw 保存在冲突副本 |
| 待处理菜谱 | 6 个 canonical 无 process：`dish_宫保鸡丁`、`dish_番茄炒鸡蛋`、`dish_联调验证鸡肉土豆炖菜20261028B`、`dish_西红柿炒鸡蛋`、`dish_酸辣土豆丝`、`dish_青椒炒肉丝`；manifest 原因为 `Canonical dependency self-loop cannot be projected` | 与报告一致 |
| Legacy 归档 | 1257 个 artifact 归档全部为 `artifact:legacy:*`，status=`legacy`、hit_eligible=0；类别计数合计 1257 | 新旧归档身份区分正确 |
| Legacy 设备执行归档 | 旧执行文件归档（如 `artifact:legacy:267c...`）带完整原文件 base64，recipe_id 保留为 `recipe-青椒炒肉丝-1794665913035`，device_id 保留历史值 `device-arm-a`，未关联到数值 ID | 未发现错误 ID 猜测关联 |
| 有效设备执行资产 | 47 个 valid artifact（BTBU 29、Midea 18），资产 ID 均为 `artifact:{recipe_id}:{device_id}`，payload 与 natural_keys 一致；45 个菜谱各 1 份，冬笋 2 份，`dish_韭菜花炒肉` 为 `generic` profile 无执行资产 | 数量与报告一致；存在下述历史残差 |
| 图谱投影 | 48 行 / 47 个 process 锚点，全部 `pending`；47 个有效主菜谱均有最新投影；最新 47 份投影 nodes=2510、relationships=2991，与 `V2-10_GRAPH_SUMMARY.json` 一致；无缺失投影 blob | 离线投影覆盖通过；未同步 Neo4j |
| 迁移前备份 | `v2-10-20261216-190408-416275` 完整性 `ok`，含 4 资产（冬笋 recipe/process/bTBU/Midea）、3 边、2 投影；当前数据库中这 4 个资产的内容哈希、gen_key、status 全部保持不变 | 历史主资产未被覆盖或删除 |

### 2.2 迁移实现与运行数据核对发现的异常

以下不是“文件是否存在”的问题，而是实际关系表/状态值中的可观测事实：

1. **冬笋冲突副本状态与关系未真正隔离**
   - 资产：`recipe:legacy:c070d0f70cc04853f27439db8b47a0cace22d2649cc7f3f43e441845d56c81db`
   - 实际 `status=valid`、`hit_eligible=1`，provenance 为 `legacy-import/v2.10.0`、`verification=converted_no_llm`；而报告将其描述为“历史带 Raw 版本保存在冲突资产中”，但 valid 状态会让按 `status='valid'` 取数的路径把它当作有效资产。
   - 冲突副本 `natural_keys={recipe_id: dish_冬笋炒肉丝, source_variant: ...}`，主资产 `recipe:dish_冬笋炒肉丝` 仍为 pre-migration 资产，Raw 为 `null`；冲突副本持有迁移生成的 Raw+Canonical。
   - 当前 `edges` 存在一条 `recipe:legacy:c070... → process:dish_冬笋炒肉丝` 的 `recipe_to_process` 边（创建逻辑在 `legacy_migration.py:287` 先 `add_edge`，随后 288-291 行才发现主资产与冲突资产不一致并 `continue`）。这构成冲突副本对主 process 的错误关联。
   - 影响：`AssetStore.list_recipes`、`latest_for_recipe` 通过 `source_variant` 排除了它，但 `find_by_semantic`/`find_by_content_hash` 等按 status/语义过滤的读取、`asset_versions` 下载列表以及前端版本表仍会显示其为 valid；冲突隔离不完整。

2. **`process_to_artifact` 血缘边存在错误来源与重复**
   - `edges` 中 `process_to_artifact` 共 92 行：其中 47 行 `src_asset_id` 是 `recipe:*`，45 行是 `process:*`。
   - 45 个执行资产同时拥有“recipe → artifact（错标为 process_to_artifact）”和“process → artifact”两条边；冬笋的 2 个历史执行资产只有 recipe → artifact 的错误边，没有正确的 process 来源边。
   - 根因组合：
     - `src/cooking/devices/service.py:38` 使用 `add_edge(recipe_ref, ref, "process_to_artifact")`（该行在 V2-9 前序提交已存在，并非本次新增）；
     - `legacy_migration.py:304` 在调用 `build_execution` 后又额外 `add_edge(process_ref, decision.artifact, "process_to_artifact")`，导致新增 45 个执行资产同时产生两类边；
     - 冬笋因 288-291 行提前 `continue`，既不修正旧边也没有补 process 边。
   - 影响：验收报告只核对了 `edges=140` 总数未变，没有验证边语义；当前数据中存在 47 条错误来源边、45 组重复边，以及 2 个执行资产缺失 process 血缘，属于资产血缘真实缺陷。

3. **`generations` 映射不完整，存在重复 gen_key 覆盖**
   - `generations=1363`，较 1617 个 revision 少 254 条；缺失的全部是 `artifact` 的 legacy 归档。
   - 存在 3 组重复 `revisions.gen_key`：
     - `legacy-file:2c796...`：210 个 legacy raw 归档共用（来源 `cooking-process/data/raw/recipe_raw.json`，210 个 recipe_id）
     - `legacy-file:7766ae6...`：30 个 legacy structured_graph 归档共用（`菜谱机械臂文件_30道.json`）
     - `legacy-file:f05c52d...`：17 个 legacy structured_graph 归档共用（`美的菜谱文件_17道.json`）
   - 原因是 `archive()` 的 gen_key 仅由 path/sha/member 组成，不含 recipe_id，而 `repo.put` 的 `generations` 以 gen_key 为主键 `INSERT OR REPLACE`，后写覆盖前写；同时每个归档资产仍被单独创建为不同 asset_id。
   - 目前这些资产均为 legacy、hit_eligible=0，暂不会造成 HIT 误复用，但 lineage/generation 追溯表与 revision 不一致，属于数据血缘元数据缺陷，也会使后续批量审计/幂等核对失真。

4. **前序遗留、本轮未新增但应在结论中说明的残差**
   - 冬笋有 2 条历史 Graph Projection 指向同一 `process:dish_冬笋炒肉丝` revision 1、同一 gen_key，但图内容哈希不同（64 节点/68 节点），备份中已经存在；当前查询按 created_at 取较新一份（68 节点），旧投影未清理。非 V2-10 本轮引入，报告已提及“冬笋占 2 条历史投影”。
   - 备份中冬笋原资产包含 `btbu_robot` 与 `midea_steam_roast` 两个执行资产，而其 canonical `device_profile=robot`；迁移保持了这两个既有资产，未新增/删除，但按 profile 与 device 的一致性看是历史残差。报告只解释“18 份 Midea 不能解释为 18 道菜谱”，未点明单道菜谱的 profile 不一致。
   - `dish_韭菜花炒肉` 的 canonical `device_profile=generic`，本轮未生成执行资产，属于按设计无 `robot/steam_roast` profile，不是设备生成失败；建议报告中明确这一点。

5. **Git 与验证边界**
   - `d4322c3` 仅新增验收文档、证据 JSON、清单和 A 类补丁；迁移实现位于 `14dcd3d`；`8d6ab46` 为执行报告/证据。没有提交运行数据库、备份、`var/` 或本地密钥。
   - `V2-10_FINAL_WORKTREE_INVENTORY.json` 列出的 12 个文件 SHA-256 与当前工作区全部一致；`V2-10_FRONTEND_A_ONLY.patch` 以 `git apply --reverse --check --unidiff-zero` 可验证其补丁内容确实存在于工作区（常规 `git apply` 因零上下文/行号需加 `--unidiff-zero`），但该补丁依赖未提交的 B 类基线，不是相对 HEAD 可独立应用的提交。
   - 工作区仍有 9 个已修改文件和 3 个未跟踪文件（README、config/graph.toml、config/llm.toml、frontend/index.html、frontend/src/main.jsx、frontend/src/style.css、secrets.toml.example 删除、src/apps/api/main.py、src/cooking/agent/service.py；未跟踪 check-interface.mjs、components.jsx、presentation.js）。
   - 关键差异：HEAD 的 `src/apps/api/main.py` 没有 `GET /api/recipes/{recipe_id}/assets` 和 `POST /api/recipes/{recipe_id}/process` 路由，`/api/recipes` 也未过滤 `source_variant`（在 HEAD 上会把冬笋冲突副本作为重复 recipe_id 返回）；`V2-10_FINAL_ACCEPTANCE_EVIDENCE.json` 中 `historical_versions` 等 GET 检查依赖工作区当前版本的 `main.py`，不能在 clean HEAD 上复现。
   - 前端 A 类改动与 B 类中文工作台源码混合未提交；当前工作区的完整工作台不能仅由 HEAD 源码重现。报告已如实标注 Git 交付 PARTIAL。
   - 密钥检查：已跟踪文件与 HEAD 中未发现真实 API key/secret/password 值；`secrets.toml` 被 `.gitignore` 忽略，未被跟踪；`secrets.toml.example` HEAD 版本为占位符。当前 `config/graph.toml`、`config/llm.toml` 的工作区改动属于 C 类，未进入提交；`secrets.toml` 不应被 `git add -A` 带入。

## 3. 发现的问题与交付影响

### 必须处理（影响数据完整性/血缘）

- **问题 1：冬笋冲突副本隔离不彻底。** 冲突副本为 `status=valid`、`hit_eligible=1`，并带有一条 `recipe_to_process` 边指向主 process。应将该副本按明确的隔离语义保存（historical/legacy、非 hit_eligible，或采用经确认的隔离字段并在所有读取路径过滤），并删除/不产生错误 `recipe -> process` 关联；同时更新验收说明，明确主资产 Raw 仍为空、Raw 仅在隔离副本中的事实。
- **问题 2：执行资产血缘边错误。** 47 条来源为 recipe 却被标记为 `process_to_artifact` 的边、45 组重复边、冬笋 2 个执行资产缺少正确 process 边。V2-10 本轮为 45 个新执行资产引入了错误边，应修复 `devices/service.py` 的边来源（使用/构造对应 process AssetRef）并去重迁移侧重复添加，再以受控修复脚本校正数据、保留 revision 与备份记录；否则“Raw/Process/执行资产血缘正确”不能成立。
- **问题 3：`generations` 与 legacy 归档映射不一致。** 254 个 legacy 归档无 generation 行、3 个 collection 文件共用 gen_key（210/30/17 资产）。虽然当前不会触发 HIT 误复用，但属于可验证的数据血缘/幂等元数据缺陷。建议修复 gen_key 唯一性并补齐 generations，或在 GPT 明确豁免时将其记录为已知限制并保证 `find_by_gen_key` 不返回 legacy 资产。

### 交付边界与验证缺口（需 GPT 决定是否以豁免关闭）

- **问题 4：Git HEAD 不可重现当前完整工作台与部分 API 检查。** 主要是未提交的 `main.py` 适配、前端 B 类组件以及 A+B 混合源码。迁移核心和验收证据可追溯，但“从 HEAD 单独检出即可获得当前界面/历史版本 HTTP 读取”不成立；这是 Git 交付完整性问题，不是数据迁移丢失。
- **问题 5：验证范围限制。** 真实浏览器点击/截图/下载、常驻 HTTP 服务、pytest、真实 LLM/Neo4j/设备均未验证；Neo4j 48 条投影均为 `pending`，不能宣称同步。报告已正确标注 NOT VERIFIED；这些不应被当作数据迁移失败，但也不能被“API TestClient 通过”替代为端到端通过。
- **问题 6：报告需补充的既知事项。** manifest 的 11 个 issues 中除 6 个自环 Pending 外，还包括 2 个 `function_graph_missing_recipe_id`、1 个 `corpus_missing_recipe_ids`；以及冬笋既有双投影、既有两个设备资产与 profile 不一致。建议在最终验收说明中单独列出，避免只按总量口径造成误读。

## 4. 结论分类（独立审查建议）

### A. 数据迁移：PARTIAL

- 支持通过的事实：迁移前备份中的 4 个既有资产全部保持原内容/状态；1617 个资产均有完整 blob 且仅 revision 1；265 个主菜谱身份、53 个 canonical、47 个有效 process、218 个 legacy 主身份、1257 个隔离的 legacy 归档、47 个有效执行资产均可核对；6 个自环菜谱保留 Pending 并记录了原因；旧 Raw/Graph/执行归档与新资产身份区分明确；未发现历史菜谱丢失或错误猜测 Recipe ID。
- 不满足 PASS 的原因：冬笋冲突副本 `status=valid/hit_eligible=1` 且挂有错误 `recipe_to_process` 边，隔离不完整；执行资产存在 47 条来源错误的 `process_to_artifact` 边、45 组重复边及 2 个缺失正确 process 边的资产；`generations` 有 254 个归档缺失和 3 组重复 gen_key。数据内容未丢失，但血缘/隔离语义存在真实缺陷，需修复或由 GPT 明确豁免。

### B. 新项目资产使用能力：PARTIAL

- 支持通过的事实：`AssetStore` 的 `list_recipes`、`check`、`get_layers`、`asset_versions`、`read_asset` 实现可覆盖按 Recipe ID 列表/详情、四层读取、图谱查询、执行资产读取、历史版本读取；数据层中主资产与归档 blob 完整；证据 JSON 的 14 个工作区 GET 检查通过且读前后无 revision 变化。
- 未满足 PASS 的原因：这些 HTTP 读取依赖当前未提交工作区 `main.py`；clean HEAD 缺少历史版本路由且列表未过滤 `source_variant`（会重复列出冬笋冲突身份）；主资产 `dish_冬笋炒肉丝` 的 Raw 层为空，Raw 只在被错误标为 valid 的冲突副本中；前端真实浏览器使用、四层完整展示与文件下载仍未验收。核心读取实现可用，但完整工作台能力和提交可复现性均为 PARTIAL。

### C. Git 交付完整性：PARTIAL

- 支持通过的事实：最终提交包含必要验收文档，迁移核心与报告提交可追溯；工作区清单 SHA 全部匹配；无运行数据库/备份/密钥进入 Git；配置模板无真实密钥，`secrets.toml` 被忽略；A 类补丁内容与工作区相符，可反向校验；报告已明确披露未提交范围。
- 未满足 PASS 的原因：工作区仍有影响复现的未提交实现（`main.py` API 适配、前端 B 类及 A+B 混合文件、agent 服务中文改动）；HEAD 不能独立复现验收使用的历史版本接口和中文工作台；若后续直接 `git add -A`，有把 C 类配置改动、文件删除和混合改动带进提交的风险。未发现已提交密钥泄露。

### D. 整体 V2-10：PARTIAL

- 不给 FAIL：未发现历史菜谱丢失、资产被覆盖、数据不可读取或密钥泄露；核心迁移资产齐全、可查询，备份可验证，6 道 Pending 保留合理。
- 不给 PASS / PASS WITH WAIVER：A、B、C 三项均为 PARTIAL，且 A 中的冲突隔离与执行血缘边是迁移产物中的真实数据完整性缺陷，不是单纯环境限制；在这些缺陷未修复、未被 GPT 明确书面豁免前，不宜宣布 V2-10 完整通过，也不应把“1617 资产/48 投影数量正确”扩大为血缘与隔离正确。

## 5. 是否存在数据安全风险

- **密钥/配置泄露风险：未发现已提交风险。** 已跟踪文件与 HEAD 未发现真实密钥；`secrets.toml` 处于忽略状态，不应提交。风险点是工作区存在 C 类本地配置修改和 `secrets.toml.example` 删除，后续提交时不得使用整包暂存。
- **数据丢失风险：低（本次未发现）。** 迁移前备份完整且当前保留了全部 4 个原资产；备份与当前 Blob 均可读；但恢复演练未执行，恢复必须按报告要求同时恢复 SQLite 与 assets 目录。
- **数据完整性风险：中等。** 冲突副本 valid/hit_eligible=1 与错误 `recipe_to_process` 边、47 条错误来源的 `process_to_artifact` 边及重复边、`generations` 重复/缺失，可能使按状态、语义、血缘或代际键的后续查询产生错误判断；需在放行前处理或明确豁免。
- **外部安全影响：无已发现影响。** 本轮未访问真实 LLM、Neo4j、设备；Neo4j 同步状态均为 pending，不能视为已同步。

## 6. 是否建议结束 V2-10 / 进入下一阶段

- **是否建议结束 V2-10：** 作为独立审查意见，不建议在当前状态下无条件结束 V2-10 并给出完整 PASS。建议先完成最小范围整改：
  1. 修正冬笋冲突副本隔离（状态/hit_eligible 与错误 `recipe_to_process` 边），并明确主资产 Raw 缺失的可接受读取路径；
  2. 修正 `process_to_artifact` 边来源与重复/缺失问题，重新核对全部执行资产血缘；
  3. 处理或明确豁免 `generations` 对 legacy 归档的重复/缺失；
  4. 由 GPT/用户决定是否提交 B 类必要源码（至少 `main.py` 路由修复与前端依赖文件），或明确只关闭“迁移核心”范围并记录完整工作台未可复现。
  若 GPT 决定以带豁免方式结束，应将上述 1-3 作为明确豁免项并保留修正版本/验证记录，不宜把当前结果表述为血缘、冲突隔离和 Git 交付全部通过。
- **是否建议进入下一阶段：** 不建议立即进入 V2-11 或开展下一阶段功能开发。待上述数据血缘/隔离问题完成最小修复并由 GPT 放行后，再进入下一阶段；真实浏览器/常驻服务/pytest 与 Neo4j/设备验证缺口可作为后续验证项跟踪，但不应阻塞对其性质为“环境限制”与“数据迁移缺陷”的区分。

> 本报告仅提供独立审查结论与证据，不代替 GPT 的最终放行决定。
