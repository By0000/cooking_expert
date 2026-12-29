"""
阶段4b：L2阶段划分。让LLM只给每个步骤打阶段归属（step_index -> ord），
不重新生成步骤文本，避免意外改写步骤内容。
"""
from cooking.compiler.prompt_loader import load_prompt
from cooking.compiler.constants import PHASE_DEFINITIONS
from cooking.compiler.json_utils import call_llm_json, LLMJsonError

_ORD_SET = {p["ord"] for p in PHASE_DEFINITIONS}

PHASES_SYSTEM = load_prompt("structure.phases.system.md")

PHASES_PROMPT_TEMPLATE = load_prompt("structure.phases.user.md")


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
