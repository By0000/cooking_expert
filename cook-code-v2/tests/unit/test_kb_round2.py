from pathlib import Path
import shutil

import pytest

from cooking.infra.asset_store import AssetStore
from cooking.infra.registry import SQLiteAssetRepository
from cooking.kb.service import KBError, KnowledgeBaseService


@pytest.fixture()
def isolated_kb(tmp_path):
    source = Path("var/graph-demo")
    db = tmp_path / "registry.sqlite3"
    assets = tmp_path / "assets"
    shutil.copy2(source / "registry.sqlite3", db)
    shutil.copytree(source / "assets", assets)
    repo = SQLiteAssetRepository(db, assets)
    yield KnowledgeBaseService(AssetStore(repo)), repo
    repo.close()


def test_graphs_have_real_nodes_edges_and_revision_edit_isolated(isolated_kb):
    kb, repo = isolated_kb
    task_count = repo.connection.execute("SELECT count(*) FROM execution_tasks").fetchone()[0]
    process = kb.list("process", page_size=1)["items"][0]
    process_detail = kb.detail(process["key"])
    assert len(process_detail["graph"]["nodes"]) > 1
    assert len(process_detail["graph"]["edges"]) > 0
    node = process_detail["graph"]["nodes"][1]
    saved = kb.edit(process["key"], process["revision"], {"function_id": node["id"]}, {"description": "round2 edit"}, "test")
    assert saved["revision"] == process["revision"] + 1
    assert kb.detail(saved["key"])["graph"]["nodes"][1]["params"]["description"] == "round2 edit"
    device_rows = kb.list("device", recipe_id=process["recipe_id"], page_size=100)["items"]
    assert len(device_rows) >= 2
    assert any(item["source_status"] == "stale" for item in device_rows)
    first, second = device_rows[0], device_rows[1]
    first_detail = kb.detail(first["key"])
    editable = next(item for item in first_detail["graph"]["nodes"] if item.get("editable"))
    saved_device = kb.edit(first["key"], first["revision"], {"index": editable["index"]}, {"value": editable["raw"]}, "test")
    assert saved_device["revision"] > first["revision"]
    assert kb.detail(second["key"])["summary"]["revision"] == second["revision"]
    assert repo.connection.execute("SELECT count(*) FROM execution_tasks").fetchone()[0] == task_count


def test_midea_workflow_is_graphable_and_uses_independent_revision(isolated_kb):
    kb, _ = isolated_kb
    rows = [row for row in kb.list("device", page_size=100)["items"] if row["device_id"] == "midea_steam_roast"]
    if not rows:
        pytest.skip("isolated fixture has no Midea artifact")
    row = rows[0]
    detail = kb.detail(row["key"])
    assert detail["graph"]["type"] == "device"
    assert detail["graph"]["nodes"] and detail["graph"]["edges"]
    editable = detail["graph"]["nodes"][0]
    if isinstance(editable["raw"], dict):
        value = {"instruction": editable["raw"].get("instruction", "") + " round2"}
        saved = kb.edit(row["key"], row["revision"], {"index": editable["index"]}, {"value": value}, "test")
        assert saved["revision"] > row["revision"]


def test_archive_restore_and_active_task_protection(isolated_kb):
    kb, repo = isolated_kb
    process = kb.list("process", page_size=1)["items"][0]
    archived = kb.archive(process["key"], process["revision"], "round2 archive")
    assert kb.list("process")["total"] < kb.list("process", state="all")["total"]
    kb.restore(archived["key"])
    assert any(row["asset_id"] == process["asset_id"] for row in kb.list("process")["items"])
    repo.connection.execute("INSERT INTO execution_tasks(task_id,recipe_id,device_id,process_asset_id,process_revision,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)", ("round2-task", process["recipe_id"], "btbu_robot", process["asset_id"], process["revision"], "prepared", "now", "now"))
    repo.connection.commit()
    with pytest.raises(KBError, match="活动任务"):
        kb.archive(process["key"], process["revision"], "blocked")


def test_pagination_filter_is_stable_and_schema_migration_is_idempotent(isolated_kb):
    kb, repo = isolated_kb
    first = kb.list("device", page=1, page_size=2)
    second = kb.list("device", page=2, page_size=2)
    assert first["total"] == second["total"]
    assert {item["key"] for item in first["items"]}.isdisjoint({item["key"] for item in second["items"]})
    assert kb.list("device", device_id="btbu_robot")["total"] > 0
    KnowledgeBaseService(AssetStore(repo))
    assert repo.connection.execute("SELECT count(*) FROM kb_archive").fetchone()[0] == 0
