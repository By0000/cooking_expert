# V2-21 明火展示与历史菜谱工艺修复

日期：2026-12-18。HEAD：`1091c969e5bc7dc20373fd831ea499123c6be8d9`。未提交 Git，未操作 8003 生命周期。

## 1. 交付状态

- PASS：明火独立分派，工艺查询下拉只显示设备名称；结果标题为菜名 · vN，汇总不追加设备类型。
- PASS：用户工作区仅列未删除的 valid 菜谱，包含新上传的腐竹炒肉片；管理库包含 53 道目录和新增 valid 菜谱，保留目录内 6 道 legacy 的管理入口及新增菜谱回收站入口。复刻页仍保持 catalogRecipes 的 53 道契约。
- PASS：旧状态选择 legacy 时显示历史待核验说明，不再统一拼接“生成工艺失败”。
- PASS：StandardProcessError 正确导入；非法响应/传输异常的重试耗尽返回真实异常类型，合法响应保留 llm 模式。
- BLOCKED：六道真实重编译隔离预检在第一道模型连接失败，未写生产，未用 deterministic_fallback 结果替代通过。

## 2. 根因与实现

工艺查询原先把非 btbu 的全部 adapter 归为 midea，并在选项、标题及汇总追加类型。现按 btbu→robot、midea→midea、openfire→openfire 精确映射；未知 adapter 不猜测。新增可测试的 ProcessResultViewer 分派，明火使用 OpenFireWorkflowViewer 和警告清单，保留步骤、绑定、验证状态、未绑定资源与文件下载。

原先复刻目录过滤被复用于整个工作区，导致 6 道 legacy 可选而名单外新 valid 不可选。现独立提供 workspaceRecipes 与 managedRecipes：

- workspaceRecipes：asset_state=valid 且未删除。
- managedRecipes：53 道目录 + 新 valid；保留新增有效菜谱删除后的回收站管理入口，排除名单外 legacy。
- catalogRecipes / RECIPE_IDS：原样保持，只用于固定目录/复刻页等既有口径。

主页面读取完整 API 结果，再按用途分流；避免上传完成、列表刷新尚未返回时把新选中菜谱切回旧菜谱。刚读取的 valid 详情可暂时补入工作区选项，legacy 详情仍被过滤。工艺查询对 POST process 的 legacy 状态独立显示说明，真实错误仍进入原失败分支。

同时发现执行任务接口仍只允许固定 53 道，新上传菜谱即使可选也会创建任务 403。已最小扩展为：名单外持久化、未删除的 valid 主菜谱可建任务；不存在、legacy、已删除仍拒绝。没有改任务状态机、设备适配器、指令下发或标签规则。隔离测试走通新增腐竹炒肉片的 OpenFire 生成、核对、等待设备、取消流程。

标准工艺模块补充导入 StandardProcessError，保持其异常链、重试和确定性降级逻辑。没有修改腐竹炒肉片已有工艺及其原有 fallback metadata。

## 3. 修改文件

- `frontend/src/catalog.js`：新增两个用途独立的过滤器，保留 53 道契约。
- `frontend/src/main.jsx`：完整 API 数据源、工作区/目录分流、选择状态与刷新保护。
- `frontend/src/pipeline-pages.jsx`：设备映射、专用结果分派、无类型后缀展示、legacy 提示和有效选项。
- `frontend/src/execution.jsx`：只提供有效未删除菜谱选择，包含刚上传的 valid 详情。
- `frontend/src/recipes.jsx`：管理范围扩展至新增 valid 菜谱。
- `frontend/check-interface.mjs`：设备映射、明火查看器、后缀、有效选择器、新增菜谱管理、legacy 提示、53 道目录断言。
- `src/cooking/process/service.py`：仅修复缺失导入。
- `src/cooking/execution/tasks.py`：新增 valid 主菜谱的任务准入。
- `scripts/recompile_legacy_dishes.py`：增加真实隔离 `--preflight`；检查独立图谱文件；生产提升前检查 8003；全部预检通过后才备份；完善尝试/失败状态记录。
- `tests/unit/test_process_llm_fill.py`：异常类型、异常链、降级真实性、生产提升端口守卫测试。
- `tests/unit/test_execution_tasks.py`：新增 valid 菜谱的完整 OpenFire 任务流程及删除拦截。
- 本报告。

未改 scope_53、catalogRecipes、身份标签配置、设备适配器、schema、tag、执行文件 payload、V2-19 图谱存储及 V2-20 查重规则。frontend/dist 已重建，本地构建产物未加入 Git。

## 4. 六道真实隔离预检：BLOCKED

先完成工艺填充单测，再执行：

```powershell
py -3.12 scripts/recompile_legacy_dishes.py --preflight
```

该模式复制生产库和资产到隔离目录并真实调用配置模型，不提升生产数据。原默认 dry-run 仍只清点，不假称真实模型验证。

隔离证据：`.tmp/v2-14/20261217-192513-a2da6942/execution.json`；输出日志：`.tmp/v2-21/recompile-preflight.log`。

第一道宫保鸡丁发出 adapt 进度后，在标准化模型请求处连接失败。真实异常链：`ConnectError → ConnectError → ConnectionRefusedError`。没有到达标准工艺填充，不能声称真实 llm 生成已通过。全局状态 blocked，production_written=false，production_database_unchanged=true，production_assets_unchanged=true。

该次原始 execution.json 首项 status 仍为 not_attempted，是异常前脚本未及时更新的记录缺陷；实际尝试由 stage=adapt、进度日志和异常链证明。已修正脚本后续执行的 attempting/failed 标记，未为修正标记重复调用真实模型。其余五道确实未尝试。

| 菜谱 | 预检结果 | 生产前/后 recipe | process | 独立图谱 |
|---|---|---|---|---|
| 宫保鸡丁 | 模型连接失败，停止 | r1 legacy → r1 legacy | 无 → 无 | 无 → 无 |
| 番茄炒鸡蛋 | 未尝试 | r1 legacy → r1 legacy | 无 → 无 | 无 → 无 |
| 联调验证鸡肉土豆炖菜20261028B | 未尝试 | r1 legacy → r1 legacy | 无 → 无 | 无 → 无 |
| 西红柿炒鸡蛋 | 未尝试 | r1 legacy → r1 legacy | 无 → 无 | 无 → 无 |
| 酸辣土豆丝 | 未尝试 | r1 legacy → r1 legacy | 无 → 无 | 无 → 无 |
| 青椒炒肉丝 | 未尝试 | r1 legacy → r1 legacy | 无 → 无 | 无 → 无 |

未执行 --apply，未创建本轮生产重编译备份，没有计数增量。原有 legacy r1、数字别名、历史图谱和 refined 快照均保留。六道的真实 LLM metadata、重编译后 freshness=current 和三设备执行资产验证均 NOT VERIFIED。

后续只有六道隔离结果全部成功、严格图谱通过、process generation_mode=llm 且 provider/model 非空，才能进入生产提升。脚本生产提升前用 netstat 核实 8003；仍监听或无法核实则拒绝，负责人需先关闭服务。Codex 不结束或重启该服务。

## 5. 生产保护

开工前按最新实际情况记录，结束后 Registry 与全部 Blob SHA-256、mtime_ns 完全一致（共 1582 个文件）。28 份本轮未涉及的既有 Git diff 逐段保持一致。

| 项目 | 开工前 | 结束后 |
|---|---:|---:|
| assets | 1502 | 1502 |
| revisions | 1532 | 1532 |
| valid / legacy revisions | 197 / 1335 | 197 / 1335 |
| generations | 1323 | 1323 |
| edges | 149 | 149 |
| graph_projections | 49 | 49 |
| Blob 文件 | 1581 | 1581 |
| refined_recipes | 8 | 8 |

腐竹炒肉片已有 recipe/graph/process 未重新生成。保护证据：`.tmp/v2-21/production-before.json`、`.tmp/v2-21/production-before-files.json`、`.tmp/v2-21/protection-result.json`。

## 6. 验收

| 检查 | 结果 |
|---|---|
| 工艺错误修复初始定向测试 | PASS，6 passed |
| 工艺/执行任务/OpenFire 定向回归 | PASS，31 passed |
| 最终全量 pytest | PARTIAL，373 passed、7 项既有基线失败，无新增失败 |
| 前端构建 | PASS，最终 index-CxQ-ZWmo.js |
| check-interface + COOKING_CHECK_LIBRARIES=1 | PASS，使用 8021 隔离服务 |
| git diff --check | PASS |
| 真实浏览器点击 | NOT VERIFIED |
| 六道真实 LLM 重编译 | BLOCKED，第一道连接失败 |
| 真实设备联调/下发 | NOT VERIFIED，未执行 |

最终全量日志 `.tmp/v2-21/full-pytest-final.log`。既有 7 项失败仍是四项导入/边界检查、密钥模板缺失、冻结七表断言、运行依赖声明检查，未改这些断言。

隔离服务 `.tmp/v2-21/http-d65dd54a713049fcab4aa73e0bf012bc`，独立端口 8021，验收后已停止。记录 `.tmp/v2-21/frontend-summary.json`、`.tmp/v2-21/frontend-check.log`。

前端断言验证：workspace 只含未删除 valid，新增腐竹炒肉片进入三个流程选择器及管理库；legacy 不进入选项，旧状态提示准确；catalog/复刻仍 53；明火结果使用 openfire-workflow-list、有未绑定资源和下载按钮，不含微蒸烤误标；原 53 道文件库口径仍为工艺 47、图谱 47、执行文件 51（BTBU 29/Midea 20/OpenFire 2）。新增有效菜谱并未混入固定 53 道核对统计。

## 7. 剩余边界与负责人操作

1. 由负责人重启 8003 加载后端及当前前端；本轮未操作它。重启后的真实浏览器点击仍需验收。
2. 检查当前配置的模型服务连接/代理可达性后，再运行六道真实预检。本轮不能把标准工艺单测通过解释为模型连接恢复。
3. 新增菜谱已能进入工作区和执行任务；OpenFire 隔离流程已验证。BTBU 对固定 53 道之外的新菜谱仍受现有 identity_tags 标识映射约束，未配置编号时可能拒绝生成；本轮按禁止事项没有改标签配置或生成逻辑，也未假造编号。新菜谱的真实三设备通用性不标为已验证。

本轮按指令在预检失败后停止生产提升，不继续重编译其他五道，不提交 Git，不修改旧工程、用户配置或 .workbuddy。
