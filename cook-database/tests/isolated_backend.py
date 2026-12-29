"""Test harness for the EXISTING FastAPI app; never a production backend.

All writes use a newly created TemporaryDirectory, deterministic fixture outputs,
and original repository/services. No running database or model is accessed.
"""
import copy
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

EXPERT = Path(os.environ.get('CKBMS_EXPERT_ROOT', r'D:\work\cook-code-v2')).resolve()
sys.path.insert(0, str(EXPERT / 'src'))
from cooking.cdm.types import Provenance as CDMProvenance, ProvenanceStage
from cooking.cdm.canonical import canonical_dict
from cooking.compiler.canonicalize import to_canonical
from cooking.compiler.pipeline import CompileResult
from cooking.domain.assets.envelope import Provenance, ProvenanceInput
from cooking.infra.registry import SQLiteAssetRepository
from cooking.infra.asset_store import AssetStore
from cooking.infra.canonical import content_hash
from cooking.recipes.service import RecipeService
from cooking.devices.midea import translate as midea
from cooking.devices.openfire import translate as openfire
from cooking.process.validator import validate_standard_process
from cooking.process.builder import build_skeleton
from cooking.compiler.constants import PHASE_DEFINITIONS
from apps.api import main

ROOT = tempfile.TemporaryDirectory(prefix='ckbms-http-')
DB = Path(ROOT.name) / 'registry.sqlite3'
BLOBS = Path(ROOT.name) / 'assets'
BASELINE = EXPERT / 'tests/golden/baseline/standard_process'
fixture = next(path for path in sorted(BASELINE.glob('*/expected_standard_process.json')) if path.parent.name.endswith('\u9178\u8fa3\u571f\u8c46\u8089\u4e1d'))
BASE_PROCESS = json.loads(fixture.read_text(encoding='utf-8'))
BASE_SOURCE = json.loads((fixture.parent / 'source_graph.json').read_text(encoding='utf-8'))

def documents(rid, name, raw, refined=None):
    old = BASE_PROCESS['dish_id']
    proc = json.loads(json.dumps(BASE_PROCESS, ensure_ascii=False).replace(old, rid))
    source = json.loads(json.dumps(BASE_SOURCE, ensure_ascii=False).replace(old, rid))
    source['dish']['name'] = name
    source['phases'] = copy.deepcopy(PHASE_DEFINITIONS)
    for group in source['steps'].values():
        for step in group:
            for state in (step['input_state'], step['output_state']):
                if state['category'] not in {'ingredient', 'seasoning', 'intermediate'}:
                    state['category'] = 'intermediate'
    provenance = CDMProvenance('ckbms-isolated-test', [ProvenanceStage('refine', '2026-12-24T00:00:00+00:00', 'test-input', 'test-output')], content_hash(raw))
    canonical = to_canonical(source, provenance)
    proc = build_skeleton(canonical, 'isolated-test')
    validate_standard_process(proc)
    refined = refined or {'name': name, 'ingredients': [{'name': '\u571f\u8c46', 'amount': 0, 'unit': 'g', 'category': 'ingredient'}], 'steps': ['\u5207\u4e1d', '\u7ffb\u7092']}
    return proc, source, canonical, refined

def seed():
    repo = SQLiteAssetRepository(DB, BLOBS)
    rid = 'dish_CKBMS_TEST'
    name = '\u9694\u79bb\u9a8c\u6536\u83dc\u8c31'
    raw = {'name': name, 'ingredients': ['potato 100g'], 'steps': ['slice', 'cook']}
    proc, source, canonical, refined = documents(rid, name, raw)
    payload = {'recipe_id': rid, 'name': name, 'raw': raw, 'refined': refined, 'canonical': canonical_dict(canonical), 'graph_json': source}
    recipe_ref = repo.put('recipe', payload, natural_keys={'recipe_id': rid}, provenance=Provenance('test', '1'), gen_key='fixture:recipe')
    process_ref = repo.put('process', proc, natural_keys={'recipe_id': rid}, provenance=Provenance('test', '1'), gen_key='fixture:process')
    repo.add_edge(recipe_ref, process_ref, 'recipe_to_process')
    parent = ProvenanceInput('process', process_ref.asset_id, process_ref.revision, process_ref.content_hash, process_ref.semantic_fingerprint)
    bodies = {'btbu_robot': {'execution': {'calls': ['# group', 'device.sleep(duration_ms=1000)', 'unknown()'], 'warnings': ['fixture-only']}, 'audit': {'verdict': 'needs_human'}}, 'midea_steam_roast': midea(proc), 'openfire_household': openfire(proc)}
    for device, body in bodies.items():
        repo.put('artifact', {'recipe_id': rid, 'device_id': device, 'payload': body}, natural_keys={'recipe_id': rid, 'device_id': device}, provenance=Provenance('test', '1', inputs=(parent,)), gen_key='fixture:' + device)
    repo.put('artifact', source, natural_keys={'recipe_id': rid, 'category': 'structured_graph'}, provenance=Provenance('test', '1'), gen_key='fixture:graph')
    repo.put('recipe', {'name': 'ZZZ_NO_SAVED_GRAPH', 'raw': 'recipe only'}, natural_keys={'recipe_id': 'dish_no_saved_graph'}, provenance=Provenance('test', '1'), gen_key='fixture:no-graph')
    repo.close()

def isolated_compile(self, *, raw_content=None, input_type='structured_json', source_name='', target_recipe_id=None, edit_layer='raw', refined=None, **kwargs):
    if edit_layer == 'refined':
        refined, raw_content, provenance = self.refined_input(target_recipe_id, refined)
        name = refined['name']
    else:
        if raw_content == 'TEST_ASYNC_FAILURE':
            raise RuntimeError('test-only failure')
        name = raw_content.get('name', source_name or 'test') if isinstance(raw_content, dict) else source_name or str(raw_content).splitlines()[0]
    rid = target_recipe_id or 'dish_test_' + hashlib.sha256(name.encode()).hexdigest()[:10]
    proc, source, canonical, refined = documents(rid, name, raw_content, refined)
    return CompileResult('ok', 'complete', canonical=canonical, refined=refined, final_json=source, standard_process=proc, process_metadata={'generation_mode': 'test'}), raw_content

seed()
RecipeService.compile_result = isolated_compile
main.DB, main.BLOBS = DB, BLOBS
# Exercise the management graph catalog against the same isolated asset store.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend import main as management
management.DB, management.BLOBS = DB, BLOBS
main.app.router.routes.extend(route for route in management.app.routes if getattr(route, 'path', '') in {'/api/kb/graph-records', '/api/kb/graph-versions'})
main.app.router.routes[0:0] = [route for route in management.app.routes if getattr(route, 'path', '') == '/api/kb/records/{record_key}' and 'PATCH' in getattr(route, 'methods', set())]
if __name__ == '__main__':
    import uvicorn
    print('ISOLATED_TEST_DATABASE=' + str(DB), flush=True)
    uvicorn.run(main.app, host='127.0.0.1', port=18003)
