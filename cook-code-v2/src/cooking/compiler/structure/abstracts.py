"""
阶段4c：L3抽象步骤聚类。按阶段分组调用LLM，把连续/语义相关的具体步骤聚合成
"抽象步骤"。聚类结果做一致性检查：每个step_index必须且只能出现在一个分组里，
不一致时不强行修复，交给阶段5的validation统一收集issue。
"""
from cooking.compiler.prompt_loader import load_prompt
from cooking.compiler.json_utils import call_llm_json, LLMJsonError

ABSTRACTS_SYSTEM = load_prompt("structure.abstracts.system.md")

ABSTRACTS_PROMPT_TEMPLATE = load_prompt("structure.abstracts.user.md")


def cluster_abstracts(steps_in_phase: list[str], max_retry: int = 2) -> dict[str, list[int]]:
    """steps_in_phase 是某一阶段内按顺序排列的步骤文本列表（局部索引与其下标对应）。"""
    if not steps_in_phase:
        return {}

    steps_text = "\n".join(f"{i}: {s}" for i, s in enumerate(steps_in_phase))
    prompt = ABSTRACTS_PROMPT_TEMPLATE.format(steps=steps_text)

    try:
        result = call_llm_json("structure", ABSTRACTS_SYSTEM, prompt, max_retry=max_retry)
    except LLMJsonError:
        # 兜底：整个阶段作为一个抽象步骤分组，保证流水线不中断，问题留给阶段5暴露
        return {"未分类步骤": list(range(len(steps_in_phase)))}

    if not isinstance(result, dict):
        return {"未分类步骤": list(range(len(steps_in_phase)))}

    clusters = {}
    for name, indices in result.items():
        if isinstance(indices, list):
            clusters[str(name)] = [int(i) for i in indices if isinstance(i, (int, float))]
    return clusters


def check_cluster_coverage(clusters: dict[str, list[int]], total_steps: int) -> list[str]:
    """一致性检查：返回issue描述列表，空列表表示覆盖完整无重复。"""
    seen = []
    for indices in clusters.values():
        seen.extend(indices)

    issues = []
    missing = set(range(total_steps)) - set(seen)
    if missing:
        issues.append(f"聚类遗漏步骤索引: {sorted(missing)}")

    duplicated = {i for i in seen if seen.count(i) > 1}
    if duplicated:
        issues.append(f"聚类重复出现步骤索引: {sorted(duplicated)}")

    return issues
