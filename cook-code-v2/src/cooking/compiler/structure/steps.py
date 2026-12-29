'Structured step extraction rules.'
from cooking.compiler.prompt_loader import load_prompt
from cooking.compiler.json_utils import call_llm_json, LLMJsonError
from cooking.compiler.structure.state_pool import StatePool

STEPS_SYSTEM = load_prompt("structure.steps.system.md")

STEPS_PROMPT_TEMPLATE = load_prompt("structure.steps.user.md")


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
        producer_ref = state_pool.producer_ref(input_name) if input_name else None
        producer_step_id = state_pool.find_producer(
            input_name,
            abstract_id=abstract_id,
            step_index=i,
        ) if input_name else None
        dependency_diagnostics = []
        if producer_ref and producer_ref.step_id != "__origin__":
            if producer_ref.abstract_id != abstract_id:
                dependency_diagnostics.append({
                    "code": "cross_abstract_dependency_unexpressed",
                    "message": "状态由另一抽象步骤产出；当前 Canonical 契约不表达跨抽象依赖",
                    "producer_abstract_id": producer_ref.abstract_id,
                    "producer_step_id": producer_ref.step_id,
                })
            elif producer_ref.step_index is not None and producer_ref.step_index >= i:
                dependency_diagnostics.append({
                    "code": "self_or_future_dependency_blocked",
                    "message": "状态产出步骤不是当前步骤之前的组内步骤，依赖已拒绝",
                    "producer_abstract_id": producer_ref.abstract_id,
                    "producer_step_id": producer_ref.step_id,
                })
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
            "_dependency_diagnostics": dependency_diagnostics,
        })

        if output_name:
            state_pool.register_output(
                output_name,
                step_id,
                output_state.get("category", "intermediate"),
                abstract_id=abstract_id,
                step_index=i,
            )

    return steps_out
