#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把 机械臂菜谱文件_30道.json / 美的菜谱文件_17道.json（final_json 数组）
转换成 CulinaryMaster 前端「菜谱库」批量导入所需的格式。

前端导入器（CulinaryMaster/src/services/recipeFileImport.ts -> parseJson）要求：
  - 顶层是一个菜谱对象（或含 .recipe/.standardized/.refined/.final_json/.data）
  - name / category / ingredients / steps / dishId 顶层字段
  - ingredients: [{name, amount, unit, category}]
  - steps: 字符串数组（按 阶段->抽象步骤->步骤 顺序展开 step.name）
输出目录： 前端导入/CulinaryMaster/<序号>_<菜名>.json
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "前端导入" / "CulinaryMaster"
OUT.mkdir(parents=True, exist_ok=True)

SOURCES = [
    ("机械臂菜谱文件_30道.json", "robot"),
    ("美的菜谱文件_17道.json", "steam_roast"),
]


def pick_category(tags):
    if not tags:
        return "家常菜"
    # 优先取「菜系」维度
    for t in tags:
        if isinstance(t, dict) and t.get("dimension") == "菜系":
            return str(t.get("value", "")).strip() or "家常菜"
    # 否则取第一个 tag 的 value
    first = tags[0]
    if isinstance(first, dict):
        return str(first.get("value", "")).strip() or "家常菜"
    return "家常菜"


def flatten_steps(recipe):
    dish_id = recipe["dish"]["dish_id"]
    phases = sorted(recipe.get("phases", []), key=lambda p: p.get("ord", 0) or 0)
    steps_out = []
    for p in phases:
        ord_ = p.get("ord", 0)
        ab_list = recipe.get("abstracts", {}).get(str(ord_), recipe.get("abstracts", {}).get(ord_, []))
        for i in range(len(ab_list)):
            key = f"{dish_id}_ph{ord_}_ab{i}"
            for step in recipe.get("steps", {}).get(key, []):
                nm = step.get("name")
                if nm:
                    steps_out.append(str(nm).strip())
    # 兜底：若上面没展开到（极端情况），把 steps 所有值里的 name 收集
    if not steps_out:
        for grp in recipe.get("steps", {}).values():
            for step in grp:
                if step.get("name"):
                    steps_out.append(str(step["name"]).strip())
    return steps_out


def to_import(recipe):
    dish = recipe.get("dish", {})
    ingredients = []
    for ing in recipe.get("ingredients", []):
        if isinstance(ing, dict):
            ingredients.append({
                "name": str(ing.get("name", "")).strip(),
                "amount": ing.get("amount", ""),
                "unit": str(ing.get("unit", "")).strip(),
                "category": str(ing.get("category", "ingredient")).strip() or "ingredient",
            })
        elif isinstance(ing, str) and ing.strip():
            ingredients.append({"name": ing.strip(), "amount": "", "unit": "", "category": "ingredient"})
    return {
        "name": str(dish.get("name", "")).strip(),
        "category": pick_category(recipe.get("tags", [])),
        "ingredients": ingredients,
        "steps": flatten_steps(recipe),
        "dishId": str(dish.get("dish_id", "")).strip(),
    }


def main():
    count = 0
    for fn, dev in SOURCES:
        arr = json.loads((HERE / fn).read_text(encoding="utf-8"))
        for r in arr:
            imp = to_import(r)
            safe_name = imp["name"].replace("/", "_").replace("\\", "_") or f"dish_{count}"
            out_path = OUT / f"{count+1:02d}_{safe_name}.json"
            out_path.write_text(json.dumps(imp, ensure_ascii=False, indent=2), encoding="utf-8")
            count += 1
    print(f"已生成 {count} 个前端导入文件 -> {OUT}")


if __name__ == "__main__":
    main()
