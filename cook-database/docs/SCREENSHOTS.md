# 页面截图

以下截图由 Playwright 操作本项目 React 页面后真实截取，没有使用参考原型或绘图占位。

| 文件 | 内容 | 数据来源 |
|---|---|---|
| `screenshots/01-dashboard.png` | 独立数据总览 | 新建临时 SQLite / JSON 测试资产 |
| `screenshots/02-raw-recipes.png` | 原始菜谱分页列表 | 同上 |
| `screenshots/03-refined-editor.png` | 原文对照、食材用量、步骤编辑 | 同上 |
| `screenshots/04-standard-node-editor.png` | 标准函数 SVG 和阶段描述编辑器 | 同上 |
| `screenshots/05-device-node-editor.png` | Midea SVG 和操作说明编辑器 | 同上 |
| `screenshots/06-btbu_robot-graph.png` | BTBU 调用流程和只读说明 | 同上 |
| `screenshots/06-openfire_household-graph.png` | OpenFire 工作流、条件和绑定 | 同上；由原 OpenFire 适配器构建并校验 |
| `screenshots/07-recycle-bin.png` | 归档后的回收站 | 同上 |
| `screenshots/08-knowledge-graph.png` | 已保存图谱资产节点关系 | 同上 |
| `screenshots/09-mobile.png` | 390px 移动布局与折叠菜单 | 同上 |
| `screenshots/10-live-dashboard-5174.png` | 正式新前端 5174 读取真实业务统计 | 原运行后端 8003；只读 |
| `screenshots/11-live-standard-graph.png` | 正式新前端读取真实标准工艺 | 原运行后端 8003；只读 |

正式只读检查脚本主动拦截任何非 GET `/api` 请求，结果记在 `live-ui-verification.json`；本次写请求为 0，页面错误为 0。所有修改、导入、删除、恢复截图都来自测试端口 15174 对接的隔离后端 18003。
