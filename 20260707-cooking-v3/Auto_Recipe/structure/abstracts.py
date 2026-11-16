"""
阶段4c：L3抽象步骤聚类。按阶段分组调用LLM，把连续/语义相关的具体步骤聚合成
"抽象步骤"。聚类结果做一致性检查：每个step_index必须且只能出现在一个分组里，
不一致时不强行修复，交给阶段5的validation统一收集issue。
"""
from llm.json_utils import call_llm_json, LLMJsonError

ABSTRACTS_SYSTEM = "你是一位专业菜谱分析员，只输出JSON对象，不输出任何解释文字。"

ABSTRACTS_PROMPT_TEMPLATE = """\
以下是某道菜谱同一个阶段内的步骤列表（局部索引从0开始）：
{steps}

请把语义相关、连续的具体步骤聚合成若干个"抽象步骤"分组，每个分组给一个简洁的名称
（例如"猪肉预处理"、"爆香姜蒜"、"翻炒入味"）。

输出JSON对象，格式：{{"抽象步骤名1": [0, 1], "抽象步骤名2": [2, 3, 4], ...}}

要求：
1. 每个局部索引必须且只能出现在一个分组中，不能遗漏也不能重复。
2. 分组名称要体现该组步骤的共同目的，不要直接照抄某一条步骤原文。
3. 严格只输出JSON对象本身，不要添加解释、不要使用代码块标记。
"""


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
