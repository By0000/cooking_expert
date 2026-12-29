"""
阶段4 编排入口：4a标签 -> 4b阶段划分 -> 4c抽象步骤聚类 -> 4d状态链构建。
产出的 abstracts/steps 结构直接对齐 v3 项目 write_phases/write_abstracts/write_steps
的入参形态，供阶段7直接组装成最终JSON。
"""
from cooking.compiler.structure.abstracts import cluster_abstracts, check_cluster_coverage
from cooking.compiler.structure.phases import assign_phases, build_phase_nodes
from cooking.compiler.structure.state_pool import StatePool
from cooking.compiler.structure.steps import build_step_graph
from cooking.compiler.structure.tags import extract_tags


def structure_recipe(recipe: dict, max_retry: int = 2) -> dict:
    """Return tags, phases, abstracts, step graphs, and structure diagnostics."""
    dish_id = recipe["dish_id"]
    steps = recipe["steps"]
    issues = []

    tags = extract_tags(recipe, max_retry=max_retry)
    phases = build_phase_nodes()
    phase_map = assign_phases(steps, max_retry=max_retry)

    steps_by_ord: dict[int, list[int]] = {}
    for idx, ord_ in phase_map.items():
        steps_by_ord.setdefault(ord_, []).append(idx)
    for ord_ in steps_by_ord:
        steps_by_ord[ord_].sort()

    abstracts_out: dict[int, list[dict]] = {}
    abstract_steps_out: dict[str, list[dict]] = {}
    state_pool = StatePool(recipe.get("ingredients", []))

    for ord_, global_indices in sorted(steps_by_ord.items()):
        steps_in_phase = [steps[i] for i in global_indices]
        clusters = cluster_abstracts(steps_in_phase, max_retry=max_retry)

        cluster_issues = check_cluster_coverage(clusters, len(steps_in_phase))
        if cluster_issues:
            issues.append({"stage": "4c_abstracts", "phase_ord": ord_, "details": cluster_issues})

        abstracts_out[ord_] = []
        for ab_i, (ab_name, local_indices) in enumerate(clusters.items()):
            abstract_id = f"{dish_id}_ph{ord_}_ab{ab_i}"
            abstracts_out[ord_].append({"name": ab_name, "_abstract_id": abstract_id})

            local_indices_sorted = sorted(local_indices)
            sub_step_texts = [steps_in_phase[i] for i in local_indices_sorted]
            group_steps = build_step_graph(abstract_id, sub_step_texts, state_pool, max_retry=max_retry)
            abstract_steps_out[abstract_id] = group_steps

    return {
        "tags": tags,
        "phases": phases,
        "abstracts": abstracts_out,
        "steps": abstract_steps_out,
        "_structure_issues": issues,
    }
