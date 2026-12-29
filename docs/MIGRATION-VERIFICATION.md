# 隔离迁移验证

执行日期：2026-12-24  
源：`cook-code-v2/var/graph-demo`  
目标：`cook-code-v2/.tmp/joint-migration-run`  
正式数据切换：未执行

命令：

```bat
set PYTHONPATH=cook-data-core/src
python scripts/migrate_data.py --source cook-code-v2/var/graph-demo --target cook-code-v2/.tmp/joint-migration-run --manifest docs/migration-verification.json
```

结果保存在 `docs/migration-verification.json`。SQLite 使用只读连接和 `Connection.backup()`，资产使用完整目录复制；脚本拒绝非空目标目录。

| 检查项 | 结果 |
|---|---|
| 源/目标表计数 | 一致 |
| 源/目标资产文件 | 1,584 / 1,584 |
| 注册 blob 缺失 | 0 / 0 |
| 目标 `quick_check` | `ok` |
| 目标外键错误 | 0 |
| 源/目标资产数 | 1,505 / 1,505 |
| 源/目标修订数 | 1,535 / 1,535 |
| 源/目标图谱投影 | 49 / 49 |
| legacy/pending 状态 | 保留，未转换 |

目标目录只用于隔离测试，未切换任何正式配置，也没有删除源数据。
