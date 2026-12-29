from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
    return found


def _in_package(path: Path, package: str) -> list[Path]:
    base = SRC.joinpath(*package.split("."))
    return list(base.rglob("*.py")) if base.exists() else []


def test_b01_compiler_does_not_depend_on_devices_graph_apps_or_fastapi() -> None:
    forbidden = ("cooking.devices", "cooking.graph", "cooking.infra.registry", "apps", "fastapi")
    for path in _in_package(SRC, "cooking.compiler"):
        assert not any(name == prefix or name.startswith(prefix + ".") for name in _imports(path) for prefix in forbidden), path


def test_b02_process_does_not_depend_on_devices_or_graph() -> None:
    for path in _in_package(SRC, "cooking.process"):
        assert not any(name == prefix or name.startswith(prefix + ".") for name in _imports(path) for prefix in ("cooking.devices", "cooking.graph")), path


def test_b03_devices_do_not_depend_on_compiler_or_graph() -> None:
    for path in _in_package(SRC, "cooking.devices"):
        assert not any(name == prefix or name.startswith(prefix + ".") for name in _imports(path) for prefix in ("cooking.compiler", "cooking.graph")), path


def test_b04_graph_does_not_depend_on_compiler_or_devices() -> None:
    for path in _in_package(SRC, "cooking.graph"):
        assert not any(name == prefix or name.startswith(prefix + ".") for name in _imports(path) for prefix in ("cooking.compiler", "cooking.devices")), path


def test_b05_agent_does_not_depend_on_application_services() -> None:
    for path in _in_package(SRC, "cooking.agent"):
        assert not any(name == "cooking.app" or name.startswith("cooking.app.") for name in _imports(path)), path


def test_devices_and_graph_packages_are_implemented_without_agent() -> None:
    assert _in_package(SRC, "cooking.devices")
    assert _in_package(SRC, "cooking.graph")
    assert not _in_package(SRC, "cooking.agent")


def test_b06_domain_library_does_not_import_transport_apps() -> None:
    for path in _in_package(SRC, "cooking"):
        assert not any(name == "apps" or name.startswith("apps.") for name in _imports(path)), path


def test_b07_no_data_path_literals_outside_artifacts() -> None:
    for path in _in_package(SRC, "cooking"):
        if path.parts[-2] == "artifacts":
            continue
        source = path.read_text(encoding="utf-8")
        assert '"data/' not in source and "'data/" not in source, path


def test_b08_registry_contract_has_no_infra_back_reference() -> None:
    for path in _in_package(SRC, "cooking.domain"):
        assert not any(name == "cooking.infra" or name.startswith("cooking.infra.") for name in _imports(path)), path


def test_no_sys_path_injection_or_parent_index_root_discovery() -> None:
    for path in SRC.rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert "sys.path" not in source, path
        assert "parents[" not in source, path


def test_no_long_prompt_literals_in_python_sources() -> None:
    for path in SRC.rglob("*.py"):
        if "config" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                assert len(node.value) <= 200, (path, node.lineno, len(node.value))
