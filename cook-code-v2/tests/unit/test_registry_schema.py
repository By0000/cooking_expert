import sqlite3
from pathlib import Path


def test_registry_ddl_creates_current_tables_and_integrity() -> None:
    root = Path(__file__).resolve().parents[2]
    ddl = (root / "src" / "cooking" / "infra" / "registry" / "schema.sql").read_text(encoding="utf-8")
    connection = sqlite3.connect(":memory:")
    connection.executescript(ddl)
    tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {
        "assets", "revisions", "generations", "graph_projections", "edges", "video_recipe_link", "generation_attempts",
        "recipe_metadata", "reviews", "review_events", "refined_recipes", "execution_tasks", "execution_task_events",
        "recipe_identity_tags", "kb_archive", "kb_events", "sqlite_sequence",
    } <= tables
    assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    revision_columns = {row[1] for row in connection.execute("PRAGMA table_info(revisions)")}
    assert "semantic_fingerprint" in revision_columns
    indexes = {row[1] for row in connection.execute("PRAGMA index_list(revisions)")}
    assert "ix_rev_semantic" in indexes
    assert {row[1] for row in connection.execute("PRAGMA index_list(kb_archive)")} >= {"ix_kb_archive_asset"}
    assert {row[1] for row in connection.execute("PRAGMA index_list(kb_events)")} >= {"ix_kb_events_asset"}
    projection_columns = {row[1] for row in connection.execute("PRAGMA table_info(graph_projections)")}
    assert projection_columns
    edge_sql = connection.execute("SELECT sql FROM sqlite_master WHERE name='edges'").fetchone()[0]
    assert "process_to_graph" not in edge_sql
    with __import__("pytest").raises(sqlite3.IntegrityError):
        connection.execute("INSERT INTO edges VALUES ('a', 1, 'b', 1, 'process_to_graph', 'now')")
