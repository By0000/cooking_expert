"""Read-only device naming audit. Run from any directory with Python 3.11+."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
from urllib.parse import urlencode, quote
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cook-data-core/src"))
from cook_data_core.devices import DEVICES, display_name

EXPECTED = {d.device_id: d.display_name for d in DEVICES}
# Standalone adapter keys are protocol tokens. Scan mixed-case UI prose and
# compound aliases while ignoring generic cooking words used independently.
aliases = {a for d in DEVICES for a in d.legacy_aliases} - {"明火", "机械臂", "美的"}
legacy = re.compile(r"(?<![a-zA-Z_])(?:" + "|".join(map(re.escape, sorted(aliases, key=len, reverse=True))) + r")(?![a-zA-Z_])")


def check_sources():
    findings = []
    for path in [ROOT / "README.md", *(p for folder in (
            "cook-code-v2/src", "cook-code-v2/frontend/src", "cook-code-v2/config",
            "cook-data-core/src", "cook-database/src", "cook-database/backend",
            "docs", "cook-database/docs", "cook-code-v2/docs/integration",
            "cook-code-v2/docs/codex-kb") for p in (ROOT / folder).rglob("*")),
            *ROOT.glob("cook-*/README.md")]:
        if path.suffix not in {".js", ".jsx", ".ts", ".tsx", ".py", ".md", ".html", ".toml", ".yaml", ".yml", ".json"}:
            continue
        if path == ROOT / "cook-data-core/src/cook_data_core/devices.py":
            continue
        if path.name in {"DEVICE-NAMING.md", "DEVICE-NAMING-REPORT.md",
                         "PROGRESS.md", "SCREENSHOTS.md", "KB-REVIEW.md"}:
            continue
        if path.parent == ROOT / "docs" and path.suffix == ".json":
            continue  # frozen migration evidence
        for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            if path.name == "CODEX-COOKINGSYSTEM.md" and "基线为报告快照" in line:
                continue
            if path.suffix == ".py" and line.strip().startswith(('"""', "#")):
                continue
            line = re.sub(r"\\u([a-fA-F0-9]{4})", lambda m: chr(int(m[1], 16)), line)
            for name in EXPECTED.values():
                line = line.replace(name, "")
            if match := legacy.search(line):
                findings.append(f"{path.relative_to(ROOT)}:{number} {match[0]}")
    if findings:
        raise SystemExit("\n".join(findings))
    print("UI source scan OK")


def snapshot(root):
    uri = (root / "registry.sqlite3").resolve().as_uri() + "?mode=ro"
    db = sqlite3.connect(uri, uri=True)
    try:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        result = {}
        for table in ("assets", "revisions", "edges", "graph_projections", "execution_tasks"):
            rows = sorted(map(repr, db.execute(f"SELECT * FROM {table}")))
            result[table] = (len(rows), hashlib.sha256(json.dumps(rows).encode()).hexdigest())
        counts = Counter()
        for (keys,) in db.execute("SELECT natural_keys FROM assets WHERE asset_kind='artifact'"):
            did = json.loads(keys).get("device_id")
            if did and did != "structured_graph":
                counts[did] += 1
        print(root, "dry-run, writes=0", {k: v[0] for k, v in result.items()})
        for did, n in sorted(counts.items()):
            print(did, display_name(did), n)
        files = {}
        fields = Counter()
        def inspect(obj):
            for key in ("device_name", "deviceName", "device_type", "device_id", "deviceId"):
                if key in obj:
                    fields[key, str(obj[key])[:65]] += 1
            return obj
        for f in (root / "assets").rglob("*.json"):
            content = f.read_bytes()
            files[f.relative_to(root)] = hashlib.sha256(content).digest()
            json.loads(content, object_hook=inspect)
        device_files = db.execute("""
            SELECT blob_path FROM revisions JOIN assets USING(asset_id)
            WHERE asset_kind='artifact' AND json_extract(natural_keys, '$.device_id') IS NOT NULL
        """).fetchall()
        for (path,) in device_files:
            assert Path("assets") / path in files, path
        print("Device revisions", len(device_files), "JSON", len(files), fields.most_common(15))
        return result, files
    finally:
        db.close()


def api(port, route, **params):
    with urlopen(f"http://127.0.0.1:{port}/api/{route}?" + urlencode(params), timeout=30) as response:
        return json.load(response)


def records(port, **params):
    items = []
    page = 1
    while True:
        batch = api(port, "kb/records", layer="device", page_size=100, page=page, **params)
        items.extend(batch["items"])
        if len(items) == batch["total"]:
            return items
        assert batch["items"] and len(items) < batch["total"]
        page += 1


def check_api(port):
    catalogue = api(port, "devices")["devices"]
    assert {k: v["display_name"] for k, v in catalogue.items()} == EXPECTED
    rows = records(port)
    counts = Counter(r["device_id"] for r in rows)
    for d in DEVICES:
        for field, value in [("device_id", d.device_id), ("q", d.legacy_aliases[0])]:
            page = records(port, **{field: value})
            assert len(page) == counts[d.device_id] > 0
            assert all(x["device_id"] == d.device_id and x["display_name"] == d.display_name for x in page)
    for item in rows:
        name = display_name(item["device_id"])
        detail = api(port, "kb/records/" + quote(item["key"], safe=""))
        assert detail["summary"]["display_name"] == name
        assert detail["graph"]["nodes"] and detail["graph"]["display_name"] == name
    assert not api(port, "devices", q="device-arm-a")["devices"]
    print(port, counts)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", action="store_true")
    parser.add_argument("--dry-run", type=Path)
    parser.add_argument("--compare", type=Path)
    args = parser.parse_args()
    check_sources()
    if args.api:
        expert_db = Path(api(8003, "config/status")["asset_store"]["database"])
        management_root = Path(api(8004, "health")["data_root"])
        assert expert_db.resolve() == (management_root / "registry.sqlite3").resolve()
        if args.compare:
            assert management_root.resolve() == args.compare.resolve()
        assert check_api(8003) == check_api(8004)
    if args.dry_run:
        before = snapshot(args.dry_run)
        if args.compare:
            assert before == snapshot(args.compare), "registry or asset mismatch"
            print("Registry and JSON match")
