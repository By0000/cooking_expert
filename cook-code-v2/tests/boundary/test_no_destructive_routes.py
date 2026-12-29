from pathlib import Path


def test_api_entrypoint_exposes_no_destructive_routes() -> None:
    root = Path(__file__).resolve().parents[2]
    api_sources = list((root / "src" / "apps" / "api").rglob("*.py"))
    source = "\n".join(path.read_text(encoding="utf-8") for path in api_sources)
    assert "@app.delete" not in source
    assert "@router.delete" not in source
    assert "add_api_route(" not in source
    assert "clear" not in source.lower()
    assert "switch" not in source.lower()
