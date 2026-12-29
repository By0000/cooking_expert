# V2-15 执行文件库交付报告

2026-12-17，基于 1091c96。仅修改前端与本文档，未提交 Git。

## 改动与边界

- frontend/src/main.jsx 增加 #execution-files，管理菜单依次为菜谱库、视频库、工艺文件库、执行文件库、设备库。设备缺少有效资产的提示改指执行文件库。
- frontend/src/legacy-pages.jsx 保留 ProcessLibrary，新增 ExecutionFileLibrary。共用四并发 GET、取消请求、失败计数、搜索和状态筛选。标准工艺只使用 StepLayers，执行文件详情兼容 payload 与 payload.payload，复用 DeviceProcessViewer 和警告清单。无法识别时保留原文。
- frontend/check-interface.mjs 增加路由、菜单顺序和组件中文 SSR 检查。设置 COOKING_CHECK_LIBRARIES=1 可逐条核对真实资产及详情。
- docs/audit/V2-15_EXECUTION_FILE_LIBRARY_DELIVERY.md 记录验收。
- git status --short -- frontend src 仅列上述三个前端文件。未改后端、依赖、配置、53 道范围、旧仓库及运行数据。未引入本地持久化、模拟数据、设备派发或生成请求。

## 只读验收

8003 探测超时，未重启。通过 SQLite 只读备份和资产复制创建 .tmp/library15，临时 API 指向该副本，验收结束关闭。用 COOKING_CHECK_API=http://127.0.0.1:18815 和 COOKING_CHECK_LIBRARIES=1 运行 node frontend/check-interface.mjs。

|53 道目录的 GET /api/recipes/{id}/assets | 实测 |
|---|---:|
|标准工艺版本 / 有效菜谱数|47 / 47|
|有效机械臂 / 有效微蒸烤|29 / 20|
|历史机械臂归档|30|
|执行文件合计|79|
|两库合计 / 交集|126 / 0|

工艺库仅接受 kind=process。执行库仅接受 kind=artifact 且 natural_keys.device_id 非空或 category=execution（后两个条件满足其一）。对每个版本独立断言两条规则，目标集合无遗漏、无重复归属。执行文件与基线一致。单独查询 dish_冬笋炒肉丝 的 assets 仅得到 [(1, valid)]，因此标准工艺比文档的 48 条少一条。未补造第二版。

79 份详情均通过真实接口读取并进行 SSR。有效文件核对机械臂调用、美的工作流及有警告时的人工核对区。历史归档显示未重新生成提示，不渲染设备查看器。atob 转 Uint8Array 后用 TextDecoder 严格解码 UTF-8，JSON 可解析时格式化，否则保留文本，异常时显示信封。下载原件直接使用原始字节，优先取 source.path 末段。30/30 份与 Node Buffer 独立解码结果逐字节一致。黑木耳炒山药样例 123053 字节，meta.title 中文正常。

## 检查结果

- npm --prefix frontend run build 通过，built in 167ms。
- node frontend/check-interface.mjs 通过，两库路由及列表入口通过。API smoke PASS: 264 recipes; graph 68 nodes / 88 relationships; both device assets readable。264 为接口全量，文件库检查使用其中 53 道。
- git diff --check -- frontend 通过。
- py .tmp/hash13.py 前后均为以下结果。资产摘要对全部文件的相对路径、内容 SHA-256 和纳秒修改时间组成的排序 JSON 计算 SHA-256。

|对象|前 SHA-256|后 SHA-256|
|---|---|---|
|var/graph-demo/registry.sqlite3|c9a80fd0b705f135aaa860f03107632c6670a0580fd8d1adb0b7b8132a9f7747|c9a80fd0b705f135aaa860f03107632c6670a0580fd8d1adb0b7b8132a9f7747|
|assets 1670 文件|fd8288855b9c7a5d4de2cdf8091f25625d7560f46b8e31eb83d3d47eeef59836|fd8288855b9c7a5d4de2cdf8091f25625d7560f46b8e31eb83d3d47eeef59836|

NOT VERIFIED：真实浏览器点击、视觉布局、下载落盘和后端 pytest 本轮未执行。
