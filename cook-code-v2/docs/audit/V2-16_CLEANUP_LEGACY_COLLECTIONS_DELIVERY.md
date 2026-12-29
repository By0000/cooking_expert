# V2-16 合集清理交付报告

2026-12-17 已执行运行库清理，未提交 Git。备份位于 var/graph-demo/backups/cleanup-legacy-collections-20261217T145214509284Z，含完整 registry.sqlite3、按原路径保存的 171 个目标文件、manifest.json 及 after.json。备份库独立打开验证通过，文件逐个 SHA-256 一致。

## 执行与复核

先执行 py scripts/cleanup_legacy_collections.py --dry-run，再用 --registry 和 --assets 在 .tmp/pre16 演练，通过后执行 py scripts/cleanup_legacy_collections.py --apply。只选 legacy-import 的 legacy artifact，按 metadata.path 排除前端导入并核对以下七个来源，共 21,416,671 字节。

- 菜谱执行函数整理/机械臂函数执行_30道.json × 30
- 菜谱执行函数整理/机械臂函数执行_30道_mapper生成.json × 30
- 菜谱执行函数整理/机械臂执行函数整理_30道.json × 30
- 菜谱执行函数整理/机械臂菜谱文件_30道.json × 30
- 菜谱执行函数整理/美的函数执行_17道.bak.json × 17
- 菜谱执行函数整理/美的函数执行_17道.json × 17
- 菜谱执行函数整理/美的菜谱文件_17道.json × 17

其他表引用全为零。BEGIN IMMEDIATE 内依次删除 generations、revisions、assets，提交后移除目标文件及空目录。复查目标为零，171 个原路径及其直接父目录均已移除。与备份逐表比较，保留行全部相同，剩余文件逐个哈希一致。备份与运行库 integrity_check 均为 ok，foreign_key_check 为空，无悬空生成记录。

|项目|前|后|
|---|---:|---:|
|资产 / 版本|1621 / 1621|1450 / 1450|
|生成记录|1367|1241|
|历史版本 / 历史 artifact|1476 / 1257|1305 / 1086|
|有效菜谱 / 工艺 / 执行文件|48 / 48 / 49|48 / 48 / 49|
|frontend_recipe|47|47|
|文件数|1670|1499|
|database SHA-256|c9a80fd0b705f135aaa860f03107632c6670a0580fd8d1adb0b7b8132a9f7747|178a6def9ba4bd9ee912be360facc68e1b24f4731cd8f6f00d603c980dc51c4f|
|blobs SHA-256|1810cda5f88903e4a382a3466f35fdb4747511bc8700b5bf9c3e37a51a1f0c3d|47c0faa1f05ff194f639a425d7acf2bddca509c2db75f2d27f820911ef1d37ed|

blobs 摘要按相对路径与文件 SHA-256 的排序 JSON 计算。

## 防回归与验收

- legacy_migration.py 在解析前排除合集目录下前端导入以外的 JSON，记录 excluded_collection_source。test_legacy_collection_exclusions.py 验证两类合集和单菜谱，单测 1 passed。
- main.jsx、legacy-pages.jsx 移除列表及导航历史归档宣传，缺失执行文件时引导生成。保留详情兼容逻辑。
- npm --prefix frontend run build 通过。清理后新副本 .tmp/library16 启动于 127.0.0.1:18816，设置 COOKING_CHECK_API 和 COOKING_CHECK_LIBRARIES=1 执行 node frontend/check-interface.mjs 通过。API smoke PASS 264 recipes。53 道范围内 standards=47，executions=49，机械臂 29、微蒸烤 20，全部有效，decoded=0。
- FastAPI TestClient 逐道 GET 详情、assets、graph/layered、graph.json 各 53/53 返回 200，全部 SVG 含 L0–L4。宫保鸡丁、番茄炒鸡蛋、联调验证鸡肉土豆炖菜20261028B、西红柿炒鸡蛋、酸辣土豆丝、青椒炒肉丝图谱均通过。process 47 道 200，上述六道仍为 404。
- py -m pytest -p no:tmpdir -p no:cacheprovider -p pytest_plugin_v214 -q --tb=short 使用工作区临时目录插件。322 passed，7 failed，与 .tmp/final13.log 同一批失败，涉及四项导入边界、密钥模板、表结构、运行依赖。见 .tmp/full16.log。
- git status --short -- src scripts tests frontend docs/audit 仍含既有 V2-15、审计文档及截图，已保留。旧仓库和 8003 进程未动。
- NOT VERIFIED：真实浏览器操作、完整旧库重新迁移、实时生成及设备下发未执行。

## 兼容代码移除（V2-16B）

移除 frontend/src/legacy-pages.jsx 中的 decodeOriginal、downloadOriginal、归档识别、原件及信封下载和相关提示。保留原筛选条件、标准工艺详情、设备查看器与未知结构原文下载。图谱历史兼容、全局标签和工艺查询未改。

frontend/check-interface.mjs 移除 decoded 及归档解码断言，逐条要求 valid，检查详情无归档提示且包含下载及原文。可识别结构继续检查查看器、调用、工作流和警告。首次检查发现黑木耳炒山药机械臂第 2 版采用 execution 和 audit 字段，按指定识别规则走其他执行文件分支，因此对该结构验证原文提示及不显示查看器。

npm --prefix frontend run build 通过，产物未发现历史归档执行文件文案。两个源文件指定关键词零命中。COOKING_CHECK_LIBRARIES=1 node frontend/check-interface.mjs 在两份隔离副本均通过，API smoke PASS 264 recipes，53 道范围内标准工艺均为 47 条，两个库互斥。

|副本|有效机械臂|有效微蒸烤|合计|历史执行文件|
|---|---:|---:|---:|---:|
|V2-16 验收快照|29|20|49|0|
|本轮运行库副本|30|20|50|0|

本轮开始前已多出上述第 2 版，保留全部版本。py .tmp/hash13.py 前后 SHA-256 相同。

- registry.sqlite3 为 5396354cbeccd8aa561bf1b1df25770411171b524d9a9b24cb383bc8e13d2d4b
- 1500 个资产文件的路径、内容哈希和修改时间清单为 7b5e334d3b28e1e3a83c76306f784945c459569f3241de8d534922dcb0a28ef9

未修改后端、运行数据或旧仓库，未提交 Git。未验证浏览器实际点击和下载落盘。
