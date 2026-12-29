# 原始菜谱自动精细化实施与验收

## 数据保护与待确认范围

本轮只读审计 `cook-code-v2/var/graph-demo`。开发、候选恢复和界面验收均使用 `var/refinement-acceptance`。未删除原始数据、未切换正式数据目录、未修改模型/API 配置、未发送设备指令、未执行真实模型调用。

专家系统 `config/scope_53.json` 和前端 `catalog.js` 均明确列出 53 个稳定菜谱 ID。不能由 54 份设备工艺推导出 54 道独立菜谱。本轮将这 53 个 ID 作为**候选范围**，不擅自确定第 54 条。完整原库及范围外资产全部保留；新上传的正常业务菜谱通过 `business_membership` 自动加入候选日常范围，数量不被限制为 53 或 54。

需要用户确认的候选在 `additional-candidates.csv`：正常新增“腐竹炒肉片”、运行验收专用记录、端到端联调测试记录、旧 `recipe-...` 导入记录。固定 53-ID 清单自身也包含一条联调命名记录，因为它是既有明确清单成员，本轮没有凭名称将其删除。

## 数量异常逐项分析

1. **264 条原始菜谱**：正式资产表共有 268 个 recipe 资产；其中 1 个为 `source_variant` 导入冲突副本。267 个主资产里有 1 个（冬笋炒肉丝）缺少 raw 层，另有 2 个主菜谱标记已删除，因此旧首页的当前原始层数量为 264。它统计的是历史导入主记录，而不是专家目录中的业务菜谱。
2. **53 道与 54 条**：稳定证据是 53 个目录 ID。当前这 53 个 ID 中有 52 个具备原文。目录外的“腐竹炒肉片”是第 54 条的可能候选，但仍需用户确认；不能用时间截取、名称去重或设备数凑齐。`core-53-candidates.csv` 列出了全部目录成员，`additional-candidates.csv` 给出范围外候选。
3. **精细化 10 条**：主 recipe 资产有 11 份内嵌 refined，其中 1 份属于已删除验收记录；当前列表因此显示 10。另有 8 条 `refined_recipes` 快照、涉及 5 个稳定菜谱 ID。旧列表虽然检查快照存在性，但详情错误地用 recipe 修订号查快照修订号；两套修订编号并不等价。不能把快照条数与菜谱条数相加。
4. **已有 49 条标准工艺**：历史迁移从保存的结构化分层图生成 canonical 和标准工艺，使用 `build_process(..., use_llm=False)`，不要求当时存在独立 refined 登记。因此工艺数多于内嵌精细化数并不证明精细化已完成。当前可证明的目录范围工艺数见 `scope-comparison.json`；历史工艺保留来源和版本。
5. **未登记精细化内容**：两个实际运行目录的全部资产 JSON 均与 revisions / graph_projections 的 blob_path 完成对照，未发现无登记散落 JSON（`unregistered-json.json` 为空）。问题主要是已有内容没有独立精细化关联登记：库内有 13 份归档 category=refined JSON；53-ID 范围内可识别 8 道菜的 10 份不同候选精细化内容。已在隔离库恢复成 `refined:<recipe_id>` 的候选修订，保留原 ID 和原资产。由于缺少当前 raw 哈希证明，没有将它们冒充为有效完成；详情可比较、确认采用。
6. **历史、重复、测试数据**：`all-assets.csv` 按每份稳定资产 ID 分类；其中包含大量 `source_variant` 来源归档、数字 ID 历史集合记录，以及少量联调/验收记录。名称只用于展示和提出测试嫌疑，关联判断始终使用 natural_keys、asset_id、revision、provenance 和 edges。
7. **类型识别错误**：历史 `device-arm-a` 归档被旧设备工艺列表统计，形成总数与三类设备合计不一致。当前全部库存是 BTBU=31、Midea=21、OpenFire=3，另外 1 份 device-arm-a 来源归档；用户提供的旧时点是 30+21+3=54，外加该历史归档=55。正常新增“腐竹炒肉片”的 BTBU 资产可解释当前多出的 1 份。不能将不同审计时点的数量混用。
8. **ID 映射风险**：旧快照按 recipe_id 保存，内嵌 refined 按 recipe 资产修订保存；旧详情将两个 revision 等同造成漏读。新实现使用独立 refined asset_id、refinement_links 中的源 asset_id/revision/raw_hash，避免通过名字猜测。
9. **前后端筛选问题**：专家目录明确 53 个 ID，但旧管理层默认列出全部导入主资产；统计范围不一致。新两端后端使用共享候选范围，精细化完成率从该范围内有原文且未归档的原始记录逐条核对来源哈希计算，候选修订和无来源证据内容不计有效完成。
10. **数据目录不一致**：实查管理后端 health 返回 `cook-code-v2/var/graph-demo`，原端口专家后端 `/api/config/status` 返回 `cook-code-v2/.tmp/device-naming`。两者不是同一数据库。专家运行库还多出 `artifact:dish_黑木耳炒山药:openfire_household`。已保留该库完整证据副本，并将这份额外关联资产的原 ID、版本、来源和连线复制到隔离验收库；没有改写任一原目录。两个隔离后端统一使用 `var/refinement-acceptance`，已验证稳定 ID 列表和精细化结果一致。详见 `runtime-data-difference.json`、`expert-runtime/audit-summary.json`。

原库文件 SHA256 审计前后相同，值保存在 `audit-summary.json`。审计脚本使用 SQLite `mode=ro`，不通过会执行 DDL 的 repository 打开正式库。

## 自动精细化流程

1. 两端新增、上传、批量上传、原文编辑通过共享 repository 保存原文。
2. repository 的同一事务写入来源修订、业务成员和持久任务；失败则同时回滚。相同内容先进行 raw 哈希匹配，复用稳定 ID 和唯一任务。
3. HTTP 立即返回“原文已保存”。精细化执行不占用请求线程；模型不可用时仍可查看原文。
4. 独立 worker 事务领取任务并获得唯一租约，心跳续租；共享并发上限作用于多个 worker 进程。过期租约可重领，旧 owner 无权提交。
5. worker 调用原 `prepare_refined_recipe`：adapt → standardize → refine。原步骤分类、任务优先级、形状/温度/时间/调料用量 Prompt 与 `llm.toml` 路由完整复用，未用原文复制替代。该阶段不自动生成图谱、标准工艺或设备工艺。
6. 保留原算法的执行路径，并额外观察其模型调用：原分类器和 RefineTask 自带的失败回退不会被当作成功发布。任何模型失败会使后台任务失败/重试，防止把降级原文当精细化结果。
7. 校验 identity/name/ingredients/steps，再在事务中核对当前来源哈希、删除状态和租约，保存独立 refined 修订及 provenance。
8. 当前有效结果通过 `refinement_heads` 选择。自动结果遇到人工 head 时仅保存候选修订，人工 head 不被覆盖；可查看候选差异并明确采用。
9. 原文更新使旧待处理任务 stale；运行中旧任务不能写回新来源。下游工艺根据原 recipe_to_process 来源关系标记过期，不自动重建。

### 队列与失败恢复

状态包括 pending/running/succeeded/failed/stale/cancelled。任务持久化于 SQLite，唯一键为 source_asset_id + raw_hash。领取使用 BEGIN IMMEDIATE，租约默认 45 秒、10 秒心跳；自动最多 3 次尝试并退避，手动可重试。任务记录保存尝试次数、时间、耗时、模型与提供方名称、来源版本和错误类型；不存储 provider 原始异常文字或 API Key。

HTTP 上传回执仍使用兼容旧前端的短期 receipt；真正的精细化任务及结果全部持久化，服务重启后从 `/api/refinement/jobs` 可查。新增原文不需要等待回执事件重放才能持久化。

## 前端

- 原始菜谱：精细化状态筛选、版本、完成时间、查看结果、重新精细化、失败原因、批量补齐 dry-run 及范围确认。
- 精细化菜谱：独立版本、对应原文、来源版本、生成方式、人工修订保护、历史版本、差异、候选确认采用。
- 首页：同一范围内有效原文、有效完成、等待、运行、失败、待更新、缺失和完成率，10 秒刷新真实后端。
- 专家系统：新增原文成功立即返回，后台排队提示；读取共享 head 与管理系统一致。

## 历史补齐预览

`backfill-preview.json` 是当前隔离副本的真实 dry-run：53 个目录候选，1 个缺原文，8 个来源待核验，44 个真正缺少可恢复精细化。没有批量登记付费任务。

`model_calls=44` 表示预计需处理的**菜谱任务数**，不是 HTTP 模型请求次数。每个任务至少包含标准化及各步骤分类；按需还有改写调用和重试，因此实际模型 API 请求次数高于该值，执行前应按确认范围进一步评估费用。没有宣称 44 次 API 调用即可完成。

只有满足稳定 ID + 精确 raw_hash 的已有快照才自动恢复成有效修订。缺证据内容恢复为候选，等待人工核验。历史 raw 缺失时不从工艺或生成结果反造原始菜谱。

## 启动与验收

保留正式四服务及数据目录。本轮隔离服务地址：

| 服务 | 地址 |
|---|---|
| 专家前端 | http://127.0.0.1:15273 |
| 管理前端 | http://127.0.0.1:15274 |
| 专家 API | http://127.0.0.1:19003 |
| 管理 API | http://127.0.0.1:19004 |

在项目根目录执行 `python scripts/run_refinement_acceptance.py`。该脚本固定拒绝正式 graph-demo 目录，遇到已有端口不杀进程；worker 默认 watch-only（在线、禁止模型消费）。可重复启动，保留已有验收进程。

独立 worker：设置 PYTHONPATH 为 cook-data-core/src 和 cook-code-v2/src，然后执行：

```powershell
python -m cooking.recipes.refinement_worker --data-root var/refinement-acceptance --scan
python -m cooking.recipes.refinement_worker --data-root var/refinement-acceptance --restore-candidates
python -m cooking.recipes.refinement_worker --data-root var/refinement-acceptance --watch-only
```

确认范围并允许模型费用之后，才使用 `--allow-model-calls --concurrency 2`。`--scan --apply` 只登记确认范围任务；网页先预览、再确认。当前未执行这两项付费相关操作。

`start-all.bat` 已纳入 `start-refinement-worker.bat`，默认 watch-only。单独启动两端仍不依赖对方运行；管理系统不导入专家源码。shared core 只负责持久化及通用 HTTP 接口，模型与算法留在专家 worker。

## 未解决或待确认事项

- 第 54 条业务记录尚未由用户唯一确认；范围清单为候选，不做正式切换。
- 历史 8 道菜的精细化候选缺当前原文哈希证据，需人工核验；冬笋炒肉丝缺原文，需从可靠原始来源补录。
- 未执行真实模型集成测试；所有模型自动化验证均明确使用测试替身，真实费用为 0。只有确认范围及费用后才能验证实际生成质量。
- 现有旧 API 上传后的“立即生成工艺”行为按本轮要求改为排队精细化。手动工艺生成仍是独立业务动作，不由本轮 worker 执行。
- 正式数据不含本轮新增任务表和精细化关联登记；上线前应在停止正式写入、备份后应用已验证迁移，不能直接覆盖正式库。

代码改动及测试清单见 `CODE-AND-TESTS.md`，逐条资产及来源证据见 CSV/JSON 文件。
