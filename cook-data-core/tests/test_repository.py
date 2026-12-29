from pathlib import Path

from cook_data_core import SQLiteAssetRepository
from cook_data_core.models import Provenance


def test_repository_creates_and_reads_revision(tmp_path: Path):
    with SQLiteAssetRepository(tmp_path / "registry.sqlite3", tmp_path / "assets") as repo:
        ref = repo.put("recipe", {"recipe_id": "dish_test", "name": "测试"}, natural_keys={"recipe_id": "dish_test"}, provenance=Provenance("test", "1"), gen_key="test:1")
        assert ref.revision == 1
        assert repo.get("recipe", ref.asset_id).payload["name"] == "测试"


def test_repository_does_not_duplicate_same_generation(tmp_path: Path):
    with SQLiteAssetRepository(tmp_path / "registry.sqlite3", tmp_path / "assets") as repo:
        body = {"recipe_id": "dish_test", "name": "测试"}
        first = repo.put("recipe", body, natural_keys={"recipe_id": "dish_test"}, provenance=Provenance("test", "1"), gen_key="test:1")
        second = repo.put("recipe", body, natural_keys={"recipe_id": "dish_test"}, provenance=Provenance("test", "1"), gen_key="test:1")
        assert second.revision == first.revision
