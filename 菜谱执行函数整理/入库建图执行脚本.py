# -*- coding: utf-8 -*-
"""
47 道菜：拆分 final_json -> 写入 Auto_Recipe/data/output -> 导入 Neo4j -> 生成设备执行文件。

本脚本由【用户】自行运行；助手不执行本脚本。
运行方式：
    cd /d/work/cooking-code/菜谱执行函数整理
    python 入库建图执行脚本.py

行为：
  1) 读取两份菜谱数组（机械臂菜谱文件_30道.json / 美的菜谱文件_17道.json）。
  2) 把每道菜拆成单菜 final_json，写入
     <项目>/20260707-cooking-v3/Auto_Recipe/data/output/<dish_id>_graph.json
     （dish_id 形如 dish_青椒炒肉丝，故文件即 dish_青椒炒肉丝_graph.json，与既有命名一致）。
  3) 逐菜调用 graph_importer.import_final_json 写入 Neo4j（MERGE 语义，按 dish_id 覆盖更新）。
  4) 生成设备执行文件：
     - 美的：midea_function_mapper.build_midea_workflow（补回 ingredients）-> 覆盖写入 美的函数执行_17道.json（先备份 .bak.json）。
     - 机械臂：robot_function_mapper.build_robot_plan -> 写入新文件
       机械臂函数执行_30道_mapper生成.json（不覆盖你早期的手写版，便于对比）。
  5) 打印每道菜导入结果与设备执行警告，并写出 入库结果报告.txt。
"""
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE / ".." / "20260707-cooking-v3"
AUTO = PROJECT / "Auto_Recipe"
STORAGE = AUTO / "storage"
OUTPUT_DIR = AUTO / "data" / "output"

# 真实密钥文件位置（README 指定）：项目根目录 CulinaryMaster/local-secrets.json。
# cooking/Auto_Recipe 通过 CULINARY_LOCAL_SECRETS_FILE 读取它；Vite 启动器会自动设置，
# 这里在独立运行本脚本时也自动指向正确路径，确保能取到 Neo4j 密码。
CULINARY_SECRETS = HERE / ".." / "CulinaryMaster" / "local-secrets.json"
if not os.environ.get("CULINARY_LOCAL_SECRETS_FILE") and CULINARY_SECRETS.exists():
    os.environ["CULINARY_LOCAL_SECRETS_FILE"] = str(CULINARY_SECRETS)

RECIPE_FILES = {
    "robot": HERE / "机械臂菜谱文件_30道.json",
    "midea": HERE / "美的菜谱文件_17道.json",
}
# 美的执行文件与既有 mapper 格式兼容 -> 覆盖（先备份）；机械臂执行文件 -> 另存新文件，不破坏手写版。
MIDEA_EXEC_OUT = HERE / "美的函数执行_17道.json"
ROBOT_EXEC_OUT = HERE / "机械臂函数执行_30道_mapper生成.json"

# 把 storage 加入路径，便于 import graph_importer / mappers
sys.path.insert(0, str(STORAGE))

import graph_importer  # noqa: E402
import robot_function_mapper as robot_mod  # noqa: E402
import midea_function_mapper as midea_mod  # noqa: E402


def backup(path: Path):
    if path.exists():
        bak = path.with_name(path.stem + ".bak" + path.suffix)
        shutil.copyfile(path, bak)
        return bak
    return None


def main():
    # 前置检查：Neo4j 密码必须已配置
    cfg = graph_importer._get_neo4j_config()
    if not cfg.get("password"):
        print(
            "错误：未能从密钥文件读取 Neo4j 密码。请确认：\n"
            "  1) CulinaryMaster/local-secrets.json 存在且含 "
            '{"neo4j": {"password": "..."}}；\n'
            "  2) 或已设置环境变量 CULINARY_LOCAL_SECRETS_FILE 指向该文件。\n"
            "（经 Vite 启动器启动时该变量会自动设置；独立运行本脚本时会自动"
            "指向 CulinaryMaster/local-secrets.json。）"
        )
        sys.exit(2)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1) 读取菜谱
    recipes = {"robot": [], "midea": []}
    for dev, fp in RECIPE_FILES.items():
        if not fp.exists():
            print(f"错误：找不到菜谱文件 {fp}")
            sys.exit(1)
        arr = json.loads(fp.read_text(encoding="utf-8"))
        recipes[dev] = arr
        print(f"[读取] {fp.name}: {len(arr)} 道 ({dev})")

    all_recipes = recipes["robot"] + recipes["midea"]

    # 2) 拆分成单菜 final_json 写入 data/output
    for r in all_recipes:
        did = r["dish"]["dish_id"]
        out = OUTPUT_DIR / f"{did}_graph.json"  # did 已是 "dish_xxx" 前缀，避免重复 "dish_"
        out.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[拆分] 已写入 {len(all_recipes)} 个单菜文件到 {OUTPUT_DIR}")

    # 3) 导入 Neo4j
    store = graph_importer.get_store()
    import_report = []
    try:
        for r in all_recipes:
            res = graph_importer.import_final_json(r, store)
            import_report.append(res)
            skipped = res["skipped_abstract_groups"]
            flag = "  OK" if not skipped else f"  注意 skipped={skipped}"
            print(
                f"[建图] {res['dish_id']:<30} phases={res['phases']} "
                f"abstracts={res['abstracts']} steps={res['steps']}{flag}"
            )
    finally:
        store.close()

    # 4) 生成设备执行文件
    robot_exec = []
    for r in recipes["robot"]:
        plan = robot_mod.build_robot_plan(r)
        robot_exec.append({
            "dish_id": r["dish"]["dish_id"],
            "name": r["dish"]["name"],
            "device_type": "robot",
            "ingredients": r.get("ingredients", []),
            "calls": plan["calls"],
            "warnings": plan["warnings"],
        })
    # build_midea_workflow 返回体本身不含 ingredients，这里补上以对齐既有执行文件结构
    midea_exec = []
    for r in recipes["midea"]:
        wf = midea_mod.build_midea_workflow(r)
        wf["ingredients"] = r.get("ingredients", [])
        midea_exec.append(wf)

    # 美的：覆盖写入（先备份）
    bak_m = backup(MIDEA_EXEC_OUT)
    MIDEA_EXEC_OUT.write_text(
        json.dumps(
            {
                "meta": {
                    "title": "美的微蒸烤一体机（steam_roast）函数执行文件",
                    "device_type": "steam_roast",
                    "source": "美的菜谱文件_17道.json (final_json)",
                    "dish_count": len(midea_exec),
                    "generated_by": "midea_function_mapper.build_midea_workflow",
                },
                "dishes": midea_exec,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"[执行文件] 已刷新 {MIDEA_EXEC_OUT.name}" + (f" (备份: {bak_m.name})" if bak_m else " (新建)"))

    # 机械臂：另存新文件，不覆盖手写版
    ROBOT_EXEC_OUT.write_text(
        json.dumps(
            {
                "meta": {
                    "title": "机械臂（BTBU）函数执行文件（由 robot_function_mapper 生成）",
                    "device_type": "robot",
                    "source": "机械臂菜谱文件_30道.json (final_json)",
                    "dish_count": len(robot_exec),
                    "generated_by": "robot_function_mapper.build_robot_plan",
                    "note": "此文件为项目 mapper 生成的 device.*() 词表版本；"
                            "早期手写版见 机械臂函数执行_30道.json（cut/add/process 词表）。",
                },
                "dishes": robot_exec,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"[执行文件] 已生成 {ROBOT_EXEC_OUT.name}（保留手写版，未覆盖）")

    # 5) 报告
    n_warn_robot = sum(len(x["warnings"]) for x in robot_exec)
    n_warn_midea = sum(len(x.get("warnings", [])) for x in midea_exec)
    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "total_dishes": len(all_recipes),
        "per_dish_import": import_report,
        "robot_execution_warnings": n_warn_robot,
        "midea_execution_warnings": n_warn_midea,
    }
    (HERE / "入库结果报告.txt").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"[完成] 报告已写出：入库结果报告.txt "
        f"（robot 警告 {n_warn_robot} 条，midea 警告 {n_warn_midea} 条）。"
    )


if __name__ == "__main__":
    main()
