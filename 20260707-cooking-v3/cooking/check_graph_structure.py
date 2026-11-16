#!/usr/bin/env python3
"""检查图谱结构"""
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent))

from graph_engine import get_store

def main():
    store = get_store()
    try:
        # 1. 查看菜品列表
        print("=" * 60)
        print("菜品列表")
        print("=" * 60)
        dishes = store.list_dishes()
        if not dishes:
            print("数据库中没有菜品")
            return

        for d in dishes:
            print(f"\n菜品: {d['name']} (ID: {d['id']})")

            # 2. 查看阶段
            phases = store.read_phases(d['id'])
            print(f"\n  阶段数量: {len(phases)}")
            for ph in phases:
                print(f"    {ph['ord']}. {ph['name']}")

            # 3. 查看抽象步骤
            abstracts = store.read_abstracts(d['id'])
            print(f"\n  抽象步骤数量: {len(abstracts)}")
            for ab in abstracts[:3]:  # 只显示前3个
                print(f"    - {ab['name']} (阶段: {ab['phase']})")

            # 4. 查看具体步骤
            steps = store.read_steps(d['id'])
            print(f"\n  具体步骤数量: {len(steps)}")
            if steps:
                print("  前3个步骤详情:")
                for st in steps[:3]:
                    print(f"    步骤: {st['step_name']}")
                    print(f"      动作: {st.get('actions', [])}")
                    print(f"      时间: {st.get('times', [])}")
                    print(f"      输入状态: {st.get('input_name', 'N/A')}")
                    print(f"      输出状态: {st.get('output_name', 'N/A')}")

            # 5. 查看"下一步"边
            print("\n  步骤间的'下一步'关系:")
            next_edges = store.run("""
                MATCH (d:菜品 {id: $did})-[:拥有流程]->(:制作流程)-[:包含]->(:阶段)
                      -[:拥有抽象步骤]->(:抽象步骤流程)-[:包含]->(tr:抽象步骤)
                      -[:包含]->(s1:步骤)-[:下一步]->(s2:步骤)
                RETURN tr.name AS abstract, s1.name AS from_step, s2.name AS to_step
            """, {"did": d['id']})

            if next_edges:
                for e in next_edges:
                    print(f"    [{e['abstract']}] {e['from_step']} → {e['to_step']}")
            else:
                print("    未发现'下一步'边")

            # 6. 查看节点统计
            print("\n  节点统计:")
            stats = store.stats()
            for label, count in stats.items():
                if count > 0:
                    print(f"    {label}: {count}")

    finally:
        store.close()

if __name__ == "__main__":
    main()
