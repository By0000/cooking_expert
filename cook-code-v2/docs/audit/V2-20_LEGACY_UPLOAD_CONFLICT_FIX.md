# V2-20 上传重名校验修复

日期：2026-12-18。纯代码与隔离测试，无生产写入，未提交 Git。HEAD 保持 `1091c969e5bc7dc20373fd831ea499123c6be8d9`。

## 修改范围

- `src/cooking/infra/asset_store.py`：list_recipes 新增 include_legacy，默认 True，列表 API 口径不变；上传路径使用 False，在 SQLite 按最新 revision 状态筛掉 legacy，再读取 Blob、检查新鲜度或比对内容。名单内 legacy 同 ID 可追加 valid 版本；名单外同 ID legacy 始终保持冲突保护。
- `src/cooking/recipes/service.py`：原文提前 HIT 和已删除同名检查同步只遍历非 legacy 菜谱。
- `tests/unit/test_legacy_upload_conflicts.py`：新增 9 项测试，覆盖历史同名排除、全部 6 道名单内激活、现行冲突/HIT/删除拦截与名单外同 ID 保护。

没有改前端、名单、设备适配器、执行文件、图谱补建脚本或 V2-19 保存链路。既有工作区补丁保留；本轮无需重建 dist。

## 验证结果

- 定向：18 passed（新增 9 项及既有菜谱管理 9 项）。
- 全量：366 passed、7 项既有基线失败，无新增失败；日志 `.tmp/v2-20/full-pytest.log`。
- 历史 `recipe:33` 同名上传不读取其 Blob、不调用其 check 或 _request_content；新菜谱成功保存 r1、独立图谱与标准工艺，旧行与 Blob 不变。失败上传的 r1/r2 精细化快照保留，成功上传追加 r3。
- 全部 6 道名单内 legacy 在隔离库追加 recipe r2 valid、process r1 valid、graph r1 valid；旧 legacy r1、数字别名和 source_variant 历史图谱原样保留。process、graph.json、graph/layered 可读取，generate 与相同原文重传 HIT，不新增资产/版本/生成记录/边/文件/快照。
- 现行 valid 同名不同内容仍 duplicate_conflict，同名已删除仍 recipe_deleted；名单外 legacy 同 ID 冲突无新增业务资产。原有 HIT 的 generation_attempts 审计行为不改，HIT 的“零写入”检查指上述业务资产、文件和快照。
- git diff --check 通过。31 份不属于本轮修改的既有 diff 逐段一致。
- 生产 Registry 与 1578 个 Blob 共 1579 个文件 SHA-256、mtime_ns 完全不变；记录 `.tmp/v2-20/production-before.json`、`.tmp/v2-20/protection-result.json`。

既有 7 项失败仍为四项导入/边界检查、缺失 secrets.toml.example、冻结七表断言、运行依赖声明检查，未改动这些断言。

未调用真实模型，未修改旧工程、用户配置或 .workbuddy，未启动/结束/重启 8003，未在 8003 做写入验证。6 道激活仅在隔离测试库验证，没有重编译或激活生产数据。现有服务需由负责人后续加载新代码才能使用该修复。
