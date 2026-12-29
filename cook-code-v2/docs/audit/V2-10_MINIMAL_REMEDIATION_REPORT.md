# V2-10 最小整改报告

日期：2026-12-16。按照GPT最终整改决策实施；没有重复迁移、修改旧工程/Golden、访问真实LLM/Neo4j/设备。

## 修复内容与文件

- `src/cooking/devices/service.py`：从Registry读取真实当前Process的Asset ID、revision、哈希及语义指纹，不再假定revision=1或把RecipeRef用作process_to_artifact来源。HIT与新建均关联真实Process；后续新建执行资产的provenance.inputs记录Process来源。历史执行文件provenance不变。
- `src/cooking/infra/legacy_migration.py`：source_variant强制legacy/hit_eligible=0；在创建Recipe→Process边前停止冲突主资产提升；移除迁移侧重复添加执行关系。本轮未运行迁移。
- `scripts/repair_v2_10_lineage.py`：可重复执行的元数据修复，先核对迁移前备份与当前Blob对应关系，再保存当前完整数据库/assets备份与before记录；以事务更新隔离状态和关系，不重写Blob或创建revision。
- 已有工作台基线：`frontend/index.html`、`frontend/src/main.jsx`、`style.css`、`components.jsx`、`presentation.js`，以及`src/apps/api/main.py`和`src/cooking/agent/service.py`，按本轮授权纳入Git。这是此前工作区已有中文界面/API基线及A类展示补充，没有开展新功能。
- `docs/audit/V2-10_FINAL_ACCEPTANCE.md`补充正式豁免及整改后的统计；定向结果见`V2-10_MINIMAL_REMEDIATION_CHECK.json`、`V2-10_MINIMAL_REMEDIATION_LOG.json`。

## 备份与保护

已确认迁移前备份`var/backups/v2-10-20261216-190408-416275`内4个既有资产Blob，与当前assets对应文件字节一致。该备份实际为4个资产，早期记录中的“5个迁移前资产”不准确，以DeepSeek核对和当前备份为准。
修复前完整快照位于`var/remediation/v2-10-20261216-204507-556612/backup`；同级before.json/after.json/result.json保存完整元数据与操作结果。重复执行另存`v2-10-20261216-204602-495414`。
数据修复在单个SQLite事务内完成；脚本幂等检查为第二次94→94、47→47。全部1617个Blob字节、revision编号、content hash、原provenance、generations数据保持不变；唯一revision元信息变化是指定冲突资产的status和hit_eligible。
运行数据库、资产、完整快照和备份没有提交Git，提交的LOG仅包含统计和验证结果。

## 修复前后关系数量

| 关系 | 修复前 | 修复后 |
| --- | --- | --- |
| recipe_to_process | 48 | 47 |
| process_to_artifact | 92 | 47 |
| 其中错误Recipe来源执行边 | 47 | 0 |
| 执行资产拥有两条不同来源边 | 45组 | 0组 |
| 执行资产缺少正确Process来源 | 2 | 0 |
| 全部血缘边 | 140 | 94 |

47条错误Recipe来源边删除，45条已有正确Process边保留，冬笋2个既有执行文件补齐真实Process边；另删冬笋冲突Recipe到主Process的1条边。净减少46条。
所有47个有效执行资产都先用Recipe ID、真实Process AssetRef、Adapter版本及配置摘要重算生成键，与其原gen_key精确匹配后才修复，不按菜名猜测。

## 冬笋冲突隔离

`recipe:legacy:c070d0f70cc04853f27439db8b47a0cace22d2649cc7f3f43e441845d56c81db`现为legacy、hit_eligible=0，revision仍1，Raw/Canonical/Blob/provenance不变，不再指向主Standard Process。
主资产`recipe:dish_冬笋炒肉丝`未被覆盖，主Raw仍为空。菜谱列表仍265个主身份、47个HIT；valid Recipe从48降为47，Recipe资产总数仍266。
历史入口：`GET /api/recipes/dish_冬笋炒肉丝/assets`可列出隔离版本及status，再由返回url读取`GET /api/assets/recipe/{隔离Asset ID}?revision=1`，原Raw仍可查询。定向HTTP检查通过。

## Legacy generations正式豁免

编号：`V2-10-WAIVER-LEGACY-GENERATIONS`。依据本轮用户提供的GPT最终决策，保留1257个Legacy归档及现有generations，不重建、不补映射。
254个缺失映射来自三组重复gen_key（210、30、17个资产；净缺失209+29+16=254），精确键记录在CHECK文件中。generations仍1363行，revisions仍1617行。
`find_by_gen_key`原有SQL同时要求`status='valid' AND hit_eligible=1`，本轮定向检查1476个legacy/不可HIT的revision（含主Legacy菜谱与冲突副本）均返回None。此豁免只接受Legacy追溯映射不完整，不扩大为正常HIT的正确性豁免。

## Git提交与定向验证

- 既有必要工作台/API基线提交：`773f83b`。
- 本轮代码修复提交：`1c829098e60e55c0dfbbe874ef5c926a282bf681`。
- 最终报告提交SHA由`git log -1 --format=%H -- docs/audit/V2-10_MINIMAL_REMEDIATION_REPORT.md`定位，在交付回复中给出完整值，避免自引用哈希。
- 已逐项暂存并检查diff；未使用git add -A。README、本地config两个toml、用户删除的secrets.toml.example、.workbuddy、独立审查报告原文件和前序check-interface.mjs保留不动；密钥、数据库、var、备份、依赖目录未提交。
- SQLite完整性ok，47个执行血缘唯一且来源为Process；历史入口及主列表API通过。Adapter HIT与新建路径只在隔离数据库副本验证，运行资产未重新生成。前端生产构建通过。
- 首次隔离检查使用Python TemporaryDirectory遇Windows目录权限错误，改用工作区普通临时目录后通过，没有修改依赖或权限设置。未跑全套测试、未重复迁移。

## 剩余限制

6道自环菜谱仍Pending；冬笋既有双投影、robot profile同时保留美的执行参考等历史残差未删除。generic菜谱韭菜花炒肉未生成设备执行资产。
浏览器真实点击、pytest、真实LLM/Neo4j/设备、恢复演练仍NOT VERIFIED；本轮未扩大验证范围。Legacy生成键追溯按正式豁免保留。完整工作台必需源码与API现已提交，但运行资产按既有规则仍只在本机。
最小整改及定向检查完成，停止在V2-10，等待GPT最终放行。
