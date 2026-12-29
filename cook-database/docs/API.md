# CKBMS HTTP 接口接入说明

正式浏览器仅调用同源 `/api`，Vite 使用 `CKBMS_BACKEND_URL` 代理到原 FastAPI（默认 8003）。没有本项目业务后端。

## 知识库

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/api/kb/records?layer=&q=&device_id=&recipe_id=&state=&page=&page_size=` | 四层当前记录；layer 为 raw/refined/process/device，state 为 current/archived/all |
| GET | `/api/kb/records/{key}` | summary、payload、sources、history、归档状态；key 是后端提供的不透明标识 |
| GET | `/api/kb/records/{key}/impact` | 引用、活动任务、是否允许归档 |
| PATCH | `/api/kb/records/{key}` | 标准或设备工艺修改，base_revision/selector/changes/reason |
| DELETE | `/api/kb/records/{key}?base_revision=N&reason=` | 精细化、标准工艺、单设备修订独立归档 |
| POST | `/api/kb/records/{key}/restore` | 恢复标记，不提升旧版 |
| GET | `/api/kb/graphs/{recipe_id}` | 已保存图谱/投影和同步登记，仅查状态 |

每个路径段单独 encodeURIComponent。列表返回的 key 不由菜名猜测；PATCH 返回的新 key 原样用于下一次详情读取，不递增旧 key。

标准工艺当前只提交 L2 阶段 `params.description`：

```json
{"base_revision":1,"selector":{"function_id":"F_dish_example_P1"},"changes":{"description":"备菜说明"},"reason":"人工修订"}
```

美的微蒸烤一体机 当前只提交操作说明：

```json
{"base_revision":1,"selector":{"index":0},"changes":{"value":{"instruction":"操作说明"}},"reason":"人工修订"}
```

BTBU机械臂/家庭明火炒菜机 参数编辑禁用，原因见 BACKEND-GAPS.md；浏览不执行调用字符串。

## 菜谱与任务

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/api/recipes?q=&category=&tag=&include_deleted=true` | 元数据、分类标签、过滤；与 KB 记录按 recipe_id 联合过滤后分页 |
| GET | `/api/recipes/{id}` | 同菜各层、来源可编辑标志、整菜删除状态 |
| POST | `/api/jobs` | 新增原始菜谱异步入口，返回 202/job_id；不用生成工艺端点模拟人工保存 |
| POST | `/api/recipes/{id}/raw` | 原文编辑异步入口 |
| POST | `/api/recipes/{id}/refined` | 只提交 refined.name/ingredients/steps，后端检查来源 |
| GET | `/api/jobs/{job_id}` | 轮询 queued/running/complete/failed；complete 结果还要检查业务状态 |
| POST | `/api/recipes/{id}/soft-delete` | 整菜软删除，body.reason；前端明确范围 |
| POST | `/api/recipes/{id}/restore` | 整菜恢复 |
| GET | `/api/recipes/{id}/assets` | 历史工艺与图谱资产清单 |
| GET | `/api/assets/{kind}/{asset_id}?revision=N` | 精确读取不可变版本；用于历史比较/已保存图谱 |
| GET | `/api/health` | 本地后端状态 |

`POST /api/recipes` 是现有同步创建接口；新前端选择等价的原有 `/api/jobs` 异步入口处理较长编译，统一轮询反馈，不新建编译器。传入 raw_content、input_type（text/markdown/structured_json）、source_name。文件仅在浏览器读取为内容，不上传服务器路径。

## 图谱读取策略

旧图/已保存语义资产由 assets 清单精确定位，GET asset 读取后用本地显示适配器生成 SVG。此适配不写入业务 JSON、不冒充 V2 投影。`/api/kb/graphs` 只有登记状态，没有内容。为避免查询生成，本前端不调用 `/api/recipes/{id}/graph`、`/graph/project` 或 `/graph/generate`。V2 仅有登记但没有可读取资产时显示明确限制，等待严格只读内容 API。

## 错误与刷新

- 网络/服务离线：显示连接错误和重试。
- 404：来源/版本/任务不存在；任务丢失时先重新读取修订再决定是否重提。
- 409：版本、重复菜谱或活动依赖冲突；保留草稿。
- 422：字段/输入校验失败；保留草稿。
- 202：锁定重复提交，轮询成功后重读；失败/待审不报保存成功。
- 原始菜谱、精细化共享 recipe 修订；并发的最终保护仍需原后端补齐。
