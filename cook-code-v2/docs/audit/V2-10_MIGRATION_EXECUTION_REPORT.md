# V2-10 历史数据资产迁移执行报告

执行日期：2026-12-16。目标工程：`D:\work\cook-code-v2`。

## 执行结果

迁移已实际写入 V2-9 使用的 `var/graph-demo/registry.sqlite3` 和 `var/graph-demo/assets`。
没有调用 LLM、连接 Neo4j 或访问真实设备；旧工程保持只读，冻结 Golden 文件未修改。

当前系统有 **265 个可查询 Recipe ID、47 道有效菜谱、47 份有效 Standard Process**。
265 个 ID 包含 210 个数值型历史 ID、53 个 final_json 菜谱 ID，以及 2 个只具备历史参考资料的 ID。
数值 ID 以字符串自然键保存，原始数值类型仍完整保留在源文件中；没有根据菜名将 210 道与 53 道强行关联。

| 项目 | 实际结果 |
| --- | --- |
| 独立 Raw 菜谱 | 210 道，以原始 ID 保存；原文不同版本分别归档 |
| final_json | 53 个菜谱 ID，全部保留原始文件与来源；53 份转换为 Canonical |
| 转换成功 | 47 道可构建 Standard Process；其中 46 道新增为当前主资产，1 道保留当前已有主资产 |
| Legacy/Pending | 6 道自环菜谱，无有效 Process、无新版投影、无新设备执行资产 |
| Intermediate | 36 份阶段文件，全部归档，未重新执行阶段 |
| Review | 3 份审核记录，保留原始状态、issues、resolution、structured 等字段 |
| 历史标准工艺参考 | 2 份，仅归档，未提升为 Active Process |
| 本轮 Process | 新建 46 份，复用 1 份；当前有效主 Process 共 47 份 |
| 本轮 V2-6 GraphProjection | 新建 46 份；47 道当前有效菜谱均能查询当前投影 |
| 投影表总行数 | 48，包含迁移前已有的 2 行；总行数不等于当前有效菜谱数 |
| 原始 raw_dag_v1 | 210 份，原样保存为 Legacy Graph，未写成 V2-6 投影 |
| 本轮北工商执行资产 | 新建 28 份；隔离预检为 29 份，差异来自已有冬笋菜谱的冲突保护 |
| 本轮美的执行资产 | 新建 17 份 |
| 当前有效设备执行资产总数 | 北工商 29 份、美的 18 份，含迁移前各 1 份 |
| 历史设备执行参考 | 95 个归档条目，保留原始文件、源版本、生成配置及成员记录，不可派发 |
| 原始文件归档 | 1257 个 Legacy artifact，来自 884 个不同源文件；集合文件按成员与 Recipe ID 关联 |
| 新增 Registry 资产 | 1612 个：265 recipe、46 process、45 当前 execution、1257 legacy artifact；迁移前为 5 个 |
| Registry 当前状态 | 1617 assets、1617 revisions、140 条资产血缘边 |

Active/Legacy 统计需区分主资产和冲突副本：主菜谱 47 Active、218 Legacy；Recipe 资产总计 266 个，包含 1 个保留原 Recipe ID 的冲突副本。Registry 中 valid Recipe 共 48 个。Legacy artifact 共 1257 个，均设置 `hit_eligible=0`。

四层接口当前非空数量为 raw 264、refined 9、canonical 53、process 47。缺失层没有调用模型补齐。53 份 final_json 是历史结构化最终产物，不冒充 53 份独立的 refined 阶段文件；原始 final_json 均可从 `structured_graph` 归档下载。9 份当前主 refined 来自明确记录的历史阶段；其他历史副本仍在版本资产中。

## 数据来源与保留方式

本轮沿用已建立的迁移工具和预检清单，没有重新设计存储。
工作区没有找到用户提及的 `V2-10_MIGRATION_DISCOVERY.md`，实际清单及逐项 SHA-256 记录在同目录的 `V2-10_MIGRATION_MANIFEST.json`。

- `cooking-code/data/cooking_data`、`cooking-process/data/cooking_data`、`cooking-process/data/raw/recipe_raw.json`：210 道原始菜谱的不同历史版本。
- `20260707-cooking-v3/Auto_Recipe/data/graph_data/json`、`data/output`、`菜谱执行函数整理`：final_json 及集合成员、前端导入文件。
- `Auto_Recipe/data/intermediate`、`review`、`standard_process`、`device_execution`、`process_files`：阶段产物、人工审核、工艺及设备参考。
- `cooking-process/data/dag_data`：210 份 raw_dag_v1，原文件字节完整归档。原节点身份、关系、角色及时间信息全部保留在原文件中。
- `CulinaryMaster/src/mock/pipeline`：仅作为历史参考副本保存，不用它替换正式 final_json。

每个原始文件以 Base64 保存完整字节，附源相对路径、SHA-256、字节数、原 Recipe ID、类别及设备信息。集合文件的成员另有原始 index。内容有差异的副本不会覆盖；`source_variant` 生成独立 Asset ID，Recipe ID 保持原值。

Review Queue 在当前工程是构造审核记录的函数，没有独立持久队列表。本次将其已有兼容字段和原始文件保存在同一 Registry 的 Legacy 资产中，没有重建队列表或改变人工结论。

本项目已有 Golden 基线未复制、未修改。对当前有效工艺作语义对照，其中 46 份与已有 Golden Process 一致；另一份为当前已有冬笋工艺。构建使用现有 `to_canonical()`、`build_process(use_llm=False)`、`GraphProjector` 和设备 Adapter。

## 图谱实际范围

47 道当前有效菜谱的投影合计 2510 个节点记录、2991 条关系。按 `(label, key)` 合并共享定义后为 **1469 个节点、2991 条关系**：Recipe 47、Hyperedge 249、Ingredient 199、Action 69、State 783、StandardFunction 122。

Tool 为 0：这些 Canonical/Process 没有明确的工具声明，未凭空添加工具。工具查询 API 正常可用，对未声明的工具返回空结果。旧 raw DAG 中的工具仍保留在 Legacy Graph 原文件中，不冒充新版投影中的工具。

新版投影保留具体 abstract/step 归属，依赖必须满足当前校验。没有补充缺失依赖，没有把跨抽象依赖或旧 Seq 边改成有效 DEPENDS_ON。

本次新建投影的 Neo4j 状态全部是 `pending`；未同步旧 Neo4j。原项目目录预检未找到可用 Neo4j dump/backup/export，未尝试连接数据库。

## 冲突、跳过与未解决项

1. `dish_冬笋炒肉丝`：当前工程已有有效主资产，迁移 recipe 包含的来源层与当前包不同。历史 recipe 以 source_variant 另存，复用内容相同的现有 Process，不改当前 recipe、Process、图谱或设备文件。其主资产仍可查询和复用。
2. 两份旧标准工艺 `dish_酸辣土豆丝_standard.json`、`dish_青椒肉丝_standard.json` 均只作 Legacy 参考。独立 V1.2 结构检查能通过，但前者对应源菜谱有自环，后者缺少可确认的同 ID final_json，不能直接提升为当前有效工艺。
3. 两份函数图缺少 Recipe ID，保留为未关联 Legacy artifact，未根据菜名编造 ID。
4. 原始训练语料 `recipe_corpus_finetune.json` 为 1,479,764 行 JSONL、1,915,932,597 字节。记录均无 Recipe ID，未导入为菜谱；路径、SHA-256、数量保留在 manifest。没有给这些记录编造身份。
5. 6 道自环菜谱仍待人工处理，依赖没有被删改：`dish_宫保鸡丁`、`dish_番茄炒鸡蛋`、`dish_联调验证鸡肉土豆炖菜20261028B`、`dish_西红柿炒鸡蛋`、`dish_酸辣土豆丝`、`dish_青椒炒肉丝`。

53 道转换判定为 47 成功、6 Pending；当前主资产新增成功 46、保护性跳过冲突主资产 1。没有未捕获的迁移失败。其他归档数量包含历史副本，不解释为新增菜谱数量。

完整成功菜谱 ID 清单位于 `V2-10_GRAPH_SUMMARY.json` 的 `active_recipe_ids`；本轮新增成功 ID 位于 manifest 的 `active_recipe_ids`。两者相差已经存在且被保护的冬笋菜谱。

## 验证与恢复

- 实际迁移前备份：`var/backups/v2-10-20261216-190408-416275`，SQLite 在线备份和完整 assets 目录均已保存。
- 全部 Legacy 原始文件逐一解码并比对源 SHA-256 通过。
- 47 道有效菜谱 Canonical、Process、当前投影读取通过；6 道 Pending 没有 Process。
- FastAPI TestClient 验证列表、四层、Process、版本、图谱、按食材查询和 Legacy Graph 下载通过，不占用服务端口。
- Agent 使用无模型网关占位对象验证 `get_process`、`query_graph`、`build_execution`，有效资产返回 HIT，未新增 revision。
- 重复执行后 assets=1617、revisions=1617、graph_projections=48、edges=140 均不变；复用 1257 个归档、265 个 recipe、47 个 process、46 个本轮图谱、45 个本轮设备资产。原先 5 个资产的 revision 元信息及 Blob 字节全部未变。
- 前端生产构建通过。前端沿用当前工作区中文布局，补充 Raw 展示回退、历史状态及版本下载。没有宣称完成真实浏览器点击验收。
- 当前虚拟环境没有 pytest；未安装依赖或运行全套历史测试。业务检查记录见 `V2-10_BUSINESS_CHECK.json`、`V2-10_IDEMPOTENCY.json`。

迁移工具按资产提交，失败时可能留下已完成的部分资产；异常路径会写失败 manifest，备份始终保留。修复后可重复执行复用已完成条目，无须回滚有效数据。

复现命令：`.\.venv\Scripts\python.exe scripts/migrate_legacy.py --source D:/work/cooking-code`。
原始运行 manifest 位于 `var/migration/v2-10-first-manifest.json`，重复执行记录位于 `var/migration/v2-10-repeat-manifest.json`。运行资产与备份按现有忽略规则不提交 Git。

## 提交与工作区

实现提交 SHA：`14dcd3d532f8ebe2077322f897e90fd899f8819e`。本报告与证据随后单独提交，最终交付 SHA 以会话汇报和 Git 日志为准。

迁移核心代码与审计文件已提交。前端展示补充留在原有中文界面的未提交文件中，未将此前界面工作混入迁移核心提交。本轮保留此前未提交的中文界面、README、API 适配、模型与图谱配置修改以及 `secrets.toml.example` 删除。用户配置、密钥、运行时资产和备份不进入 Git。未进入 V2-11。
