from storage.midea_function_mapper import build_midea_workflow, generate_midea_json_text


def test_build_midea_workflow_extracts_parameters_and_human_steps():
    graph = {
        "dish": {"dish_id": "dish01", "name": "清蒸鲈鱼"},
        "phases": [{"ord": 1, "name": "烹饪阶段"}],
        "abstracts": {"1": [{"name": "蒸制"}]},
        "steps": {
            "dish01_ph1_ab0": [
                {"step_id": "s1", "name": "蒸锅预热至100℃", "actions": ["预热"]},
                {"step_id": "s2", "name": "蒸制8分钟", "actions": ["蒸制"]},
                {"step_id": "s3", "name": "取出装盘", "actions": ["取出"]},
            ]
        },
    }

    result = build_midea_workflow(graph)

    assert result["device_type"] == "steam_roast"
    assert [step["action"] for step in result["cooking_workflow"]] == ["PREHEAT", "COOK", "OPERATOR_CONFIRM"]
    assert result["cooking_workflow"][0]["parameters"]["temperature_c"] == 100
    assert result["cooking_workflow"][1]["parameters"]["duration_seconds"] == 480
    assert result["cooking_workflow"][2]["executor"] == "HUMAN"
    assert '"cooking_workflow"' in generate_midea_json_text(result)
