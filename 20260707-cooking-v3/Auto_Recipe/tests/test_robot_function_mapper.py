from storage.robot_function_mapper import build_robot_calls, build_robot_plan


def test_cooking_calls_match_btbu_device_api_signature():
    final_json = {
        "dish": {"dish_id": "dish_demo", "name": "演示菜"},
        "phases": [{"name": "烹调", "ord": 2}],
        "abstracts": {"2": [{"name": "翻炒"}]},
        "steps": {
            "dish_demo_ph2_ab0": [{
                "step_id": "s0",
                "name": "大火翻炒60秒",
                "actions": ["翻炒"],
                "input_state": {"name": "食材", "category": "ingredient"},
                "output_state": {"name": "成品", "category": "intermediate"},
            }]
        },
    }

    calls = build_robot_calls(final_json)

    assert "device.cooking(set_power=1800, is_rotate=True)" in calls
    assert "device.sleep(duration_ms=60000)" in calls
    assert not any("cooking(power=" in line or "cooking(" in line and "duration_ms" in line for line in calls)


def _final_json(steps, ingredients):
    return {
        "dish": {"dish_id": "dish_demo", "name": "演示菜"},
        "ingredients": ingredients,
        "phases": [{"name": "烹调", "ord": 2}],
        "abstracts": {"2": [{"name": "烹调"}]},
        "steps": {"dish_demo_ph2_ab0": steps},
    }


def test_duration_and_temperature_are_mapped_from_step_text():
    data = _final_json(
        [{
            "step_id": "s0",
            "name": "热锅，加油并加热至180℃",
            "actions": ["加油", "加热"],
            "times": ["25秒"],
            "input_state": {"name": "油", "category": "seasoning"},
        }],
        [{"name": "油", "category": "seasoning"}],
    )

    calls = build_robot_calls(data)

    assert 'device.deliver_seasoning("油")' in calls
    assert "device.cooking(set_power=1800, is_rotate=False)" in calls
    assert "device.sleep(duration_ms=25000)" in calls
    assert not any("使用默认" in line for line in calls)


def test_material_aliases_are_mapped_and_unknown_materials_are_warned():
    data = _final_json(
        [{
            "step_id": "s0",
            "name": "放入黄瓜丁，加入酱油和淀粉翻炒40秒",
            "actions": ["放入", "加入", "翻炒"],
            "times": ["40秒"],
            "input_state": {"name": "黄瓜丁", "category": "ingredient"},
        }],
        [
            {"name": "黄瓜", "category": "ingredient"},
            {"name": "酱油", "category": "seasoning"},
            {"name": "淀粉", "category": "seasoning"},
        ],
    )

    plan = build_robot_plan(data)

    assert 'device.deliver_ingredient("黄瓜块")' in plan["calls"]
    assert 'device.deliver_seasoning("酱油")' in plan["calls"]
    assert not any('deliver_seasoning("淀粉")' in line for line in plan["calls"])
    assert any("淀粉" in warning and "白名单" in warning for warning in plan["warnings"])
    assert "device.sleep(duration_ms=40000)" in plan["calls"]


def test_depends_on_is_topologically_sorted_within_an_abstract_step():
    data = _final_json(
        [
            {
                "step_id": "s1",
                "name": "放入鸡丁",
                "actions": ["放入"],
                "depends_on": ["s0"],
                "input_state": {"name": "鸡丁", "category": "ingredient"},
            },
            {
                "step_id": "s0",
                "name": "加入油",
                "actions": ["加入"],
                "depends_on": [],
                "input_state": {"name": "油", "category": "seasoning"},
            },
        ],
        [
            {"name": "鸡丁", "category": "ingredient"},
            {"name": "油", "category": "seasoning"},
        ],
    )

    calls = build_robot_calls(data)
    oil_index = calls.index('device.deliver_seasoning("油")')
    chicken_index = calls.index('device.deliver_ingredient("鸡丁")')
    assert oil_index < chicken_index


def test_self_dependency_is_reported_without_blocking_preview():
    data = _final_json(
        [{
            "step_id": "s0",
            "name": "放入鸡丁",
            "actions": ["放入"],
            "depends_on": ["s0"],
            "input_state": {"name": "鸡丁", "category": "ingredient"},
        }],
        [{"name": "鸡丁", "category": "ingredient"}],
    )

    plan = build_robot_plan(data)

    assert 'device.deliver_ingredient("鸡丁")' in plan["calls"]
    assert any("自引用" in warning for warning in plan["warnings"])
