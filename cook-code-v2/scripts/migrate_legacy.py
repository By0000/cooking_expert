"""Usage: python scripts/migrate_legacy.py --source D:/work/cooking-code"""
import argparse
from pathlib import Path

from cooking.infra.legacy_migration import run


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Import legacy data without model or network calls")
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--database", type=Path, default=root / "var/graph-demo/registry.sqlite3")
    parser.add_argument("--blobs", type=Path, default=root / "var/graph-demo/assets")
    parser.add_argument("--audit", type=Path, default=root / "var/migration/v2-10-manifest.json")
    args = parser.parse_args()
    result = run(args.source, args.database, args.blobs, args.audit)
    print({"recipes_identified": result["recipes_identified"], "counts": result["counts"], "issues": len(result["issues"]), "backup": result["backup"]})
