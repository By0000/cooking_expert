#!/usr/bin/env python3
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent))

from graph_engine import Neo4jStore

output = []

try:
    cfg = json.loads((Path(__file__).parent / "config.json").read_text("utf-8"))
    neo = cfg["neo4j"]

    output.append(f"连接: {neo['uri']}")

    store = Neo4jStore(neo["uri"], neo["user"], neo["password"], neo.get("database", ""))

    # 查看当前状态
    dishes = store.list_dishes()
    stats = store.stats()

    output.append(f"\n当前菜品数: {len(dishes)}")
    output.append(f"节点统计: {stats}")

    # 删除
    if sum(stats.values()) > 0:
        output.append("\n开始删除...")
        store.run("""
            MATCH (d:菜品)
            OPTIONAL MATCH (d)-[:拥有流程]->(p:制作流程)
            OPTIONAL MATCH (p)-[:包含]->(stg:阶段)
            OPTIONAL MATCH (stg)-[:拥有抽象步骤]->(tf:抽象步骤流程)
            OPTIONAL MATCH (tf)-[:包含]->(tr:抽象步骤)
            OPTIONAL MATCH (tr)-[:包含]->(st:步骤)
            OPTIONAL MATCH (st)-[:输入|:输出]->(s:状态)
            DETACH DELETE d, p, stg, tf, tr, st, s
        """)

        stats_after = store.stats()
        output.append(f"删除后: {stats_after}")

        if sum(stats_after.values()) == 0:
            output.append("\n✓ 数据库已清空！")
        else:
            output.append("\n⚠ 仍有残留节点")
    else:
        output.append("\n✓ 数据库已经是空的")

    store.close()

except Exception as e:
    output.append(f"\n错误: {e}")
    import traceback
    output.append(traceback.format_exc())

# 写入文件
result_file = Path(__file__).parent / "db_clear_result.txt"
result_file.write_text("\n".join(output), "utf-8")
print("结果已写入 db_clear_result.txt")
