"""
把 Auto_Recipe 流水线产出的 final_json 导入 Neo4j 知识图谱。

直接复用当前 cooking 项目 graph_engine.py 里已经写好的
Neo4jStore.create_dish / write_tags / write_phases / write_abstracts / write_steps，
按固定顺序调用一遍即可。Demo 中直接覆盖写入，不做事务、版本管理、增量更新等处理。

注意：final_json["steps"] 的 key 是 Auto_Recipe 自己生成的 abstract_id
（形如 "dish_xxx_ph2_ab0"），而 Neo4jStore.write_abstracts 内部按
"stage_{ord:02d}_{dish_id}" + 序号 自行生成实际的抽象步骤节点id（tr_stage_...）。
两边id体系不同，这里按相同顺序调用 write_abstracts 后建立一份映射，
再用实际节点id调用write_steps，否则write_steps里的MATCH会匹配不到节点，
步骤会被静默丢弃。
"""
import json
import sys
from pathlib import Path

_COOKING_PROJECT_DIR = Path(__file__).resolve().parents[2] / "cooking"
if not (_COOKING_PROJECT_DIR / "graph_engine.py").is_file():
    raise RuntimeError(f"找不到 cooking 图谱项目目录: {_COOKING_PROJECT_DIR}")
if str(_COOKING_PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(_COOKING_PROJECT_DIR))

from credentials import load_config  # noqa: E402  复用 cooking 的本地密钥合并逻辑
from graph_engine import Neo4jStore  # noqa: E402  依赖上面的sys.path注入


def _get_neo4j_config() -> dict:
    """直接复用 v3 项目已经配置好的 neo4j 连接信息，不在 Auto_Recipe 里重复维护一份。"""
    # load_config merges local-secrets.json (including the Neo4j password)
    # into the public config, honoring CULINARY_LOCAL_SECRETS_FILE.
    cfg = load_config()
    neo = cfg.get("neo4j")
    if not neo:
        raise ValueError(f"{_COOKING_PROJECT_DIR / 'config.json'} 缺少 neo4j 配置项")
    return neo


def _phase_sid(dish_id: str, ord_: int) -> str:
    return f"stage_{ord_:02d}_{dish_id}"


def get_store() -> Neo4jStore:
    neo = _get_neo4j_config()
    return Neo4jStore(neo["uri"], neo["user"], neo["password"], neo.get("database", ""))


def import_final_json(final_json: dict, store: Neo4jStore) -> dict:
    """按 create_dish -> write_tags -> write_phases -> write_abstracts -> write_steps
    顺序把一份 final_json 整个导入图数据库，Demo中直接覆盖写入（MERGE语义）。"""
    dish_id = final_json["dish"]["dish_id"]
    name = final_json["dish"]["name"]

    store.create_dish(dish_id, name)
    store.write_tags(dish_id, final_json.get("tags", []))
    store.write_phases(dish_id, final_json.get("phases", []))

    abstracts = final_json.get("abstracts", {})
    steps_map = final_json.get("steps", {})

    # write_abstracts内部按固定规则生成实际节点id(trid)，与Auto_Recipe自己生成的
    # abstract_id（steps_map的key）不是同一套id体系，这里按相同顺序调用后建立映射，
    # 否则下面write_steps会因为MATCH不到抽象步骤节点而静默丢失整组步骤。
    id_mapping = {}
    for ord_str, ab_list in abstracts.items():
        ord_ = int(ord_str)
        store.write_abstracts(dish_id, ord_, ab_list)
        sid = _phase_sid(dish_id, ord_)
        for i in range(len(ab_list)):
            original_id = f"{dish_id}_ph{ord_}_ab{i}"
            id_mapping[original_id] = f"tr_{sid}_{i:02d}"

    imported_steps = 0
    skipped_groups = []
    for original_abstract_id, step_list in steps_map.items():
        actual_trid = id_mapping.get(original_abstract_id)
        if not actual_trid:
            skipped_groups.append(original_abstract_id)
            continue
        store.write_steps(dish_id, actual_trid, step_list)
        imported_steps += len(step_list)

    return {
        "dish_id": dish_id, "name": name,
        "phases": len(final_json.get("phases", [])),
        "abstracts": sum(len(v) for v in abstracts.values()),
        "steps": imported_steps,
        "skipped_abstract_groups": skipped_groups,
    }


def import_final_json_file(final_json_path: str) -> dict:
    """CLI/Demo便捷入口：读取 data/output/{dish_id}_graph.json 并导入。"""
    final_json = json.loads(Path(final_json_path).read_text(encoding="utf-8"))
    store = get_store()
    try:
        return import_final_json(final_json, store)
    finally:
        store.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("用法: python storage/graph_importer.py <final_json路径>")
        sys.exit(1)
    result = import_final_json_file(sys.argv[1])
    print(json.dumps(result, ensure_ascii=False, indent=2))
