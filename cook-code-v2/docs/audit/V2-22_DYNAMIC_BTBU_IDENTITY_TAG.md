# V2-22 新上传菜谱机械臂标识动态分配

日期：2026-12-18。未提交 Git，HEAD 保持 `1091c969e5bc7dc20373fd831ea499123c6be8d9`。本轮仅修改后端、追加表定义、添加测试及报告；未改前端、未重建 dist，未操作 8003/5173。

## 1. 问题与结果

用户错误为：`生成工艺失败。标识配置错误 dish_腐竹炒肉片 / btbu_robot: 'dish_腐竹炒肉片'`。原 identity_tag 只读取静态 53 道 dishes，名单外有效菜谱会因 KeyError 被拒绝。

PASS：现有静态 001–053 映射与校验完全不变；新有效主菜谱从 Registry 获得稳定的 054–999 编号，生成的机械臂文件仍必须含合法 tag。隔离副本已通过腐竹炒肉片首次生成、HIT 复用、删除拒绝、旧 29 份 HIT 和其他设备检查。生产未写入，负责人加载新代码后再正常生成。

## 2. 动态规则与事务

- 新增 recipe_identity_tags：recipe_id 主键、code 三位文本 UNIQUE、created_at；SQLite CHECK 约束数字及 054–999，Python 仍独立校验。
- 分配在 BEGIN IMMEDIATE 保护的 repository.atomic 内完成：资格检查、已有编号查询、max(code)+1、插入。静态 53 道不写动态表，查询接口 identity_code 可读取已有映射。
- 资格要求主资产 recipe:{recipe_id} 存在、最新 revision 为 valid、natural_keys 归属一致且无 source_variant、未删除。不存在、legacy、已删除和仅有冲突副本的 ID 均明确报错。
- 同一 Recipe ID 跨 revision、仓库重开保持编号。删除、退位不删除编号记录；恢复后仍返回原号，后续分配包含保留号在内，不重排、不回收。超过 999 报“标识编号已用尽”，包含 recipe_id / btbu_robot。
- identity_tag 保持原位置参数，新增 repository 关键字参数；先校验静态配置，静态命中直接返回，静态未命中且无仓库仍报错。有仓库则 ensure 持久编号。即使曾分配过，也检查当前资格，避免删除后继续生成。
- 新编译成功保存时，recipe put 后、图谱与工艺保存前，为名单外菜谱 ensure 编号；处于原保存事务/保存点中，后续失败一起撤销编号和资产。HIT 路径不补分配；已有旧 valid 可在首次 BTBU 生成时懒分配。
- BTBU 生成的资格检查、编号解析、gen_key、翻译、写入和血缘在同一写事务中；补充 BTBU 保存点及新 Blob 清理，确保调用方即使捕获异常也不会提交孤立新编号。此前已有编号不因失败被删除。上传成功但尚未生成 BTBU 时已有编号，是按任务要求的正常状态。

生成器仍为 BTBU 2.1 / schema 1.1，tag 仍进入原缓存参数，旧静态键不变。btbu.translate 原显式 tag 优先、schema 必填/格式校验、calls、lead time、audit 均未修改。Midea/OpenFire 仍走原分支及版本，不分配 tag。

## 3. 修改文件

- `src/cooking/infra/registry/schema.sql`：只在末尾追加一张表，既有表定义不变。
- `src/cooking/infra/registry/sqlite.py`：identity_code、validate_identity_recipe、ensure_identity_code。
- `src/cooking/devices/identity.py`：号段常量、可选仓库解析、错误上下文。
- `src/cooking/devices/service.py`：事务内解析 tag，BTBU 失败保存点与新文件清理。
- `src/cooking/infra/asset_store.py`：名单外成功保存时分配，复用现有回滚策略。
- `tests/unit/test_dynamic_identity_tags.py`：新增 15 项测试。
- 本报告。

未修改 config/identity_tags.json、config/scope_53.json、btbu.py、设备 schema、Midea/OpenFire 规则、前端、现有 test_identity_tags.py 或冻结表结构测试。V2-19 图谱保存、V2-20 查重和 V2-21 工作区规则保持。

## 4. 隔离副本验收：PASS

复制方式为生产只读 SQLite backup API 加资产副本；目录 `.tmp/v2-22/http-d1925ac94a514692b3d0166371276f27`，独立端口 8022，验收结束后已停止。

| 检查 | 实际结果 |
|---|---|
| 腐竹炒肉片 POST execution / btbu_robot | HTTP 200、MISS，artifact:dish_腐竹炒肉片:btbu_robot r1 valid |
| 标识 | 88.528.909/chufang.001.002.054 |
| 动态映射 | 仅一行 dish_腐竹炒肉片 → 054 |
| generator / schema | 2.1 / 1.1 |
| execution / audit | schema 通过；65 calls、13 warnings、verdict=needs_human |
| 重复 POST | HIT、仍 r1；所有表行和 Blob 摘要完全相等，无新增边/版本/文件 |
| 已删除西葫芦 POST BTBU | HTTP 400，说明已删除；表和 Blob 零变化、无编号 |
| 同菜 Midea / OpenFire | 均 HTTP 200、MISS、schema 1.0，无 tag |
| 原有 53 道中的有效 BTBU 文件 | 29 份全部 HIT，revision/content_hash/旧 Blob 不变 |
| 旧文件保护 | 1581 个原 Blob 摘要全保留，recipe/graph/process 未重生成 |
| check-interface + libraries=1 | PASS，固定目录工艺 47 / 图谱 47 / 执行文件 51（29/20/2） |

检查脚本的 51 份为既有固定 53 道目录口径；隔离副本给名单外腐竹炒肉片额外生成的三设备文件不计入该数，不冒充生产统计。API 菜谱列表仍为 265 个可查询主 Recipe ID，与本轮前相同。

腐竹炒肉片 process 仍为之前的 deterministic_fallback 版本，本轮只使用它做设备适配，未调用模型或重新生成其 recipe/graph/process。原机械臂 HIT 请求可能按原逻辑补齐缺失的 process_to_artifact 边，仅发生于隔离副本；没有改写或重新生成旧执行文件。

证据：`.tmp/v2-22/acceptance.json`、`.tmp/v2-22/acceptance.log`、`.tmp/v2-22/frontend-check.log`。

## 5. 自动化测试

- 定向：27 passed（新增 15 项、原静态标识 3 项、Legacy 上传保护 9 项）。
- 最终动态定向：15 passed，补充覆盖已有 valid 资产缺映射时上传 HIT 仍不写映射。
- 全量：388 passed、同样 7 项既有基线失败，无新增失败。日志 `.tmp/v2-22/full-pytest.log`。
- git diff --check：PASS。

新增用例覆盖持久/跨版本/重开/退位恢复、静态零写入、缺失/legacy/删除/source_variant 拒绝、号段耗尽、并发不同 ID 唯一与相同 ID 幂等、上传自动分配及失败回滚、首次执行分配后翻译/写入失败清理、HIT 复用、版本与其他设备不带 tag、静态已删除菜谱拒绝。

既有 7 项失败是四项导入/边界检查、缺少 secrets.toml.example、冻结七表断言及运行依赖声明；未为新表修改或放宽这些断言。初次定向测试用 scripts/run_phase1_checks.py 直接执行导致 scripts 命名空间无法导入，改用仓库现有 python -m pytest 与 PYTHONPATH=src;.tmp 插件运行后通过，未修改原测试。

## 6. 生产与工作区保护

生产只读结束检查：assets 1502、revisions 1532、generations 1323、edges 150、graph_projections 49、refined_recipes 8、Blob 1581；integrity_check=ok、foreign_key_check=[]。

生产 Registry、全部 Blob、两份静态配置、frontend/dist 共 1591 个受保护文件 SHA-256 和 mtime_ns 与开工前完全一致；生产 recipe_identity_tags 仍不存在。没有用新 Repository 初始化生产库，新表仅在隔离库及测试库创建，后续负责人加载新代码时才自动建空表。

35 份本轮未涉及的既有 Git diff 逐段一致，旧补丁、.workbuddy、用户配置和旧项目未改。未暂存或提交 Git；数据库、编号、备份和运行资产不进入提交。

证据：`.tmp/v2-22/protected-before.json`、`.tmp/v2-22/protection-result.json`、`.tmp/v2-22/before.diff`。

## 7. 负责人后续操作与边界

负责人重启 8003 加载新后端后，在界面重新为腐竹炒肉片生成机械臂工艺。若它仍是第一个成功分配的新菜谱，会在成功事务中持久化 054 和执行文件；若别的有效新菜谱先分配，则按实际顺序使用下一编号。生产计数将在正常使用时变化，本轮没有预先分配或生成。

NOT VERIFIED：真实浏览器点击、新编号 054+ 在网络标识解析服务器的登记/同步联调、真实机械臂下发。动态号段是本地规则，若解析服务器有其他号段要求需按其协议调整，不代表编号已在外部注册。

六道 Legacy 的真实重编译仍受 V2-21 模型连接拒绝阻塞，本轮未重试。所有设备均未下发指令，没有修改 8003 的进程或连接状态，前端 dist 无需重建且保持原样。
