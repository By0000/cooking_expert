# 需要原后端补充的能力

本项目只实现独立前端，未修改 `cook-code-v2` 源码、迁移运行库或建立第二套业务后端。以下是阅读现有服务和接口后的明确缺口，不标为已完成。

| 能力 | 实际源码行为 | 建议原后端补充 |
|---|---|---|
| V2 投影内容 | GET `/api/recipes/{id}/graph` 捕获缺失后调用 `project_recipe` 写入 | GET `/api/kb/graphs/{id}/content` 精确来源修订只读读取，缺失返回 missing，不生成 |
| 全库统计 | records 仅当前修订分页；没有审计/总历史 API | GET `/api/kb/statistics`，各层当前/归档/历史、图谱种类分别计数 |
| 归档历史 | `list(state=archived)` 从当前资产摘要过滤；历史已归档版本可能不出现 | 独立 archive 分页 API，包含 layer/asset_id/revision、actor、reason、deleted_at |
| 审计列表 | `kb_events` 已建但无查询路由 | GET `/api/kb/events` 分页返回人工修改、删除、恢复和基线/结果修订 |
| BTBU机械臂 参数校验 | PATCH 只检查旧调用以 device. 开头，替换整条 value | 白名单 AST 解析、类型范围、旧值比对、单位/审核/派生文件一致性；不能执行字符串 |
| 家庭明火炒菜机 编辑 | 现有通用 workflow 分支未明确设备独立契约 | 唯一 step_id/条件绑定选择器、允许字段、schema 校验、审核失效与回写测试 |
| 美的微蒸烤一体机 编辑 | 现有流程分支支持 index+instruction；参数范围未开放 | 保留现阶段 instruction 白名单，新增参数需完整对应校验和审核机制 |
| 并发/失败回滚 | KB edit 读取版本后直接 put；没有包围检查和保存的 atomic，也未补偿 JSON 文件写失败 | BEGIN IMMEDIATE 内重读、冲突 409、保存点、文件补偿、审计同事务；无变化不追加版本 |
| raw/refined 并发 | 现有 RecipeInput 没有 base_revision | 请求携带共享 recipe 基线，编译完成持久化前二次检查；冲突保留草稿 |
| 生成保护 | `kb-manual` 单独 gen_key，但自动生成入口没有完整保护人工修订 | 保留人工版本，自动生成候选经确认后切换，不静默替代当前 |
| 归档一致性 | KB 列表过滤归档，旧下载/快照/任务/缓存路径并未全部检查 | 统一使用归档可用性判定，禁止历史自动回退；精细化同源快照与复用版本继承归档 |
| legacy/refined 来源 | 列表会以 recipe 修订关联独立快照，但快照修订与 recipe 修订不必等同 | 精确来源索引，禁止把最新独立快照拼入历史 recipe；未知来源只读 |
| 图谱状态 | KB graph status 内 Neo4j configured 是固定 false，尚未实时连接核验 | 返回配置状态和实例未核验分别表示，登记同步状态不能推断实例在线 |

前端当前措施：所有统计来自返回数据；不足显示暂不可用；默认仅编辑 valid 当前记录；使用 recipe.editable.refined 来源标志；工艺保存重读新 key；BTBU机械臂/家庭明火炒菜机 未校验编辑禁用；不使用会生成的 graph/project/execution 路由。后端本身仍应负责授权、校验、并发和归档完整性。
