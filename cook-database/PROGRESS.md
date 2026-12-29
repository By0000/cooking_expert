# CKBMS 独立前端交付进度

## 联合重构更新（2026-12-24）

- 新增 `backend/main.py` 独立 FastAPI 管理后端，默认 8004；管理端不再依赖专家 8003。
- Vite proxy、`.env.example`、`start.bat` 和健康检查默认连接 8004。
- 两个后端均可通过 `COOKING_DATA_ROOT` 指向同一隔离注册表；已验证 8004 保存后 8003 读取同一菜谱 ID。
- 共享层实现见根目录 `docs/SHARED-DATA-CORE.md`；隔离迁移见 `docs/MIGRATION-VERIFICATION.md`。

更新日期：2026-12-24。

## 已完成

- 在检查空目录后创建 `D:\work\cook-database`，所有本轮前端、配置、脚本、测试和文档均在此目录。
- 独立 package.json / package-lock.json / React 入口 / Vite 配置 / CSS / Ant Design 布局 / 七个菜单。
- 原 `cook-code-v2` 前端及后端代码未作本轮修改，原 `/#kb` 保留。本项目不嵌入、不跳转、不引用原前端源码或 node_modules。
- Vite 独占 127.0.0.1:5174，`/api` 代理到环境变量指定的既有后端，默认 8003。
- 四层真实列表、搜索、元数据分类标签过滤、设备过滤、分页、独立资产详情、JSON、历史比较、来源关联。
- 原文 TXT/Markdown/JSON 导入/新增和原文编辑走原异步 jobs；任务轮询、失败草稿保留、版本冲突反馈。
- 精细化表单编辑食材、用量、单位、步骤，保留合法 0/null，仅提交允许字段，使用原来源可编辑标志。
- 标准工艺 SVG 函数树、明确包含与可解析依赖边、节点属性编辑，保存使用返回新 key 重读。
- BTBU 调用序列、Midea 工作流、OpenFire 工作流/条件/设备绑定 SVG；Midea instruction 可编辑；BTBU/OpenFire 未验证字段只读。
- 缩放、拖拽平移、复位、全屏、键盘选择节点；独立详情按约 70/30 划分图谱与属性。
- 四层归档/恢复与整菜删除范围确认、依赖查询、历史版本查看与字段差异。
- 已保存旧图资产和具有节点关系的语义资产可视化，不调用自动生成图谱的路由。
- Windows 一键 `start.bat`、独立依赖检查、后端健康检查、完整启动和接口说明。

## 实际验证

1. `npm install`：安装本项目自己的依赖；package-lock 已生成。
2. `npm run build`：成功。产物 dist；当前仍有单一 JS chunk 超过 Vite 500 kB 提示，不影响构建或运行。
3. `npm test`：8 项通过，覆盖图谱适配、零值、大小/格式校验、独立性/无执行通道。
4. `npm run test:e2e`：15 项通过。测试端口 15174 / 18003，使用原 FastAPI app 和真实仓库服务，但数据库/资产均为新临时目录。编译阶段固定离线结果，无付费模型、设备指令、运行库写入。
5. `node scripts/verify-shared-data.mjs`：全部四层代理与直连响应一致，原 `/api/assets` 对应 asset_id 和 revision 一致。
6. `node scripts/verify-live-ui.mjs`：正式新前端 5174 只读浏览真实数据，无页面 JS 错误、无写请求；总览原始264、精细化10、标准49、设备55，标准图实际15个节点。
7. 验证时 5173 无监听，仅既有8003和新5174监听。新前端可独立读取原业务数据。

证据：`docs/test-results-browser.json`、`docs/shared-data-verification.json`、`docs/live-ui-verification.json`、`docs/screenshots/`。

## 尚未完成（依赖既有后端能力）

- BTBU 参数级校验、审计失效/派生文件一致性尚未提供，编辑禁用；OpenFire 独立合法参数保存契约未核实，编辑禁用。两者已有真实图形展示。
- V2 投影仅有登记而无严格只读内容路由时不显示伪造子图。原 GET /graph 会生成缺失投影，因此未调用。
- 最近人工修改、全库历史/图谱/归档总数、完整归档历史/时间/原因缺 API，显示暂不可用。
- 原后端写入原子并发、人工版本再生成保护、归档跨旧入口一致性、精细化来源修订映射仍存在缺口，未以单元测试或前端按钮替代这些后端约束。

完整问题与建议见 `docs/BACKEND-GAPS.md`。这些项目如实列为部分完成或受后端限制，不宣称四类全部字段编辑已经实现。
