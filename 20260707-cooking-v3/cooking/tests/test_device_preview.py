import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import auto_recipe_service


class FakeMideaMapper:
    @staticmethod
    def build_midea_workflow(final_json):
        return {"recipe_name": final_json["dish"]["name"], "cooking_workflow": [], "warnings": []}

    @staticmethod
    def generate_midea_json_text(workflow):
        return '{"device_type":"steam_roast"}'


def test_device_preview_supports_midea_and_legacy_robot_alias():
    graph = {"dish": {"dish_id": "dish1", "name": "清蒸鲈鱼"}}
    with patch.object(auto_recipe_service, "get_output", return_value=graph), patch.object(
        auto_recipe_service, "_module", return_value=FakeMideaMapper
    ):
        midea = auto_recipe_service.build_device_preview("dish1.json", "steam_roast")
        assert midea["device_type"] == "steam_roast"
        assert midea["text"] == '{"device_type":"steam_roast"}'

    with patch.object(auto_recipe_service, "build_device_preview", return_value={"device_type": "robot"}) as preview:
        assert auto_recipe_service.build_robot_preview("dish1.json")["device_type"] == "robot"
        preview.assert_called_once_with("dish1.json", "robot")
