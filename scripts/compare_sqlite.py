from __future__ import annotations
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def snapshot(path: Path) -> dict:
    conn = sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        tables = []
        for row in conn.execute("SELECT name,sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"):
            name = row["name"]
            tables.append({"name": name, "sql": row["sql"], "rows": [dict(r) for r in conn.execute(f'SELECT rowid,* FROM "{name}" ORDER BY rowid')]})
        return {"sha256": sha(path), "bytes": path.stat().st_size, "quick_check": conn.execute("PRAGMA quick_check").fetchone()[0], "foreign_key_errors": [dict(r) for r in conn.execute("PRAGMA foreign_key_check")], "tables": tables}
    finally:
        conn.close()

def main() -> int:
    if len(sys.argv) != 3:
        return 2
    try:
        left, right = snapshot(Path(sys.argv[1])), snapshot(Path(sys.argv[2]))
    except Exception as exc:
        print(json.dumps({"status": "incomplete", "error": repr(exc)}, ensure_ascii=False, indent=2))
        return 2
    lm = {x["name"]: x for x in left["tables"]}; rm = {x["name"]: x for x in right["tables"]}
    differences = []
    for name in sorted(set(lm) | set(rm)):
        if name not in lm or name not in rm:
            differences.append(f"table:{name}")
        elif lm[name]["sql"] != rm[name]["sql"]:
            differences.append(f"sql:{name}")
        elif lm[name]["rows"] != rm[name]["rows"]:
            differences.append(f"rows:{name}")
    if left["quick_check"] != "ok" or right["quick_check"] != "ok" or left["foreign_key_errors"] or right["foreign_key_errors"]:
        differences.append("integrity")
    result = {"status": "identical" if not differences else "different", "exit_code": 0 if not differences else 1, "source": {k: left[k] for k in ("sha256", "bytes", "quick_check", "foreign_key_errors")}, "target": {k: right[k] for k in ("sha256", "bytes", "quick_check", "foreign_key_errors")}, "differences": differences, "table_counts": {n: {"source": len(lm.get(n, {}).get("rows", [])), "target": len(rm.get(n, {}).get("rows", []))} for n in sorted(set(lm) | set(rm))}}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result["exit_code"]

if __name__ == "__main__":
    raise SystemExit(main())
