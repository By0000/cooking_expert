"""阶段5 校验测试。纯代码规则，不涉及LLM，专门验证各种"应该被拦下来"的坏数据。"""
from cooking.compiler.validation.validator import validate_recipe_graph

VALID_STRUCTURED = {
    "tags": [{"dimension": "菜系", "value": "川菜"}],
    "phases": [
        {"name": "备菜", "ord": 1, "description": "d"},
        {"name": "烹调", "ord": 2, "description": "d"},
        {"name": "美化", "ord": 3, "description": "d"},
    ],
    "abstracts": {
        1: [{"name": "预处理"}], 2: [{"name": "翻炒"}], 3: [{"name": "装盘"}],
    },
    "steps": {
        "ab1": [{
            "step_id": "s0", "name": "切菜", "actions": [], "times": [], "depends_on": [],
            "input_state": {"name": "青椒", "category": "ingredient"},
            "output_state": {"name": "青椒丝", "category": "intermediate"},
        }],
        "ab2": [{
            "step_id": "s0", "name": "炒菜", "actions": [], "times": [], "depends_on": [],
            "input_state": {"name": "青椒丝", "category": "intermediate"},
            "output_state": {"name": "成品", "category": "intermediate"},
        }],
        "ab3": [{
            "step_id": "s0", "name": "装盘", "actions": [], "times": [], "depends_on": [],
            "input_state": {"name": "成品", "category": "intermediate"},
            "output_state": {"name": "菜品", "category": "intermediate"},
        }],
    },
    "_structure_issues": [],
}


def _clone(**overrides) -> dict:
    import copy
    data = copy.deepcopy(VALID_STRUCTURED)
    data.update(overrides)
    return data


def test_valid_graph_has_no_error_issues():
    issues = validate_recipe_graph(VALID_STRUCTURED)
    errors = [i for i in issues if i.severity == "error"]
    assert errors == []


def test_phase_coverage_accepts_string_ord_keys():
    """assembler 落盘 JSON 的 abstracts key 是 str，校验器也应能正确识别。"""
    data = _clone(abstracts={"1": [{"name": "预处理"}], "2": [{"name": "翻炒"}], "3": [{"name": "装盘"}]})
    issues = validate_recipe_graph(data)
    errors = [i for i in issues if i.severity == "error" and i.stage == "phase_coverage"]
    assert errors == []


def test_missing_phase_coverage_flagged_as_error():
    # 必填阶段「备菜」(ord=1) 为空，仍应被记为 error
    data = _clone(abstracts={1: [], 2: [{"name": "翻炒"}], 3: [{"name": "装盘"}]})
    issues = validate_recipe_graph(data)
    assert any(i.stage == "phase_coverage" and i.severity == "error" for i in issues)


def test_missing_beautify_phase_not_flagged_as_error():
    # 仅「美化」(ord=3) 为空，属于允许情况，不应产生 phase_coverage 的 error
    data = _clone(abstracts={1: [{"name": "预处理"}], 2: [{"name": "翻炒"}], 3: []})
    issues = validate_recipe_graph(data)
    errors = [i for i in issues if i.stage == "phase_coverage" and i.severity == "error"]
    assert errors == []


def test_empty_input_state_name_flagged_as_error():
    data = _clone()
    data["steps"]["ab1"][0]["input_state"]["name"] = ""
    issues = validate_recipe_graph(data)
    assert any(i.stage == "state_chain" and i.severity == "error" for i in issues)


def test_empty_output_state_name_flagged_as_warning_not_error():
    """output_state缺失比input_state缺失严重程度低——不是所有步骤都必然产出可追踪的中间态。"""
    data = _clone()
    data["steps"]["ab1"][0]["output_state"]["name"] = ""
    issues = validate_recipe_graph(data)
    matched = [i for i in issues if i.stage == "state_chain" and "output" in i.message]
    assert matched and matched[0].severity == "warning"


def test_depends_on_dangling_reference_flagged_as_error():
    data = _clone()
    data["steps"]["ab1"][0]["depends_on"] = ["s99_不存在"]
    issues = validate_recipe_graph(data)
    assert any(i.stage == "depends_on" and i.severity == "error" for i in issues)


def test_uncertain_depends_on_hint_flagged_as_warning():
    data = _clone()
    data["steps"]["ab1"][0]["_llm_depends_on_hint"] = "可能依赖另一组的某步"
    issues = validate_recipe_graph(data)
    assert any(i.stage == "uncertain_depends_on" and i.severity == "warning" for i in issues)


def test_cluster_coverage_issue_from_structurer_is_surfaced():
    data = _clone(_structure_issues=[{"phase_ord": 2, "details": ["聚类遗漏步骤索引: [3]"]}])
    issues = validate_recipe_graph(data)
    assert any(i.stage == "4c_abstracts" and i.severity == "error" for i in issues)
