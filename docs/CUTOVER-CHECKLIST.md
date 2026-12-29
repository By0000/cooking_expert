# 正式切换前检查清单

本轮不执行切换。维护窗口必须完成以下步骤并保留证据：

1. 停止 8003、8004 写入、异步任务和前端写操作，确认无活动写事务。
2. 对 `cook-code-v2/var/graph-demo` 做 SQLite 一致性备份和 `assets` 不可变清单。
3. 运行 `scripts/migrate_data.py` 到空的根目录 `data` 暂存目录。
4. 对比表行数、content hash、revision、provenance、edges、projection 状态、文件哈希和未知文件。
5. 将两个后端同时配置为同一个 `COOKING_DATA_ROOT=D:\work\cookingsystem\data`，不要只改一个服务。
6. 先启动只读健康检查，确认 `data_root`、schema 和资产数量，再恢复写入。
7. 用两端各读一条菜谱、标准工艺和设备工艺；执行一次隔离编辑、刷新和历史查询。
8. 若目标服务已接收写入，回退前先保护新增修订并做差异合并；禁止直接指回旧库丢弃新版本。
9. 保留原 `cook-code-v2/var/graph-demo` 及迁移 manifest，直到维护负责人批准清理。
