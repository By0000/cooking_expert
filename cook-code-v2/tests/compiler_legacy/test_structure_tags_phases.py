"""阶段4a标签抽取 + 4b阶段划分测试。"""
import json

from cooking.compiler.structure.phases import assign_phases, build_phase_nodes
from cooking.compiler.structure.tags import extract_tags

RECIPE = {"name": "青椒炒肉丝", "ingredients": [{"name": "青椒"}], "steps": ["s1", "s2"]}


def test_extract_tags_filters_invalid_dimension(fake_llm):
    """LLM发散出不在TAG_DIMENSIONS里的维度时应该被过滤掉，不能污染标签体系。"""
    fake_llm.register("structure", json.dumps([
        {"dimension": "菜系", "value": "川菜"},
        {"dimension": "自创维度", "value": "乱来"},
        {"dimension": "口味", "value": ""},
    ], ensure_ascii=False))

    tags = extract_tags(RECIPE)
    assert tags == [{"dimension": "菜系", "value": "川菜"}]


def test_extract_tags_llm_failure_returns_empty_list(fake_llm):
    fake_llm.register("structure", "不是JSON")
    assert extract_tags(RECIPE, max_retry=1) == []


def test_assign_phases_valid_response(fake_llm):
    fake_llm.register("structure", json.dumps({"0": 1, "1": 2}))
    phase_map = assign_phases(["切菜", "炒菜"])
    assert phase_map == {0: 1, 1: 2}


def test_assign_phases_invalid_ord_dropped_then_defaulted(fake_llm):
    """ord超出合法范围(1/2/3)的分配应该被丢弃，缺失的索引兜底为ord=2（烹调）。"""
    fake_llm.register("structure", json.dumps({"0": 99}))
    phase_map = assign_phases(["s1"])
    assert phase_map == {0: 2}


def test_assign_phases_llm_failure_defaults_all_to_ord2(fake_llm):
    fake_llm.register("structure", "崩溃的响应")
    phase_map = assign_phases(["s1", "s2"], max_retry=1)
    assert phase_map == {0: 2, 1: 2}


def test_build_phase_nodes_is_fixed_constant():
    """三阶段节点不依赖LLM，应该是固定的三条。"""
    phases = build_phase_nodes()
    assert [p["ord"] for p in phases] == [1, 2, 3]
    assert [p["name"] for p in phases] == ["备菜", "烹调", "美化"]
