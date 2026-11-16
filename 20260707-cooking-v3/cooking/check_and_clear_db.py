#!/usr/bin/env python3
"""
检查并清空数据库 - 自动执行版本
"""
import json
from pathlib import Path
import sys

# 添加当前目录到Python路径
sys.path.insert(0, str(Path(__file__).parent))

from graph_engine import Neo4jStore

def main():
    # 读取配置
    cfg_path = Path(__file__).parent / "config.json"
    cfg = json.loads(cfg_path.read_text("utf-8"))
    neo = cfg["neo4j"]

    print(f"连接数据库: {neo['uri']}")

    store = Neo4jStore(
        neo["uri"],
        neo["user"],
        neo["password"],
        neo.get("database", "")
    )

    try:
        # 1. 查看当前菜品
        print("\n" + "=" * 60)
        print("步骤1：查看当前数据库中的菜品")
        print("=" * 60)
        dishes = store.list_dishes()
        print(f"当前共有 {len(dishes)} 道菜品")
        if dishes:
            for d in dishes:
                print(f"  - {d['name']} (ID: {d['id']})")

        # 2. 查看节点统计
        print("\n" + "=" * 60)
        print("步骤2：查看当前节点统计")
        print("=" * 60)
        stats = store.stats()
        total_nodes = sum(stats.values())
        print(f"当前节点总数: {total_nodes}")
        for label, count in stats.items():
            if count > 0:
                print(f"  {label}: {count}")

        if total_nodes == 0:
            print("\n✓ 数据库已经是空的，无需删除。")
            return

        # 3. 执行删除
        print("\n" + "=" * 60)
        print("步骤3：删除所有菜品数据")
        print("=" * 60)
        print("正在删除...")

        cypher = """
        MATCH (d:菜品)
        OPTIONAL MATCH (d)-[:拥有流程]->(p:制作流程)
        OPTIONAL MATCH (p)-[:包含]->(stg:阶段)
        OPTIONAL MATCH (stg)-[:拥有抽象步骤]->(tf:抽象步骤流程)
        OPTIONAL MATCH (tf)-[:包含]->(tr:抽象步骤)
        OPTIONAL MATCH (tr)-[:包含]->(st:步骤)
        OPTIONAL MATCH (st)-[:输入|:输出]->(s:状态)
        DETACH DELETE d, p, stg, tf, tr, st, s
        """

        store.run(cypher)
        print("✓ 删除完成")

        # 4. 验证结果
        print("\n" + "=" * 60)
        print("步骤4：验证删除结果")
        print("=" * 60)
        stats_after = store.stats()
        total_after = sum(stats_after.values())
        print(f"删除后节点总数: {total_after}")

        if total_after > 0:
            print("残留节点：")
            for label, count in stats_after.items():
                if count > 0:
                    print(f"  {label}: {count}")

        if total_after == 0:
            print("\n" + "=" * 60)
            print("✓✓✓ 数据库已完全清空！")
            print("=" * 60)
            print("\n现在可以：")
            print("1. 启动服务: python app.py")
            print("2. 在对话中导入菜谱，AI会自动使用三阶段模型构建超图")
            print("3. 查看图可视化验证三阶段和步骤顺序边")
        else:
            print("\n⚠ 仍有残留节点，可能需要运行: MATCH (n) DETACH DELETE n")

    except Exception as e:
        print(f"\n❌ 错误: {e}")
        import traceback
        traceback.print_exc()

    finally:
        store.close()


if __name__ == "__main__":
    main()
