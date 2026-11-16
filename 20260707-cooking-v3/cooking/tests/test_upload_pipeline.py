import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import auto_recipe_service


class UploadPipelineTests(unittest.TestCase):
    def test_upload_runs_refinement_and_returns_refined_artifact(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            input_dir = root / "input"
            refined_path = root / "refined" / "dish_recipe_refined.json"
            refined_path.parent.mkdir(parents=True)
            refined_path.write_text('{"dish_id":"dish_recipe","name":"Recipe","steps":["step"]}', encoding="utf-8")

            class FakeRunner:
                def prepare_refined_recipe(self, **kwargs):
                    self.kwargs = kwargs
                    return {"status": "refined", "dish_id": "dish_recipe", "refined_path": str(refined_path)}

            fake_runner = FakeRunner()
            with patch.object(auto_recipe_service, "AUTO_INPUT_DIR", input_dir), patch.object(
                auto_recipe_service, "_module", return_value=fake_runner
            ):
                result = auto_recipe_service.stage_uploaded_recipe("recipe.txt", "recipe body".encode())

            self.assertEqual((input_dir / "recipe.txt").read_text(encoding="utf-8"), "recipe body")

        self.assertEqual(result["status"], "refined")
        self.assertEqual(result["input_type"], "text")
        self.assertEqual(result["refined_filename"], "dish_recipe_refined.json")
        self.assertEqual(fake_runner.kwargs["input_type"], "text")

    def test_input_type_is_derived_from_uploaded_suffix(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            class FakeRunner:
                def prepare_refined_recipe(self, **kwargs):
                    path = Path(temp_dir) / "refined.json"
                    path.write_text('{"dish_id":"dish","steps":["step"]}', encoding="utf-8")
                    return {"status": "refined", "refined_path": str(path)}

            with patch.object(auto_recipe_service, "AUTO_INPUT_DIR", Path(temp_dir)), patch.object(
                auto_recipe_service, "_module", return_value=FakeRunner()
            ):
                markdown = auto_recipe_service.stage_uploaded_recipe("recipe.md", b"# Recipe")
                structured = auto_recipe_service.stage_uploaded_recipe("recipe.json", b"{}")

        self.assertEqual(markdown["input_type"], "markdown")
        self.assertEqual(structured["input_type"], "structured_json")

    def test_rejects_unsupported_or_unsafe_filename(self):
        with self.assertRaises(ValueError):
            auto_recipe_service.stage_uploaded_recipe("../recipe.txt", b"x")
        with self.assertRaises(ValueError):
            auto_recipe_service.stage_uploaded_recipe("recipe.pdf", b"x")


if __name__ == "__main__":
    unittest.main()
