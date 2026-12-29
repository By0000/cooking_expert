# V2-10 DeepSeek独立审查材料

本文件仅准备审查材料，未向外部服务发送数据。请结合最终验收报告判断，不以迁移执行报告中的完成措辞代替最终放行。

## Git与关键代码

- 迁移核心：`14dcd3d532f8ebe2077322f897e90fd899f8819e`。
- 迁移报告与证据：`8d6ab4698dc60581ac7c4b2ebc8eab24fc32ac92`。
- 收尾提交：`git log -1 --format=%H -- docs/audit/V2-10_FINAL_ACCEPTANCE.md`；由最终交付回复提供精确SHA。
- `src/cooking/infra/legacy_migration.py`、`scripts/migrate_legacy.py`：只读来源、归档、冲突、失败manifest及当前生成链。
- `src/cooking/infra/registry/sqlite.py`：source_variant、status/hit_eligible与主资产选择。
- `src/cooking/infra/asset_store.py`：四层、版本下载、Legacy保护、HIT。
- `src/cooking/graph/service.py`、`projector.py`：当前投影查询与Legacy边界。
- `src/cooking/devices/service.py`：设备执行资产生成键和读取。
- `src/apps/api/main.py`：当前工作区含此前未提交API适配，不全部属于迁移提交。
- `frontend/src/main.jsx`、`components.jsx`、`presentation.js`：当前工作区中文界面，混合前序未提交工作。明确A内容见`docs/audit/V2-10_FRONTEND_A_ONLY.patch`，该补丁不是相对HEAD可直接应用的独立功能提交。

## 报告、执行日志与数据库证据

- `docs/audit/V2-10_FINAL_ACCEPTANCE.md`：逐项PASS/PARTIAL/NOT VERIFIED结论。
- `docs/audit/V2-10_FINAL_ACCEPTANCE_EVIDENCE.json`：本轮只读统计、14个GET结果、读取不增revision、pytest缺失、实时HTTP失败。
- `docs/audit/V2-10_FINAL_WORKTREE_INVENTORY.json`：开始时Git状态、文件归属与SHA。
- `docs/audit/V2-10_MIGRATION_EXECUTION_REPORT.md`：迁移范围、冲突、备份、6道Pending。
- `docs/audit/V2-10_MIGRATION_MANIFEST.json`：来源路径、SHA-256、目标ID、转换与冲突。首次归档计数修正说明在counter_reconciliation，不能只看original_run_counters。
- `docs/audit/V2-10_GRAPH_SUMMARY.json`、`V2-10_BUSINESS_CHECK.json`、`V2-10_IDEMPOTENCY.json`：前轮可靠验证，未重复迁移。
- 本地原始运行记录：`var/migration/v2-10-first-manifest.json`、`v2-10-repeat-manifest.json`、`v2-10-business-check.json`、`v2-10-idempotency.json`。
- 数据库：`var/graph-demo/registry.sqlite3`；Blob：`var/graph-demo/assets`。两者不在Git，审查需本机只读访问。
- 迁移前备份：`var/backups/v2-10-20261216-190408-416275`，未做恢复演练。

## 统计速查

265主身份=47 HIT+218 Legacy；266 Recipe资产=265主资产+1冬笋冲突副本；48 valid Recipe=47有效主资产+1 valid冲突副本。
四层非空Raw264/Refined9/Canonical53/Process47；Raw264不是独立原始菜谱数，独立Raw为210。
48投影=迁移前2+新增46，当前主图谱覆盖47菜谱；48行均pending/upsert，冬笋有2条。
有效设备文件BTBU29/Midea18，包含迁移前各1份；不是本轮新增数，也不是对应设备菜谱数。
1617资产/1617 revision，全部revision1；1257 Legacy artifact。当前读取前后上述数量不变。

## 需要审查的结论与风险

1. 是否接受数据/API验收PASS、整体PARTIAL，保持6道自环Pending而不自动修复。
2. 是否接受Raw/Refined缺失层与原始ID分离策略，以及冬笋冲突副本不提升为主资产。
3. Graph Summary没有Tool是来源未明确声明，不应为满足标签数量伪造工具。
4. 浏览器工具因URL允许性检查停止，真实HTTP端口不可达；没有真实点击、截图和文件下载验收，不能冒充通过。
5. 当前前端只部分暴露四层与历史执行文件，按食材图谱结果仅显示数量；A与B混合未提交，Git HEAD不能完整复现当前中文工作台。
6. `.venv`无pytest，本轮没有安装或调整环境；已用只读TestClient补充必要读取检查。
7. 现有迁移工具并非数据库/文件系统全局事务，失败后靠manifest和完整备份恢复；本轮没有迁移或恢复操作。
8. 本轮未做新架构审查，也未复核设备生成键的全部规格配置情形；不能将已验证的读取/HIT扩大成所有生成配置正确性。

请给出独立审查意见，由GPT最终放行。本轮不开展V2-11、不继续开发功能。
