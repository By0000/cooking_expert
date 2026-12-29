# 建议接口与持久化约定

## 1. 复用优先

现有接口详见 reference/cooking-kb-design.md 第 4 节，实际模型先查项目源码。已有 GET /api/recipes、详情、/assets、/refined、指定资产版本读取等能力在确认只读后复用。POST /api/recipes 仅供原始菜谱创建；修改原文与精细化使用现有 /raw、/refined。保留原有专家系统内部生成流程，管理页不开放生成结果的手动新增。

以下 /api/kb 是建议新增契约。若仓库已有等价能力可复用并记录路径映射。所有标识按 URL 路径段安全编码，不能用路径直接打开任意文件。

| 方法 | 路径 | 请求和结果 |
|---|---|---|
| GET | /api/kb/records | layer=raw/refined/process/device，q、recipe_id、device_id、state、page、page_size。默认只看当前；返回 items、total、page、page_size |
| GET | /api/kb/records/{key} | 返回 summary、payload、sources、history、editable_fields、warnings。每次切换明确版本 |
| GET | /api/kb/records/{key}/impact | 列出依赖、活动任务、归档范围、是否允许和原因 |
| PATCH | /api/kb/records/{key} | 已有标准或设备工艺参数变更；响应包含实际新版本、变化字段、受影响对象 |
| DELETE | /api/kb/records/{key}?base_revision=N | 仅对 refined、process、device 单层归档，不物理删文件 |
| POST | /api/kb/records/{key}/restore | 按归档身份恢复，返回恢复后的有效性与最新修订 |
| GET | /api/kb/graphs/{recipe_id} | 仅查已有旧图与 V2 来源、过期状态、本地导入登记，缺失不自动生成 |

key 是服务端生成的可逆校验或查表标识，唯一对应 layer、asset_id 和 revision；必须核实资产类型、设备归属及访问权限。不要把原始文件路径、连接信息、设备凭据或服务内部异常带进响应。

## 2. 列表摘要示例

以下示例为设计数据，不表示现场接口已返回该结构。示例中的历史边和当前修订采用报告样本。实际可操作性由后端判定。

```json
{
  "key": "example-btbu-r2",
  "layer": "device",
  "recipe_id": "dish_酸辣土豆肉丝",
  "asset_id": "artifact:dish_酸辣土豆肉丝:btbu_robot",
  "device_id": "btbu_robot",
  "revision": 2,
  "revision_status": "valid",
  "historical_edge_revision": 1,
  "freshness": "unknown",
  "archived": false,
  "actions": ["view", "history"]
}
```

分开表达 revision_status、freshness、archived、neo4j_import_status，不能用单个状态覆盖其他维度。当前修订按仓库语义选取，历史生成时引用按 edges 追溯；来源对比 provenance.inputs，缺少来源显示 unknown。不能只取最大 revision、历史边或菜名。artifact 要按设备和 schema 识别，排除 structured_graph。

## 3. 保存与冲突

```json
{
  "base_revision": 1,
  "selector": {"function_id": "F_dish_酸辣土豆肉丝_P1"},
  "changes": {"description": "切丝、浸泡并沥水"},
  "reason": "补充备菜操作说明"
}
```

- 标准工艺按 function_id 定位，服务端映射允许字段到 params。美的微蒸烤一体机 用 step_id；BTBU机械臂 使用原始数组索引和原调用内容比对，或使用服务端生成的稳定标识；家庭明火炒菜机 按实际 schema 选取唯一键。禁止任意 JSON 路径写入。
- 仅修改命中字段，保留未知字段、顺序、单位、条件和引用。值类型、取值范围、跨字段关系、来源及完整文档均需校验。安全相关警告和审核不可绕过。无法核实适配器校验、衍生文件一致性时禁用提交并显示原因。
- 在现有仓库事务内核对当前版本、关联源、归档状态与唯一节点；冲突返回 409 并提供最新版本，保留前端草稿。无变化不新增修订。不存在 404，禁止操作 403，非法参数 422。旧接口保持兼容并在前端归一化错误。
- 通过仓库追加修订，保留历史并登记来源与边。人工修改应有明确标记与独立生成键策略，不伪装成旧生成结果。更新依赖状态、写审计、处理临时文件和失败补偿。复用现有保存点与清理约定；不能把 SQLite 回滚视作文件自动还原。
- 同一工艺基线被两人保存时只能有一份成功；原文和精细化共享 recipe 修订，异步编译完成前复查基线。若已有人工版本，重新生成前展示差异或保留候选，禁止静默覆盖。

## 4. 删除与图谱

原始菜谱入口沿用整菜软删除与恢复，确认框明确关联项一起隐藏。单层删除为业务归档，不能用 legacy 冒充删除。建议新增独立归档记录，按层、资产和版本唯一定位，记录操作者、原因和时间。精细化归档同时处理 recipe.refined 与对应快照的展示，防止从快照或同源复用路径自动复现；不改写历史 recipe 文件。新版本与已归档来源的关系应可追溯。整菜已删除时不得通过恢复子层绕过。

本地 V2 语义投影来自 canonical + process。GET /graph 和 /graph/layered 可能触发生成，管理页严格只读查询应绕开该副作用。缺失、过期、pending/imported/failed 与实例实时可达性分别显示。未查验 Neo4j 时不得显示“在线”或推断为空。若已有实例查询需求，使用配置的只读服务、按菜谱范围查询，缺配置时继续展示本地数据。没有同步配置时不得声称已同步。
