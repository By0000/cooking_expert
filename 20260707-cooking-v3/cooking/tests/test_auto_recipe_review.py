import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import auto_recipe_service
import server


class AutoRecipeReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.review_dir = Path(self.temp_dir.name)
        self.review_path = self.review_dir / "dish_test_review.json"
        self.review_path.write_text(
            json.dumps(
                {
                    "dish_id": "dish_test",
                    "status": "pending_review",
                    "recipe": {"dish_id": "dish_test", "name": "测试菜谱"},
                    "structured": {"phases": []},
                    "issues": [{"stage": "coverage", "message": "缺少阶段"}],
                    "resolution": {"note": ""},
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        self.review_patch = patch.object(auto_recipe_service, "AUTO_REVIEW_DIR", self.review_dir)
        self.review_patch.start()

    def tearDown(self):
        self.review_patch.stop()
        self.temp_dir.cleanup()

    def test_review_can_be_read_and_modified_without_approval(self):
        detail = auto_recipe_service.get_review_detail("dish_test")
        self.assertEqual(detail["issues"][0]["message"], "缺少阶段")

        updated = auto_recipe_service.update_review(
            "dish_test", {"phases": [{"name": "装盘", "ord": 3}]}, "已补充"
        )

        self.assertEqual(updated["status"], "pending_review")
        self.assertEqual(updated["structured"]["phases"][0]["ord"], 3)
        self.assertEqual(updated["resolution"]["note"], "已补充")

    def test_approval_preserves_review_context_and_marks_resolved(self):
        approved = auto_recipe_service.approve_review(
            "dish_test", {"phases": [{"name": "装盘", "ord": 3}]}
        )

        self.assertEqual(approved["status"], "resolved")
        self.assertEqual(approved["recipe"]["name"], "测试菜谱")
        self.assertEqual(len(approved["issues"]), 1)

    def test_invalid_review_id_and_structured_value_are_rejected(self):
        with self.assertRaises(ValueError):
            auto_recipe_service.get_review_detail("../dish_test")
        with self.assertRaises(ValueError):
            auto_recipe_service.update_review("dish_test", [])

    def test_review_endpoints_use_service_contract(self):
        original_get = server.get_auto_recipe_review
        original_update = server.update_auto_recipe_review
        original_approve = server.approve_auto_recipe_review
        server.get_auto_recipe_review = lambda dish_id: {"dish_id": dish_id}
        server.update_auto_recipe_review = lambda dish_id, structured, note: {
            "dish_id": dish_id,
            "structured": structured,
            "note": note,
        }
        server.approve_auto_recipe_review = lambda dish_id, structured, note: {
            "dish_id": dish_id,
            "status": "resolved",
        }
        try:
            detail = asyncio.run(server.api_auto_recipe_review("dish_test"))
            saved = asyncio.run(
                server.api_auto_recipe_review_save(
                    "dish_test", {"structured": {"phases": []}, "note": "save"}
                )
            )
            approved = asyncio.run(
                server.api_auto_recipe_review_approve(
                    "dish_test", {"structured": {"phases": []}}
                )
            )
        finally:
            server.get_auto_recipe_review = original_get
            server.update_auto_recipe_review = original_update
            server.approve_auto_recipe_review = original_approve

        self.assertEqual(detail["dish_id"], "dish_test")
        self.assertEqual(saved["note"], "save")
        self.assertEqual(approved["status"], "resolved")


if __name__ == "__main__":
    unittest.main()
