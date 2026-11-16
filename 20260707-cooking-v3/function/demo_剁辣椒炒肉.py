"""
demo_剁辣椒炒肉.py —— 用"剁辣椒炒肉"这道具体菜谱驱动
cooking_functional_model.py / recipe_loader.py 的完整链路：
    JSON（recipe_剁辣椒炒肉.json） -> load_recipe() -> RecipeExecutionGraph

对应原始数据：
    数据集/自制数据集/recipe_data/cooking_data/27_剁辣椒炒肉_cooking.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

from recipe_loader import load_recipe

RECIPE_JSON_PATH = Path(__file__).parent / "recipe_剁辣椒炒肉.json"


def main() -> None:
    with RECIPE_JSON_PATH.open(encoding="utf-8") as f:
        data = json.load(f)

    graph = load_recipe(data)

    print(f"菜谱：{data['recipe_name']}")
    print(f"函数实例数：{len(graph.functions)}")
    print()

    for instance_id, instance in graph.functions.items():
        print(f"[{instance_id}] {instance.template.name}")
        print("  输入:", [obj.material.name for obj in instance.inputs])
        print("  输出:", [obj.material.name for obj in instance.outputs])
        print("  输出状态:", [obj.state for obj in instance.outputs])
        print("  校验 -> inputs:", instance.validate_inputs(),
              " devices:", instance.validate_devices(),
              " parameters:", instance.validate_parameters(),
              " constraints:", instance.validate_constraints())
        print()

    print("状态传递边 E_s:")
    for edge in graph.state_edges:
        print(f"  {edge.source_function} -> {edge.target_function} : {edge.transferred_object_ids}")

    print("\n依赖边 E_d:")
    for edge in graph.dependency_edges:
        print(f"  {edge.predecessor} -> {edge.successor}")

    print("\n资源边 E_r:")
    for edge in graph.resource_edges:
        print(f"  {edge.function_instance} uses {edge.device_instance}")

    final = graph.functions["f6"].outputs[0]
    print(f"\n最终成品: {final.material.name}, 数量={final.quantity.value}{final.quantity.unit}, 状态={final.state}")


if __name__ == "__main__":
    main()
