# 烹饪知识库管理系统｜详细设计与开发任务书 V2

依据《烹饪专家系统现有架构与数据结构分析》2026-12-23 快照。下文“现有”指报告记载，未独立核验仓库或运行库。“建议”及 /api/kb 路由均为待实现设计。配套 cooking-kb.html 只用于交互评审。

## 1. 交付边界

在现有 React + Vite 前端添加“知识库管理”入口，沿用 FastAPI、SQLite 注册表和版本化 JSON。保留专家系统的生成、审核与执行准备页面。管理端不创建执行任务、不下发设备指令。四类业务记录各有独立检索入口，也可从同一道菜横向切换。Canonical 作为只读来源详情，图谱作为关联查询入口。

| 页面 | 一行代表什么 | 查询和编辑 | 删除 |
|---|---|---|---|
| 原始菜谱 | recipe_id 对应当前 recipe.raw | 可新增，按名称、标签、分类、编号检索，编辑原文 | 沿用整道菜软删除与恢复，弹窗明示范围 |
| 精细化菜谱 | 当前 recipe.refined，另列快照历史 | 只改 name、ingredients、steps，按后端可编辑标志与 refine provenance 决定能否提交 | 独立归档该精细化版本 |
| 标准工艺 | process 资产及其当前修订 | 按菜名、函数、版本、状态检索，节点表单修改 | 归档选中修订 |
| 设备工艺 | 设备执行 artifact，按菜谱和设备区分 | 设备、版本、告警、来源状态筛选，按设备定义编辑 | 归档选定设备修订，不影响其他设备 |
| 图谱与同步 | 旧图、V2 投影、Neo4j 同步信息 | 本地子图、来源、反查、同步状态只读 | 不随普通删除清除共享图实体 |

三类生成结果均无手动新建或导入入口。编辑只接受已有记录，后端不得通过更新接口隐式创建缺失对象。原始菜谱删除按现有整菜语义执行；如果业务只要求移除 raw 文本，需要另定原文归档范围。

## 2. 查询模型与样本核对

报告 §2、§3、§4。注册表 assets 定位身份，revisions 定位版本与 blob_path。内容由仓库读取，不把文件路径交给客户端。列表分页先查注册表，详情才读取 JSON。按函数名检索可在保存后维护可重建的函数索引，首批导入按修订回填。

- 快照有 268 个 recipe、49 个 process 和 1188 个 artifact。artifact 包含旧图与历史来源，按设备、schema 和类别筛选，不能把 1188 当作设备文件数。精细化快照表 8 行也不能当作全部有 refined 的菜谱数。
- 菜谱详情以选中 recipe 修订内的 raw、refined、canonical 为同版视图。独立 refined_recipes 按来源与修订显示，来源不明时单列，禁止把最新快照拼进历史菜谱。冬笋炒肉丝缺 raw/refined 时仍能查看工艺。
- 当前版本沿用仓库有效修订选择逻辑；历史沿 edges 精确定位。酸辣土豆肉丝的 process r1 历史边指到 BTBU机械臂 r1，当前有效为 BTBU机械臂 r2，美的微蒸烤一体机 为 r1。在界面分列“生成时引用”和“当前有效”。追溯 r2 的来源需查 provenance.inputs，无法核实就标为未知。
- 用 asset_id + revision 标识工艺版本，避免单用菜名、文件名或数组序号。legacy 默认只读，缺少有效修订时不自动回退历史版。缺失、历史、已归档、来源过期、同步失败分别显示。

## 3. 页面与图谱实现

列表上方为分类、搜索及状态筛选，表格列为菜名、编号、设备或类型、修订、来源状态、操作。详情提供“图形 / 字段 / 原始 JSON / 修订历史”，原始 JSON 首版只读。选中节点后右侧显示字段、单位、原值和修改值，保存前显示差异及下游影响。

| 视图 | 输入 | 复用和新增 |
|---|---|---|
| 旧版 L0–L4 | structured_graph | 保留 render_layered_svg、GraphViewer 的缩放、平移和下载，只读兼容 |
| V2 语义图 | canonical + process 经 GraphProjector 投影 | 复用 frontend/src/graph.jsx 的 LayerGraph，保留节点详情、关系与来源；对数据请求和展示拆分 |
| 标准工艺函数图 | V1.2 root_function.children | 参考 frontend/src/process.jsx 中 StepLayers，新增树形 SVG，按 function_id 选中。实线表示包含，虚线显示已解析的 depends_on；不能用父子层级推断执行顺序 |
| BTBU机械臂 | payload.execution.calls | 复用 ProcessFileViewer，新增顺序视图。注释作为分组信息，识别的调用才画执行节点；用修订、原数组下标和原文校验定位。只解析允许的指令语法，禁止执行字符串，未知格式只读 |
| 美的微蒸烤一体机 | payload.cooking_workflow | 复用 MideaWorkflowViewer，以 step_id 定位，用 source_function_id 回到标准函数。人工确认、前置条件和 warnings 单独展示 |
| 家庭明火炒菜机 | 实际工作流及条件绑定 | 先复用 OpenFireWorkflowViewer，获取真实完整样本后按绑定与分支建图，未识别结构保留只读。补齐可编辑字段、校验与回写测试后方可验收此设备 |

样本中的 L2 阶段可演示改 params.description。设备的可编辑范围须由现有适配器与校验器确认。禁止从 SVG 文本反推 JSON；不能唯一映射的语义节点只提供来源跳转。编辑工艺实例不修改共用函数定义。

## 4. API 接入顺序

### 直接沿用的接口（报告 §6）

| 操作 | 接口 |
|---|---|
| 菜谱列表、详情、创建 | GET /api/recipes，GET /api/recipes/{id}，POST /api/recipes |
| 编辑原文与精细化内容 | POST /api/recipes/{id}/raw 或 /refined，收到 202 后跟踪 GET /api/jobs/{job_id} 或 /events，成功才刷新 |
| 分类标签、删除与恢复 | PATCH /api/recipes/{id} 仅改元数据，POST /api/recipes/{id}/soft-delete 或 /restore |
| 读取快照、工艺、修订清单 | GET /api/recipes/{id}/refined、/process、/assets |
| 精确读取历史版本 | GET /api/assets/{kind}/{asset_id}?revision=N |
| 本地语义反查 | GET /api/graph/find，按 label 与 name 检索 |

上传在客户端读取内容，TXT、Markdown、JSON 对应 text、markdown、structured_json。按 UTF-8 字节数检查 2 MiB 上限，服务端重复校验。拒绝任意服务器路径。重名冲突 409 时保留草稿。内存任务丢失时先重查修订，避免重复提交。POST /process 和 /execution 是生成入口，不能当作人工保存接口。

### 新增接口建议

| 方法与路径 | 用途 |
|---|---|
| GET /api/kb/records | 按 layer、q、device_id、state、page、page_size 聚合列表，返回 total、items、可用操作 |
| GET /api/kb/records/{key}/impact | 精确列出引用、活动任务、已归档情况与影响范围 |
| PATCH /api/kb/records/{key} | 只处理已有 process 或设备修订的字段变更，服务端解析 key |
| DELETE /api/kb/records/{key}?base_revision=N | 对精细化、标准或设备版本执行逻辑删除，成功后不返回文件内容 |
| POST /api/kb/records/{key}/restore | 恢复归档，不把旧修订提升为当前 |
| GET /api/kb/graphs/{recipe_id} | 只读取本地已有投影、来源版本、过期与导入状态，缺失时返回 missing |

key 为服务端生成的记录标识，对应层、资产和修订。建议的 PATCH 请求示例：

```json
{
  "base_revision": 1,
  "selector": {"function_id": "F_dish_酸辣土豆肉丝_P1"},
  "changes": {"description": "切丝、浸泡并沥水"},
  "reason": "补充备菜说明"
}
```

后端把 description 映射到命中阶段的 params.description。缺失返回 404，修订或活动引用冲突返回 409，非法字段或校验失败返回 422。返回实际提交的版本、新旧差异和待复核对象。禁止任意 JSON 路径写入。

## 5. 写入、删除与一致性

1. 在 src/apps/api/main.py 增加薄路由，业务逻辑放在管理服务。进入 SQLiteAssetRepository.atomic() 后重读当前修订和归档状态，比较 base_revision。确认节点唯一、字段允许后，在原文档副本上更新，保留未知字段。
2. 标准工艺调用 validate_standard_process 并核查引用、依赖及顺序。设备文件走对应设备校验；派生脚本、审核结论与参数不一致时拒绝直接生效，保留待审稿。历史审核不能自动沿用。生产环境先补鉴权、角色、来源限制与操作审计。
3. 通过仓库追加修订，写明人工来源、基线、上游及变更原因。人工版本与自动生成的 gen_key 分开，不能覆盖原缓存。检查编译与 ensure_process 的复用路径，重新生成遇到人工版本时保留两版，经比较确认后切换。事务失败沿用保存点及临时文件清理机制。
4. 标准工艺改变后按来源检查所有设备版本和语义投影；设备单独变更不改标准工艺、其他设备或 V2 投影。原文修改由现有编译链处理，按实际返回的来源与版本判断过期，不能假定所有层都加一。
5. 建议新增 kb_archive(layer, asset_id, revision, deleted_at, actor, reason)，前三列联合主键。精细化以 recipe 修订的 refined 层为目标，关联快照需同步过滤。若新 recipe 修订复用了同一精细化内容，按来源记录继承归档，避免内容意外重现。新增 kb_events 追加记录删除、恢复、编辑及前后修订。
6. 活动任务引用时阻止归档。历史引用保留并标注；普通列表、生成缓存命中、任务创建、下载与相关专家系统入口统一检查归档。归档只隐藏和停用目标，禁止自动选中更早版本。完全删除 JSON 与 Neo4j 共享节点不属于首版。

## 6. 图谱状态与验收

报告 §4.4、§6.1、§8 表明 GET /graph 缺投影时可能产生写入，/graph/layered 也可能生成内容。严格只读浏览应通过不触发生成的查询服务。旧图与 V2 投影分别显示。Neo4j 的 pending、imported、failed 与投影 stale 分栏；报告 49 条 pending、0 条 imported 只说明本地登记情况。未连接实例时显示“实例未核验”。若需直接浏览 Neo4j，另加服务端只读查询、限定菜谱命名空间并显示数据来源。同步由运维显式触发，普通保存不承诺实时同步。

| 迭代 | 完成标准 |
|---|---|
| A 只读接入 | 在测试库副本接入四类列表。酸辣土豆肉丝可区分 BTBU机械臂 r1/r2；腐竹炒肉片仅旧图时仍能打开；冬笋炒肉丝缺原文时不隐藏工艺。查前查后注册表和资产文件无新增 |
| B 菜谱维护 | 测试 TXT、Markdown、JSON、超限、重名、异步失败、缺 refine 来源及删除恢复。其他三类没有人工创建入口，绕过前端也不能创建 |
| C 工艺编辑 | 标准节点改后重载核对 JSON；两窗口同时保存第二次返回冲突；BTBU机械臂 修改不改变 美的微蒸烤一体机；测试 家庭明火炒菜机 分支、未知调用只读、失败回滚与重新生成保护 |
| D 归档与图谱 | 检查活动任务阻止删除、历史引用可追溯、恢复不顶替新版本、Neo4j 不可用仍可查本地、管理操作不新增 execution_tasks 或触发下发 |

## 7. 可交给 Work Buddy 的首轮开发任务

在 cook-code-v2 当前项目中先核对仓库约定与上述报告差异。使用测试库副本，第一轮实现迭代 A。沿用 React、Vite 与 FastAPI，新增知识库管理入口、四类列表、修订详情和图谱状态。复用现有查看器，避免调用会自动生成内容的查询。将报告第 3 节的样本情况写入测试，禁止硬编码样本 ID 作为业务判断。返回变更文件、实际接口、测试结果和仍未验证的字段。后续按 B、C、D 逐步接入写操作。
