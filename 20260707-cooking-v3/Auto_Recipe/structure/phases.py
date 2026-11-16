"""
阶段4b：L2阶段划分。让LLM只给每个步骤打阶段归属（step_index -> ord），
不重新生成步骤文本，避免意外改写步骤内容。
"""
from config.constants import PHASE_DEFINITIONS
from llm.json_utils import call_llm_json, LLMJsonError

_ORD_SET = {p["ord"] for p in PHASE_DEFINITIONS}

PHASES_SYSTEM = "你是一位专业菜谱分析员，只输出JSON对象，不输出任何解释文字。"

PHASES_PROMPT_TEMPLATE = """\
以下是一份菜谱的步骤列表（索引从0开始）：
{steps}

烹饪知识超图采用固定三阶段模型：
{phase_defs}

请给每个步骤索引标注所属阶段序号(ord)。

输出JSON对象，格式：{{"0": 1, "1": 1, "2": 2, ...}}  （key是步骤索引的字符串形式，value是ord）

要求：
1. 每个步骤都必须被分配到一个阶段，ord只能是 {ord_options} 中的一个。
2. 步骤顺序基本对应阶段顺序（备菜在前，烹调在中，美化在后），但允许有交替。
3. 严格只输出JSON对象本身，不要添加解释、不要使用代码块标记。
"""


def assign_phases(steps: list[str], max_retry: int = 2) -> dict[int, int]:
    steps_text = "\n".join(f"{i}: {s}" for i, s in enumerate(steps))
    phase_defs_text = "\n".join(f"- {p['name']}(ord={p['ord']}): {p['description']}" for p in PHASE_DEFINITIONS)
    prompt = PHASES_PROMPT_TEMPLATE.format(
        steps=steps_text, phase_defs=phase_defs_text, ord_options=sorted(_ORD_SET),
    )
    try:
        result = call_llm_json("structure", PHASES_SYSTEM, prompt, max_retry=max_retry)
    except LLMJsonError:
        # 兜底策略：全部步骤划入"烹调"阶段（ord=2），交给阶段5校验暴露问题，而不是直接崩溃
        return {i: 2 for i in range(len(steps))}

    phase_map = {}
    for k, v in (result.items() if isinstance(result, dict) else []):
        try:
            idx, ord_ = int(k), int(v)
            if ord_ in _ORD_SET:
                phase_map[idx] = ord_
        except (ValueError, TypeError):
            continue

    for i in range(len(steps)):
        phase_map.setdefault(i, 2)
    return phase_map


def build_phase_nodes() -> list[dict]:
    """三阶段节点定义是固定的，直接从常量转换即可，无需LLM。"""
    return [dict(p) for p in PHASE_DEFINITIONS]
