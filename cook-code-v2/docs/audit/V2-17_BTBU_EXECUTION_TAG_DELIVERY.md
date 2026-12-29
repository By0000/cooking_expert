# V2-17 北工商机械臂执行文件标识交付

2026-12-18（上海）。已读取 20251010 多自由机械臂设备标识编码设计和 20261115 智能厨房标识解析编码设计（第1版）。采用后者工艺文件编码，设备 001、信息 002。按提示词确认的映射，宫保鸡丁 001、青椒炒肉丝 002、酸辣土豆丝 003，余下 50 道按 scope_53 顺序分配 004–053。同菜跨版本共用标识，仅写入新文件 payload 顶层。

## 实现

- config/identity_tags.json 保存全部 53 道，devices/identity.py 验证映射。devices/btbu.py 与 schemas.py 生成并校验 tag。未改白名单、拓扑或提前量。
- devices/service.py 对机械臂使用生成器 2.1、文件 1.1，缓存键包含 tag。美的保留 2.0、1.0。infra/registry/sqlite.py 支持同资产旧版本退位。批处理关闭新增关系边，保留来源元数据。
- scripts/regenerate_btbu_execution_tags.py 默认只读，显式 apply 前备份，批量事务失败时记录未提交文件。frontend/src/legacy-pages.jsx 仅展示有效执行文件，详情及下载保留标签。frontend/check-interface.mjs 逐道核验。
- tests/unit/test_identity_tags.py 覆盖映射、异常、格式、回滚、重复执行。test_device_execution_schema.py 核验版本和缓存，v214-device-differences.json 只增加 /tag。

## 运行库

py scripts/regenerate_btbu_execution_tags.py --dry-run 核对 29 道均有有效菜谱及工艺。副本演练通过后运行 --apply，再次只读检查全部 29 道 skip。备份目录 D:\work\cook-code-v2\var\graph-demo\backups\btbu-tag-regen-20261217T163129506634Z，内含 registry.sqlite3、manifest.json 和 after.json。备份 SHA-256 为 29e2b5bedd71d89aa404bd1f593a3e2996eff90c4b7f19661adb2dc9645603ae。前后完整性 ok，外键检查为空。原文件保留，资产、边和投影表逐行一致。30 条有效旧版退位为 legacy 且禁止缓存命中，29 个资产各新增一条有效版本。

- before {"database": "7cc15ae01c3f54ba666658007ffeca772c47e4e1f101131c77c12fec4fab27d2", "counts": {"assets": 1450, "revisions": 1451, "generations": 1242, "edges": 98, "graph_projections": 49}, "files": 1500, "digest": "6774177a647be23b473d3861d56b146391dad4e93f8c2c459cbccdf7b8d45ab8"}
- after {"database": "cbf7272ab9f1c19efe7aec1cfa3bf4577ccb5bf67ceca5bf2132005c13d5a33b", "counts": {"assets": 1450, "revisions": 1480, "generations": 1271, "edges": 98, "graph_projections": 49}, "files": 1529, "digest": "22c8bd6fa88b0edb8f5dfed4b11244f324dd881f0016c34fb6203c1fc3ba9001"}

## 逐道核对

旧迁移格式为平铺 calls，新格式分 execution 和 audit，按现行规则生成，行数含注释。黑木耳炒山药旧 r2 已是分层结构。以下按版本顺序列出行数。

|菜谱|标识|退位版本|新版本|旧→新行数|新审计|
|---|---|---|---|---|---|
|dish_冬笋炒肉丝|88.528.909/chufang.001.002.004|1|2|14 → 47|needs_human|
|dish_地三鲜|88.528.909/chufang.001.002.009|1|2|15 → 44|needs_human|
|dish_干煸豆角|88.528.909/chufang.001.002.011|1|2|19 → 59|needs_human|
|dish_干豆角炒腊肉|88.528.909/chufang.001.002.012|1|2|16 → 47|needs_human|
|dish_手撕包菜|88.528.909/chufang.001.002.014|1|2|8 → 31|needs_human|
|dish_泡椒猪皮|88.528.909/chufang.001.002.017|1|2|14 → 52|needs_human|
|dish_洋葱炒肉片|88.528.909/chufang.001.002.018|1|2|15 → 43|needs_human|
|dish_清炒小菜|88.528.909/chufang.001.002.019|1|2|16 → 51|needs_human|
|dish_清炒山药|88.528.909/chufang.001.002.020|1|2|7 → 31|needs_human|
|dish_清炒时蔬|88.528.909/chufang.001.002.021|1|2|8 → 32|needs_human|
|dish_清炒油麦菜|88.528.909/chufang.001.002.022|1|2|6 → 21|needs_human|
|dish_清炒西兰花|88.528.909/chufang.001.002.023|1|2|9 → 42|needs_human|
|dish_白灼生菜|88.528.909/chufang.001.002.028|1|2|7 → 19|needs_human|
|dish_笋尖炒肉|88.528.909/chufang.001.002.029|1|2|11 → 43|needs_human|
|dish_芹菜炒肉丝|88.528.909/chufang.001.002.035|1|2|9 → 32|needs_human|
|dish_茭白丝炒肉丝|88.528.909/chufang.001.002.037|1|2|17 → 60|needs_human|
|dish_荷兰豆炒腊肉|88.528.909/chufang.001.002.038|1|2|11 → 35|needs_human|
|dish_蒜苗炒腊肉|88.528.909/chufang.001.002.039|1|2|14 → 44|needs_human|
|dish_蒜蓉上海青|88.528.909/chufang.001.002.040|1|2|8 → 28|needs_human|
|dish_蒜蓉空心菜|88.528.909/chufang.001.002.041|1|2|10 → 29|needs_human|
|dish_蒜蓉西兰花|88.528.909/chufang.001.002.042|1|2|10 → 33|needs_human|
|dish_蚝油包生菜|88.528.909/chufang.001.002.043|1|2|7 → 23|needs_human|
|dish_西红柿炒土豆片|88.528.909/chufang.001.002.044|1|2|13 → 37|needs_human|
|dish_酱爆茄子|88.528.909/chufang.001.002.046|1|2|6 → 21|needs_human|
|dish_酸辣土豆肉丝|88.528.909/chufang.001.002.047|1|2|21 → 61|needs_human|
|dish_醋溜图土豆丝|88.528.909/chufang.001.002.048|1|2|13 → 38|needs_human|
|dish_青椒炒土豆片|88.528.909/chufang.001.002.049|1|2|15 → 46|needs_human|
|dish_鱼香茄子|88.528.909/chufang.001.002.051|1|2|13 → 44|needs_human|
|dish_黑木耳炒山药|88.528.909/chufang.001.002.053|1,2|3|13 → 39 → 39|needs_human|

## 验收

- npm --prefix frontend run build 通过。隔离副本 18819 设置 COOKING_CHECK_LIBRARIES=1 运行 node frontend/check-interface.mjs 通过，264 菜谱，53 道范围内标准工艺 47、有效执行文件 49（机械臂 29、美的 20）。黑木耳炒山药资产接口仍可查询 r1/r2，r3 有效。按 V2-16B 保留原文兜底，新嵌套结构可见标签与原文。
- py -m pytest -p no:tmpdir -p no:cacheprovider -p pytest_plugin_v214 -q --tb=short 结果 325 passed，7 failed，既有导入边界四项、密钥模板、表结构、运行依赖，无新增失败。日志 .tmp/full17.log。
- NOT VERIFIED：浏览器下载落盘、真实机械臂和网络标识解析服务器联调、真实下发。未提交 Git。
