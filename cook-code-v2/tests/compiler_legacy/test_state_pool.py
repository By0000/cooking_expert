"""StatePool's depends_on inference semantics are deliberately pinned here."""

from cooking.compiler.structure.state_pool import StatePool


def test_origin_ingredients_have_no_producer():
    pool = StatePool([{"name": "青椒", "category": "ingredient"}])
    assert pool.find_producer("青椒") is None


def test_unknown_name_has_no_producer():
    pool = StatePool([{"name": "青椒", "category": "ingredient"}])
    assert pool.find_producer("不存在的名字") is None


def test_register_output_then_find_producer():
    pool = StatePool([{"name": "青椒", "category": "ingredient"}])
    pool.register_output("青椒丝", "s0", "intermediate")
    assert pool.find_producer("青椒丝") == "s0"


def test_register_output_overwrites_previous_producer():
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
