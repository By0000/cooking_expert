from __future__ import annotations

import ast
from pathlib import Path
import sys
import tomllib


ROOT = Path.cwd().resolve()
IMPORT_TO_DISTRIBUTION = {"jsonschema": "jsonschema", "httpx": "httpx"}


def main() -> int:
    if not (ROOT / "pyproject.toml").is_file():
        raise SystemExit("run this check from the project root containing pyproject.toml")
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    declared = {item.split("[", 1)[0].split("<", 1)[0].split(">", 1)[0].split("=", 1)[0].strip().lower().replace("_", "-") for item in project["project"].get("dependencies", [])}
    imported: set[str] = set()
    for path in (ROOT / "src").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".", 1)[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                imported.add(node.module.split(".", 1)[0])
    stdlib = set(sys.stdlib_module_names)
    third_party = {IMPORT_TO_DISTRIBUTION.get(name, name).lower().replace("_", "-") for name in imported - stdlib - {"cooking", "apps"}}
    missing = sorted(third_party - declared)
    if missing:
        raise SystemExit("undeclared runtime dependencies: " + ", ".join(missing))
    print("runtime dependency declarations complete:", ", ".join(sorted(third_party)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
