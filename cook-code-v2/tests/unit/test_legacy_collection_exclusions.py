import json

from cooking.infra.asset_store import AssetStore
from cooking.infra.legacy_migration import LegacyImporter
from cooking.infra.registry import SQLiteAssetRepository


def test_only_frontend_recipes_imported(tmp_path):
    source = tmp_path / "source"
    root = source / "菜谱执行函数整理"
    single = root / "前端导入/CulinaryMaster/单菜.json"
    single.parent.mkdir(parents=True)
    dish = dict(dishId="dish_单菜", name="单菜", ingredients=[], steps=[])
    single.write_text(json.dumps(dish), encoding="utf8")
    (root / "机械臂函数执行.json").write_text(json.dumps({"dishes": [dish]}), encoding="utf8")
    (root / "菜谱文件.json").write_text(json.dumps([dish]), encoding="utf8")
    with SQLiteAssetRepository(tmp_path / "db", tmp_path / "assets") as repo:
        importer = LegacyImporter(source, AssetStore(repo))
        importer.discover()
        assert [r["category"] for r in importer.records] == ["frontend_recipe"]
        assert {i["source"]["path"] for i in importer.issues
                if i["reason"] == "excluded_collection_source"} == {
            "菜谱执行函数整理/机械臂函数执行.json", "菜谱执行函数整理/菜谱文件.json"}
