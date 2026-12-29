"""Shared source/version bookkeeping and durable refinement queue; no model imports."""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from pathlib import Path

from .canonical import content_hash
from .models import Provenance, ProvenanceInput


DDL = '''
CREATE TABLE IF NOT EXISTS business_membership (
 recipe_id TEXT PRIMARY KEY, classification TEXT NOT NULL, evidence TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS refinement_jobs (
 job_id TEXT PRIMARY KEY, recipe_id TEXT NOT NULL, source_asset_id TEXT NOT NULL,
 source_revision INTEGER NOT NULL, source_hash TEXT NOT NULL, input_type TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('pending','running','succeeded','failed','stale','cancelled')),
 attempts INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL DEFAULT 3,
 next_at REAL NOT NULL DEFAULT 0, lease_until REAL, owner TEXT,
 created_at REAL NOT NULL, started_at REAL, finished_at REAL, duration REAL,
 error TEXT NOT NULL DEFAULT '', model_json TEXT NOT NULL DEFAULT '{}', result_revision INTEGER,
 UNIQUE(source_asset_id,source_hash));
CREATE INDEX IF NOT EXISTS ix_refinement_queue ON refinement_jobs(state,next_at,lease_until);
CREATE TABLE IF NOT EXISTS refinement_links (
 recipe_id TEXT NOT NULL, revision INTEGER NOT NULL, source_asset_id TEXT NOT NULL,
 source_revision INTEGER NOT NULL, source_hash TEXT NOT NULL, method TEXT NOT NULL,
 candidate INTEGER NOT NULL DEFAULT 0, created_at REAL NOT NULL, model_json TEXT NOT NULL,
 PRIMARY KEY(recipe_id,revision));
CREATE TABLE IF NOT EXISTS refinement_heads (recipe_id TEXT PRIMARY KEY, revision INTEGER NOT NULL);
'''


def initialize(db):
    db.executescript(DDL)


def scope_ids(repo):
    manifest = Path(os.environ.get('COOKING_SCOPE_MANIFEST', Path(__file__).with_name('business_scope.json')))
    ids = set(json.loads(manifest.read_text(encoding='utf-8')))
    for row in repo.connection.execute('SELECT recipe_id,classification FROM business_membership'):
        if row['classification'] == 'core':
            ids.add(row['recipe_id'])
        else:
            ids.discard(row['recipe_id'])
    return ids


def in_scope(repo, recipe_id):
    return recipe_id in scope_ids(repo)


def raw_hash(env):
    return content_hash(env.payload.get('raw'))


def deleted(repo, env):
    rid = env.natural_keys['recipe_id']
    row = repo.connection.execute('SELECT deleted_at FROM recipe_metadata WHERE recipe_id=?', (rid,)).fetchone()
    archived = repo.connection.execute("SELECT 1 FROM kb_archive WHERE layer='raw' AND asset_id=? AND revision=?", (env.asset_id, env.revision.revision)).fetchone()
    return bool((row and row[0]) or archived)


def validate_refined(value, recipe_id):
    if not isinstance(value, dict) or value.get('dish_id') != recipe_id:
        raise ValueError('refined recipe identity mismatch')
    if not isinstance(value.get('name'), str) or not value['name'].strip():
        raise ValueError('refined recipe name is missing')
    if not isinstance(value.get('ingredients'), list) or not value['ingredients']:
        raise ValueError('refined ingredients must be a nonempty list')
    for item in value['ingredients']:
        if not isinstance(item, dict) or not isinstance(item.get('name'), str) or not item['name'].strip():
            raise ValueError('invalid refined ingredient')
        if item.get('category', 'ingredient') not in ('ingredient', 'seasoning'):
            raise ValueError('invalid refined ingredient category')
    if not isinstance(value.get('steps'), list) or not value['steps'] or not all(isinstance(s, str) and s.strip() for s in value['steps']):
        raise ValueError('refined steps must be a nonempty list of text')
    json.dumps(value, allow_nan=False)


def head(repo, rid):
    row = repo.connection.execute('SELECT l.* FROM refinement_links l JOIN refinement_heads h ON h.recipe_id=l.recipe_id AND h.revision=l.revision WHERE l.recipe_id=?', (rid,)).fetchone()
    if not row:
        return None
    return {**dict(row), 'value': repo.get('refined', f'refined:{rid}', row['revision']).payload}


def save_result(repo, source, value, *, method='automatic', model=None):
    rid = source.natural_keys['recipe_id']
    validate_refined(value, rid)
    old = head(repo, rid)
    candidate = method == 'recovered_unverified' or bool(old and old['method'] == 'manual' and method != 'manual')
    source_ref = ProvenanceInput('recipe', source.asset_id, source.revision.revision, source.revision.content_hash, source.revision.semantic_fingerprint)
    ref = repo.put('refined', value, natural_keys={'recipe_id': rid},
                   provenance=Provenance('refinement-' + method, '1', inputs=(source_ref,), metadata={'raw_hash': raw_hash(source), 'model': model or {}}),
                   gen_key='refinement:' + uuid.uuid4().hex)
    repo.connection.execute('INSERT INTO refinement_links VALUES(?,?,?,?,?,?,?,?,?)',
                            (rid, ref.revision, source.asset_id, source.revision.revision, raw_hash(source), method, int(candidate), time.time(), json.dumps(model or {})))
    if not candidate:
        repo.connection.execute('INSERT INTO refinement_heads VALUES(?,?) ON CONFLICT(recipe_id) DO UPDATE SET revision=excluded.revision', (rid, ref.revision))
    return ref, candidate


def recovery(repo, source):
    """Only reuse results with exact source hash and stable recipe identity."""
    rid, digest = source.natural_keys['recipe_id'], raw_hash(source)
    current = head(repo, rid)
    if current and current['source_hash'] == digest:
        return current['value'], 'registered'
    for row in repo.connection.execute('SELECT * FROM refined_recipes WHERE recipe_id=? AND source_hash=? ORDER BY revision DESC', (rid, digest)):
        value = json.loads(row['refined_json'])
        try:
            validate_refined(value, rid)
            return value, 'recovered_snapshot'
        except ValueError:
            continue
    value = source.payload.get('refined')
    if isinstance(value, dict):
        provenance = value.get('_source_provenance') or (source.payload.get('canonical') or {}).get('provenance') or {}
        if provenance.get('source_hash') == digest:
            try:
                validate_refined(value, rid)
                return value, 'recovered_embedded'
            except ValueError:
                pass
    return None, 'missing'


def unverified_history(repo, source):
    """Identify imported refinement by stable ID; do not claim proven freshness."""
    import base64
    rid = source.natural_keys['recipe_id']
    values = [source.payload['refined']] if isinstance(source.payload.get('refined'), dict) else []
    for row in repo.connection.execute("SELECT asset_id FROM assets WHERE asset_kind='artifact' AND json_extract(natural_keys,'$.recipe_id')=?", (rid,)):
        env = repo.get('artifact', row[0])
        if env.payload.get('category') != 'refined':
            continue
        try:
            values.append(json.loads(base64.b64decode(env.payload['original_file_base64']).decode('utf-8-sig')))
        except (ValueError, KeyError, UnicodeError):
            continue
    found, seen = [], set()
    for value in values:
        try:
            validate_refined(value, rid)
        except (ValueError, TypeError):
            continue
        digest = content_hash(value)
        if digest not in seen:
            seen.add(digest)
            found.append(value)
    return found


def enqueue(repo, source, *, max_attempts=3, force=False, allow_unverified=False):
    rid = source.natural_keys.get('recipe_id')
    if not rid or not in_scope(repo, rid) or deleted(repo, source) or source.payload.get('raw') is None:
        return None
    digest = raw_hash(source)
    repo.connection.execute("UPDATE refinement_jobs SET state='stale',owner=NULL,lease_until=NULL,finished_at=? WHERE source_asset_id=? AND source_hash<>? AND state IN ('pending','running','failed')", (time.time(), source.asset_id, digest))
    existing = repo.connection.execute('SELECT * FROM refinement_jobs WHERE source_asset_id=? AND source_hash=?', (source.asset_id, digest)).fetchone()
    if existing:
        active = head(repo, rid)
        if existing['state'] == 'succeeded' and existing['result_revision'] and (not active or active['source_hash'] != digest) and not (active and active['method'] == 'manual'):
            repo.connection.execute('INSERT INTO refinement_heads VALUES(?,?) ON CONFLICT(recipe_id) DO UPDATE SET revision=excluded.revision', (rid, existing['result_revision']))
        if force and existing['state'] in ('failed', 'cancelled', 'stale', 'succeeded'):
            repo.connection.execute("UPDATE refinement_jobs SET state='pending',attempts=0,next_at=0,error='',owner=NULL,lease_until=NULL,source_revision=? WHERE job_id=?", (source.revision.revision, existing['job_id']))
        return dict(repo.connection.execute('SELECT * FROM refinement_jobs WHERE job_id=?', (existing['job_id'],)).fetchone())
    if not force and not allow_unverified and unverified_history(repo, source) and recovery(repo, source)[0] is None:
        # Existing historical work needs provenance review before any paid regeneration.
        return None
    reusable, method = recovery(repo, source)
    result_revision = None
    if reusable is not None:
        if method == 'registered':
            result_revision = head(repo, rid)['revision']
        else:
            ref, _ = save_result(repo, source, reusable, method=method)
            result_revision = ref.revision
    jid, now = uuid.uuid4().hex, time.time()
    mode = 'structured_json' if isinstance(source.payload['raw'], dict) else 'text'
    repo.connection.execute('INSERT INTO refinement_jobs(job_id,recipe_id,source_asset_id,source_revision,source_hash,input_type,state,max_attempts,created_at,result_revision,finished_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                            (jid, rid, source.asset_id, source.revision.revision, digest, mode, 'succeeded' if reusable is not None else 'pending', max_attempts, now, result_revision, now if reusable is not None else None))
    return dict(repo.connection.execute('SELECT * FROM refinement_jobs WHERE job_id=?', (jid,)).fetchone())


def recipe_saved(repo, env, *, new=False):
    if env.natural_keys.get('source_variant') or env.payload.get('raw') is None:
        return
    rid = env.natural_keys.get('recipe_id')
    if new and rid and env.provenance.generator_id != 'legacy-import':
        repo.connection.execute("INSERT OR IGNORE INTO business_membership VALUES(?,'core','normal user save')", (rid,))
    if os.environ.get('COOKING_AUTO_REFINE', '1') == '1':
        enqueue(repo, env, allow_unverified=True)


def cancel_for_recipe(repo, rid):
    repo.connection.execute("UPDATE refinement_jobs SET state='cancelled',owner=NULL,lease_until=NULL,finished_at=? WHERE recipe_id=? AND state IN ('pending','running','failed')", (time.time(), rid))


def claim(repo, owner, *, lease_seconds=45, max_running=None):
    with repo.atomic():
        now = time.time()
        repo.connection.execute("UPDATE refinement_jobs SET state=CASE WHEN attempts<max_attempts THEN 'pending' ELSE 'failed' END,owner=NULL,lease_until=NULL,error='Worker interrupted; lease expired' WHERE state='running' AND lease_until<?", (now,))
        limit = max_running or int(os.environ.get('COOKING_REFINEMENT_CONCURRENCY', '2'))
        if repo.connection.execute("SELECT count(*) FROM refinement_jobs WHERE state='running'").fetchone()[0] >= limit:
            return None
        row = repo.connection.execute("SELECT * FROM refinement_jobs WHERE state='pending' AND next_at<=? AND attempts<max_attempts ORDER BY created_at LIMIT 1", (now,)).fetchone()
        if not row:
            return None
        source = repo.get('recipe', row['source_asset_id'])
        if deleted(repo, source) or not in_scope(repo, row['recipe_id']):
            repo.connection.execute("UPDATE refinement_jobs SET state='cancelled',finished_at=? WHERE job_id=?", (now, row['job_id']))
            return None
        if raw_hash(source) != row['source_hash']:
            repo.connection.execute("UPDATE refinement_jobs SET state='stale',finished_at=? WHERE job_id=?", (now, row['job_id']))
            return None
        repo.connection.execute("UPDATE refinement_jobs SET state='running',owner=?,lease_until=?,attempts=attempts+1,started_at=? WHERE job_id=?", (owner, now + lease_seconds, now, row['job_id']))
        return dict(repo.connection.execute('SELECT * FROM refinement_jobs WHERE job_id=?', (row['job_id'],)).fetchone())


def heartbeat(repo, jid, owner, lease_seconds=45):
    with repo.atomic():
        return repo.connection.execute("UPDATE refinement_jobs SET lease_until=? WHERE job_id=? AND owner=? AND state='running' AND lease_until>=?", (time.time() + lease_seconds, jid, owner, time.time())).rowcount == 1


def finish(repo, jid, owner, value=None, *, error=None, model=None):
    with repo.atomic():
        job = repo.connection.execute("SELECT * FROM refinement_jobs WHERE job_id=? AND owner=? AND state='running' AND lease_until>=?", (jid, owner, time.time())).fetchone()
        if not job:
            return False
        now, revision = time.time(), None
        source = repo.get('recipe', job['source_asset_id'])
        if deleted(repo, source) or not in_scope(repo, job['recipe_id']):
            state = 'cancelled'
        elif raw_hash(source) != job['source_hash']:
            state = 'stale'
        elif error:
            state = 'pending' if job['attempts'] < job['max_attempts'] else 'failed'
        else:
            validate_refined(value, job['recipe_id'])
            ref, _ = save_result(repo, source, value, model=model)
            revision, state = ref.revision, 'succeeded'
        # Never persist exception strings: provider errors may embed credentials.
        safe_error = ('Refinement failed: ' + re.sub('[^A-Za-z0-9_]', '', type(error).__name__)) if error else ''
        repo.connection.execute('UPDATE refinement_jobs SET state=?,error=?,result_revision=?,finished_at=?,duration=?,next_at=?,owner=NULL,lease_until=NULL,model_json=? WHERE job_id=?',
                                (state, safe_error, revision, now, now - job['started_at'], now + min(300, 2 ** job['attempts']), json.dumps(model or {}), jid))
        return True


def status(repo, source):
    rid = source.natural_keys['recipe_id']
    active = head(repo, rid)
    job = repo.connection.execute('SELECT * FROM refinement_jobs WHERE source_asset_id=? AND source_hash=? ORDER BY created_at DESC LIMIT 1', (source.asset_id, raw_hash(source))).fetchone()
    state = 'succeeded' if active and active['source_hash'] == raw_hash(source) else job['state'] if job else 'stale' if active else 'missing'
    if active and active['source_hash'] != raw_hash(source) and job and job['state'] == 'succeeded':
        state = 'stale'
    candidate = repo.connection.execute('SELECT * FROM refinement_links WHERE recipe_id=? AND candidate=1 ORDER BY revision DESC LIMIT 1', (rid,)).fetchone()
    if not active and candidate:
        active = dict(candidate)
        if not job:
            state = 'needs_review'
    return {'refinement_state': state, 'refinement_revision': active['revision'] if active else None,
            'refinement_finished_at': active['created_at'] if active else None,
            'refinement_method': active['method'] if active else None, 'refinement_source_revision': active['source_revision'] if active else None,
            'refinement_error': job['error'] if job else '', 'refinement_job_id': job['job_id'] if job else None,
            'refined_key': 'refined|refined:' + rid + '|' + str(active['revision']) if active else None}


def scan(repo, *, apply=False):
    items, counts = [], dict(total=0, completed=0, missing=0, recoverable=0, stale=0, failed=0, model_calls=0, manual=0, needs_review=0, missing_source=0)
    for rid in sorted(scope_ids(repo)):
        source = repo.latest_for_recipe(rid)['recipe']
        if source is None or deleted(repo, source):
            continue
        counts['total'] += 1
        if source.payload.get('raw') is None:
            counts['missing_source'] += 1
            items.append({'recipe_id': rid, 'category': 'missing_source'})
            continue
        info = status(repo, source)
        value, method = recovery(repo, source)
        if info['refinement_method'] == 'manual':
            counts['manual'] += 1
        candidates = unverified_history(repo, source) if value is None else []
        if candidates:
            category = 'needs_review'
        elif info['refinement_state'] == 'succeeded':
            category = 'completed'
        elif value is not None:
            category = 'recoverable'
        elif info['refinement_state'] == 'failed':
            category = 'failed'
        elif info['refinement_state'] == 'stale':
            category = 'stale'
        else:
            category = 'missing'
        counts[category] += 1
        counts['model_calls'] += int(value is None and category not in ('completed', 'needs_review'))
        items.append({'recipe_id': rid, 'asset_id': source.asset_id, 'source_revision': source.revision.revision, 'category': category, 'recovery': method, **info})
        if apply and category != 'needs_review':
            with repo.atomic():
                enqueue(repo, source, force=True)
    return {'counts': counts, 'items': items, 'dry_run': not apply, 'scope': 'evidence-based 53 ID catalog plus normal user additions; 54th identity unconfirmed'}


def restore_candidates(repo):
    restored = []
    for rid in sorted(scope_ids(repo)):
        source = repo.latest_for_recipe(rid)['recipe']
        if source is None or deleted(repo, source):
            continue
        existing = {content_hash(item['value']) for item in history(repo, rid)}
        for value in unverified_history(repo, source):
            if content_hash(value) in existing:
                continue
            with repo.atomic():
                ref, _ = save_result(repo, source, value, method='recovered_unverified')
                restored.append({'recipe_id': rid, 'revision': ref.revision, 'source_verified': False})
    return restored


def save_raw(repo, raw, *, recipe_id=None, input_type='structured_json', name='', expected_revision=None, generator='user-upload'):
    if input_type not in ('text', 'markdown', 'structured_json'):
        raise ValueError('unsupported input format')
    if input_type == 'structured_json' and (not isinstance(raw, dict) or not raw):
        raise ValueError('raw recipe must be a nonempty object')
    if input_type != 'structured_json' and (not isinstance(raw, str) or not raw.strip()):
        raise ValueError('raw text must be nonempty')
    if len(json.dumps(raw, ensure_ascii=False, allow_nan=False).encode('utf-8')) > 2 * 1024 * 1024:
        raise ValueError('raw recipe exceeds 2 MiB')
    with repo.atomic():
        current = repo.latest_for_recipe(recipe_id)['recipe'] if recipe_id else None
        if recipe_id and current is None:
            raise ValueError('Target recipe does not exist')
        if current and deleted(repo, current):
            raise ValueError('recipe is deleted')
        if recipe_id is None:
            digest = content_hash(raw)
            for rid in scope_ids(repo):
                env = repo.latest_for_recipe(rid)['recipe']
                if env and not deleted(repo, env) and raw_hash(env) == digest:
                    enqueue(repo, env)
                    return env
            recipe_id = 'dish_user_' + uuid.uuid4().hex[:16]
        if current and raw_hash(current) == content_hash(raw):
            enqueue(repo, current)
            return current
        payload = json.loads(json.dumps(current.payload)) if current else {'recipe_id': recipe_id}
        payload.update(raw=raw, name=(raw.get('name') if isinstance(raw, dict) else name) or payload.get('name') or name or recipe_id)
        ref = repo.put('recipe', payload, natural_keys={'recipe_id': recipe_id}, provenance=Provenance(generator, '1', metadata={'input_type': input_type}),
                       gen_key='raw:' + uuid.uuid4().hex, expected_revision=expected_revision,
                       status=current.revision.status if current else 'valid', hit_eligible=False)
        return repo.get('recipe', ref.asset_id, ref.revision)


def history(repo, rid):
    return [{**dict(row), 'value': repo.get('refined', 'refined:' + rid, row['revision']).payload}
            for row in repo.connection.execute('SELECT * FROM refinement_links WHERE recipe_id=? ORDER BY revision DESC', (rid,))]


def adopt(repo, rid, revision):
    with repo.atomic():
        row = repo.connection.execute('SELECT * FROM refinement_links WHERE recipe_id=? AND revision=?', (rid, revision)).fetchone()
        if row is None:
            raise ValueError('refined revision not found')
        source = repo.get('recipe', row['source_asset_id'])
        if deleted(repo, source) or row['source_hash'] != raw_hash(source):
            raise ValueError('candidate source changed; cannot adopt')
        repo.connection.execute('INSERT INTO refinement_heads VALUES(?,?) ON CONFLICT(recipe_id) DO UPDATE SET revision=excluded.revision', (rid, revision))
        # Explicit adoption is a human decision, protected from subsequent auto replacement.
        repo.connection.execute("UPDATE refinement_links SET candidate=0,method='manual' WHERE recipe_id=? AND revision=?", (rid, revision))
        return head(repo, rid)


def dashboard(repo):
    counts = dict(total=0, succeeded=0, pending=0, running=0, failed=0, stale=0, missing=0, cancelled=0, needs_review=0)
    for rid in scope_ids(repo):
        source = repo.latest_for_recipe(rid)['recipe']
        if source is None or source.payload.get('raw') is None or deleted(repo, source):
            continue
        counts['total'] += 1
        counts[status(repo, source)['refinement_state']] += 1
    counts['completion_rate'] = round(counts['succeeded'] / counts['total'] * 100, 2) if counts['total'] else 0
    counts['scope_note'] = '53 catalog IDs plus new uploads; additional historical candidate needs confirmation'
    return counts
