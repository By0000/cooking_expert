"""状态池测试：这是depends_on规则推断的核心数据结构，纯代码逻辑，不涉及LLM。"""
from structure.state_pool import StatePool


def test_origin_ingredients_have_no_producer():
    """原始食材没有"产出它的步骤"，find_producer应该返回None（不能建立依赖）。"""
    pool = StatePool([{"name": "青椒", "category": "ingredient"}])
    assert pool.find_producer("青椒") is None


def test_unknown_name_has_no_producer():
    pool = StatePool([{"name": "青椒", "category": "ingredient"}])
    assert pool.find_producer("不存在的名字") is None


def test_register_output_then_find_producer():
    """步骤s0产出"青椒丝"后，后续步骤查询"青椒丝"应该能定位到s0，这是depends_on规则推断的基础。"""
    pool = StatePool([{"name": "青椒", "category": "ingredient"}])
    pool.register_output("青椒丝", "s0", "intermediate")
    assert pool.find_producer("青椒丝") == "s0"


def test_register_output_overwrites_previous_producer():
    """同名状态被多次产出时，应该以最后一次注册为准（跟踪"最近产出者"）。"""
    pool = StatePool([])
    pool.register_output("肉丝", "s0", "intermediate")
    pool.register_output("肉丝", "s3", "intermediate")
    assert pool.find_producer("肉丝") == "s3"


def test_default_category_falls_back_to_intermediate_for_unknown():
    pool = StatePool([{"name": "青椒", "category": "ingredient"}])
    assert pool.default_category("青椒") == "ingredient"
    assert pool.default_category("未知产物") == "intermediate"


def test_known_names_includes_origin_ingredients():
    pool = StatePool([{"name": "青椒"}, {"name": "猪肉"}])
    assert set(pool.known_names()) == {"青椒", "猪肉"}
