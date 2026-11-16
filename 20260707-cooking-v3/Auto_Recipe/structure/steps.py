"""
阶段4d：L4状态链+depends_on构建。按抽象步骤分组分别调用LLM（控制单次输入规模），
每组内部：
  1. LLM 负责抽取 actions/times，并给出 input_state/output_state 的名称与分类
     （prompt 中会把当前状态池的已知名称给它，引导复用而非编造）
  2. depends_on 优先用规则从状态池推断（谁产出了我的input，我就依赖谁）；
     规则推断不出结果时，才把"谁在前谁在后不明显"的情况交给LLM兜底。
"""
from llm.json_utils import call_llm_json, LLMJsonError
from structure.state_pool import StatePool

STEPS_SYSTEM = "你是一位专业菜谱分析员，只输出JSON数组，不输出任何解释文字。"

STEPS_PROMPT_TEMPLATE = """\
以下是某个"抽象步骤"分组下的具体步骤（组内顺序索引从0开始）：
{steps}

当前已知的食材/中间产物名称池（请优先复用这些名称，不要编造新名字，除非确实是新产物）：
{known_names}

请为每个步骤提取以下信息，输出JSON数组：
[
  {{
    "local_index": 0,
    "actions": ["切", "腌制"],
    "times": ["5分钟"],
    "input_state": {{"name": "猪肉", "category": "ingredient/seasoning/intermediate"}},
    "output_state": {{"name": "腌制好的肉丝", "category": "intermediate"}},
    "uncertain_depends_on_hint": ""
  }}
]

要求：
1. input_state/output_state 的 name 必须是具体的食材或中间产物名称，不要留空。
2. category 只能是 ingredient(可食用原料) / seasoning(调味品) / intermediate(中间产物)。
3. uncertain_depends_on_hint：如果这个步骤明显必须在组内某个步骤之后执行，但不是通过
   食材名称能规则推断出来的（例如设备占用、时间穿插），用一句话说明依赖哪一步（写local_index），
   否则留空字符串。
4. 严格只输出JSON数组本身，不要添加解释、不要使用代码块标记。
"""


def _call_llm_for_group(sub_steps: list[str], state_pool: StatePool, max_retry: int) -> list[dict]:
    steps_text = "\n".join(f"{i}: {s}" for i, s in enumerate(sub_steps))
    known_names = "、".join(state_pool.known_names()) or "（暂无，这是第一组）"
    prompt = STEPS_PROMPT_TEMPLATE.format(steps=steps_text, known_names=known_names)
    try:
        result = call_llm_json("structure", STEPS_SYSTEM, prompt, max_retry=max_retry)
    except LLMJsonError:
        return []
    return result if isinstance(result, list) else []


def build_step_graph(
    abstract_id: str, sub_steps: list[str], state_pool: StatePool, max_retry: int = 2
) -> list[dict]:
    """返回 write_steps 所需的 steps 列表：[{step_id,name,actions,times,depends_on,input_state,output_state}]"""
    llm_items = _call_llm_for_group(sub_steps, state_pool, max_retry)
    llm_by_index = {item.get("local_index"): item for item in llm_items if isinstance(item, dict)}

    steps_out = []
    local_id_map = {}   # local_index -> step_id（组内s0/s1/...）

    for i, step_text in enumerate(sub_steps):
        step_id = f"s{i}"
        local_id_map[i] = step_id
        item = llm_by_index.get(i, {})

        input_state = item.get("input_state") or {}
        output_state = item.get("output_state") or {}
        input_name = str(input_state.get("name", "")).strip()
        output_name = str(output_state.get("name", "")).strip()

        depends_on = []
        producer_step_id = state_pool.find_producer(input_name) if input_name else None
        if producer_step_id and producer_step_id in local_id_map.values():
            depends_on.append(producer_step_id)

        hint = str(item.get("uncertain_depends_on_hint", "")).strip()

        steps_out.append({
            "step_id": step_id,
            "name": step_text,
            "actions": item.get("actions", []),
            "times": item.get("times", []),
            "depends_on": depends_on,
            "input_state": {
                "name": input_name,
                "category": input_state.get("category", state_pool.default_category(input_name)),
                "source": "", "produced_in": "",
            },
            "output_state": {
                "name": output_name,
                "category": output_state.get("category", "intermediate"),
                "source": "", "produced_in": abstract_id,
            },
            "_llm_depends_on_hint": hint,   # 中间调试字段，最终组装时剔除；阶段5校验会读取它辅助人工复核
        })

        if output_name:
            state_pool.register_output(output_name, step_id, output_state.get("category", "intermediate"))

    return steps_out
