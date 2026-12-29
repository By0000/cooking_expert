"""
阶段4d 状态链+depends_on构建测试。重点验证：
1. LLM给出的input_state/output_state被正确写入
2. depends_on是靠状态池规则推断出来的，不是LLM直接给的
3. 组内状态池会随着处理逐步更新，供后续步骤复用
"""
import json

from cooking.compiler.structure.state_pool import StatePool
from cooking.compiler.structure.steps import build_step_graph
from cooking.compiler.validation.validator import _check_depends_on_reference

TWO_STEP_RESPONSE = json.dumps([
    {"local_index": 0, "actions": ["切"], "times": [],
     "input_state": {"name": "青椒", "category": "ingredient"},
     "output_state": {"name": "青椒丝", "category": "intermediate"},
     "uncertain_depends_on_hint": ""},
    {"local_index": 1, "actions": ["炒"], "times": [],
     "input_state": {"name": "青椒丝", "category": "intermediate"},
     "output_state": {"name": "炒好的菜", "category": "intermediate"},
     "uncertain_depends_on_hint": ""},
], ensure_ascii=False)


def test_depends_on_inferred_from_state_pool_not_from_llm(fake_llm):
    """s1的input是"青椒丝"，正是s0的output——depends_on应该由代码规则推断出["s0"]，
    即使LLM返回的原始数据里根本没有depends_on字段。"""
    fake_llm.register("structure", TWO_STEP_RESPONSE)
    pool = StatePool([{"name": "青椒", "category": "ingredient"}])

    result = build_step_graph("ab_test", ["青椒切丝。", "炒青椒丝。"], pool)

    assert result[0]["depends_on"] == []          # s0用的是原始食材，没有前置步骤产出者
    assert result[1]["depends_on"] == ["s0"]        # s1依赖s0（规则推断，非LLM给出）
    assert result[0]["input_state"]["name"] == "青椒"
    assert result[1]["input_state"]["name"] == "青椒丝"


def test_state_pool_updated_after_group_processed(fake_llm):
    """处理完一组步骤后，产出的中间产物应该注册进状态池，供后续组复用（跨组依赖的基础）。"""
    fake_llm.register("structure", TWO_STEP_RESPONSE)
    pool = StatePool([{"name": "青椒", "category": "ingredient"}])

    build_step_graph("ab_test", ["青椒切丝。", "炒青椒丝。"], pool)

    assert pool.find_producer("青椒丝") == "s0"
    assert pool.find_producer("炒好的菜") == "s1"


def test_llm_failure_produces_steps_with_empty_states(fake_llm):
    """LLM解析失败时不应该崩溃，而是产出保留原文但状态为空的步骤，交给阶段5校验暴露问题。"""
    fake_llm.register("structure", "崩溃响应")
    pool = StatePool([{"name": "青椒"}])

    result = build_step_graph("ab_test", ["青椒切丝。"], pool)

    assert len(result) == 1
    assert result[0]["input_state"]["name"] == ""
    assert result[0]["name"] == "青椒切丝。"


def test_uncertain_hint_is_preserved_for_review(fake_llm):
    """LLM标注的不确定依赖提示应该原样保留在_llm_depends_on_hint里，供阶段5转成issue。"""
    fake_llm.register("structure", json.dumps([
        {"local_index": 0, "actions": [], "times": [],
         "input_state": {"name": "肉", "category": "ingredient"},
         "output_state": {"name": "熟肉", "category": "intermediate"},
         "uncertain_depends_on_hint": "需要等烤箱预热完成，但预热步骤在另一组"},
    ], ensure_ascii=False))

    pool = StatePool([{"name": "肉"}])
    result = build_step_graph("ab_test", ["烤肉。"], pool)

    assert "烤箱预热" in result[0]["_llm_depends_on_hint"]


def test_same_local_step_id_in_another_abstract_is_not_a_dependency(fake_llm):
    fake_llm.register("structure", json.dumps([
        {"local_index": 0, "actions": [], "times": [],
         "input_state": {"name": "腌好肉丝", "category": "intermediate"},
         "output_state": {"name": "炒好肉丝", "category": "intermediate"},
         "uncertain_depends_on_hint": ""},
    ], ensure_ascii=False))
    pool = StatePool([])
    pool.register_output("腌好肉丝", "s0", abstract_id="dish_x_ph1_ab0", step_index=0)
    result = build_step_graph("dish_x_ph2_ab0", ["炒肉丝"], pool)
    assert result[0]["depends_on"] == []
    assert result[0]["_dependency_diagnostics"][0]["code"] == "cross_abstract_dependency_unexpressed"


def test_repeated_state_uses_latest_prior_producer_inside_same_abstract(fake_llm):
    fake_llm.register("structure", json.dumps([
        {"local_index": 0, "actions": [], "times": [], "input_state": {"name": "原料", "category": "ingredient"}, "output_state": {"name": "状态", "category": "intermediate"}},
        {"local_index": 1, "actions": [], "times": [], "input_state": {"name": "原料", "category": "ingredient"}, "output_state": {"name": "状态", "category": "intermediate"}},
        {"local_index": 2, "actions": [], "times": [], "input_state": {"name": "状态", "category": "intermediate"}, "output_state": {"name": "成品", "category": "intermediate"}},
    ], ensure_ascii=False))
    result = build_step_graph("dish_x_ph1_ab0", ["步骤一", "步骤二", "步骤三"], StatePool([{"name": "原料"}]))
    assert result[2]["depends_on"] == ["s1"]


def test_dependency_validator_rejects_self_loop_and_cycles():
    self_loop = [{"step_id": "s0", "depends_on": ["s0"]}]
    cycle = [{"step_id": "s0", "depends_on": ["s1"]}, {"step_id": "s1", "depends_on": ["s0"]}]
    assert any("不得依赖自身" in issue.message for issue in _check_depends_on_reference({"abstract": self_loop}))
    assert any("循环依赖" in issue.message for issue in _check_depends_on_reference({"abstract": cycle}))
