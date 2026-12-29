"""Append-only refinement snapshots, committed before downstream compilation."""
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
import json


def save_refined_snapshot(repo, recipe_id, refined, provenance, source_hash):
    provenance = asdict(provenance) if is_dataclass(provenance) else provenance
    with repo.atomic():
        revision = repo.connection.execute('SELECT coalesce(max(revision),0)+1 FROM refined_recipes WHERE recipe_id=?', (recipe_id,)).fetchone()[0]
        repo.connection.execute('INSERT INTO refined_recipes(recipe_id,revision,refined_json,source_hash,provenance_json,created_at) VALUES(?,?,?,?,?,?)',
                                (recipe_id, revision, json.dumps(refined, ensure_ascii=False, allow_nan=False), source_hash,
                                 json.dumps(provenance, ensure_ascii=False, allow_nan=False), datetime.now(timezone.utc).isoformat()))
        return latest_refined(repo, recipe_id)


def latest_refined(repo, recipe_id):
    row = repo.connection.execute('SELECT * FROM refined_recipes WHERE recipe_id=? ORDER BY revision DESC LIMIT 1', (recipe_id,)).fetchone()
    return {"recipe_id": recipe_id, "revision": row['revision'], "refined": json.loads(row['refined_json']),
            "provenance": json.loads(row['provenance_json']), "source_hash": row['source_hash'], "created_at": row['created_at']} if row else None
