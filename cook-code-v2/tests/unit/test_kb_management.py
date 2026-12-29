from pathlib import Path
import shutil

from cooking.domain.assets.envelope import Provenance
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry import SQLiteAssetRepository
from cooking.kb.service import KnowledgeBaseService


def test_kb_lists_details_and_restores_refined_asset():
    root = Path("var") / "kb-unit-isolated"
    shutil.rmtree(root, ignore_errors=True)
    repo = SQLiteAssetRepository(root / "registry.sqlite3", root / "assets")
    try:
        repo.put("recipe", {"recipe_id": "dish_kb", "name": "知识库测试", "raw": "raw", "refined": {"name": "知识库测试", "ingredients": [], "steps": []}},
                 natural_keys={"recipe_id": "dish_kb"}, provenance=Provenance("test", "1"), gen_key="test:recipe")
        kb = KnowledgeBaseService(AssetStore(repo))
        listed = kb.list("refined")
        assert listed["total"] == 1
        key = listed["items"][0]["key"]
        assert kb.detail(key)["payload"]["name"] == "知识库测试"
        kb.archive(key, 1, "test")
        assert kb.list("refined")["total"] == 0
        assert kb.list("refined", state="archived")["total"] == 1
        kb.restore(key)
        assert kb.list("refined")["total"] == 1
        assert repo.connection.execute("SELECT count(*) FROM kb_events").fetchone()[0] == 2
    finally:
        repo.close()
        shutil.rmtree(root, ignore_errors=True)
