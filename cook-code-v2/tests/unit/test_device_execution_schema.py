import ast
from copy import deepcopy
import json
from pathlib import Path

import pytest
from jsonschema import ValidationError

from cooking.devices import btbu, midea, openfire, robot_rules as rules
from cooking.devices.lead_apply import apply_lead_time_with_skipped, validate_lead_adjustment, LeadTimeValidationError
from cooking.devices.schemas import validate_btbu_execution, validate_midea_workflow, validate_function_interface, validate_openfire_execution
from cooking.cdm.types import Provenance
from cooking.compiler.canonicalize import to_canonical
from cooking.compiler.pipeline import CompileResult
from cooking.infra.asset_store import AssetStore
from cooking.infra.registry import SQLiteAssetRepository
from legacy_graph_helpers import OLD


def process(text, *, ingredients=None, actions=None, times=None):
    leaf = {'function_id': 'F_leaf', 'kind': 'leaf', 'name': text, 'params': {'step_id': 's0', 'actions': actions or [], 'times': times or [], 'depends_on': []}, 'inputs': {}, 'outputs': {}}
    return {'dish_id': 'dish_宫保鸡丁', 'recipe_name': '测试菜', 'ingredients': ingredients or [], 'root_function': {'kind': 'root', 'children': [
        {'kind': 'stage', 'name': '烹调', 'children': [{'kind': 'abstract', 'function_id': 'A', 'name': '加热', 'children': [leaf]}]}]}}


def test_function_interface_positive_negative_contract():
    function = {'instance_id': 'f1', 'hyperedge_id': 'h1', 'action': {'name': '炒', 'kind': 'concrete'},
                'inputs': [], 'devices': [], 'parameters': {}, 'output_ids': []}
    schema = json.loads((Path('src/cooking/devices/schemas/function_interface.schema.json')).read_text(encoding='utf-8'))
    function['action']['kind'] = schema['$defs']['Action']['properties']['kind']['enum'][0]
    document = {'recipe_name': '测试', 'functions': [function]}
    validate_function_interface(document)
    invalid = deepcopy(document); del invalid['functions'][0]['instance_id']
    with pytest.raises(ValidationError): validate_function_interface(invalid)
    invalid = deepcopy(document); invalid['functions'][0]['expected_state_transitions'] = [{'dimension': 'unknown', 'source': 'a', 'target': 'b'}]
    with pytest.raises(ValidationError): validate_function_interface(invalid)


def test_aliases_whitelists_are_exact_copies_of_legacy_constants():
    source = (OLD/'20260707-cooking-v3/Auto_Recipe/storage/robot_function_mapper.py').read_text(encoding='utf-8')
    assignments = {target.id: ast.literal_eval(node.value) for node in ast.parse(source).body if isinstance(node, ast.Assign)
                   for target in node.targets if isinstance(target, ast.Name) and target.id == 'NAME_ALIASES'}
    assert rules.NAME_ALIASES == assignments['NAME_ALIASES']
    assert len(rules.NAME_ALIASES) == 23 and len(rules.DEFAULT_CABINET_INGREDIENTS) == 35 and len(rules.DEFAULT_WOK_SEASONINGS) == 7
    for name in ['食用油', '葱', '生抽', '猪肉', '胡萝卜']:
        result = btbu.translate(process('加入' + name, ingredients=[{'name': name, 'category': 'ingredient'}]))
        assert result['execution']['warnings'] and not any(line.startswith('device.deliver') for line in result['execution']['calls'])
        assert result['audit']['verdict'] == 'needs_human'


@pytest.mark.parametrize('text, expected', [('翻炒', 'is_rotate=True'), ('加热', 'is_rotate=False'), ('等待', 'duration_ms=30000'), ('关火', 'set_power=0'), ('装盘', 'device.plating'), ('洗锅', 'device.cleaning'), ('切丝', '忽略（预处理'), ('未知操作', '忽略（未识别')])
def test_btbu_action_priority_defaults_and_comments(text, expected):
    result = btbu.translate(process(text))
    calls = result['execution']['calls']
    assert calls[:3] == ['# 阶段: 烹调', '# 抽象步骤: 加热', '# 函数: F_leaf']
    assert any(expected in call for call in calls)
    validate_btbu_execution(result)
    if text in {'翻炒', '加热', '等待'}: assert result['execution']['warnings']


@pytest.mark.parametrize('text,power', [('100℃', 1200), ('130℃', 1500), ('170℃', 1800), ('大火', 1800), ('中火', 1500), ('小火', 1200)])
def test_btbu_power_and_duration(text, power):
    assert rules._power_for_text(text, 999) == power
    assert rules._duration_ms_from_value('1分钟30秒') == 90000
    assert rules._duration_ms_from_value('1500ms') == 1500


def test_stable_topological_order_and_bad_dependencies():
    warnings = []
    steps = [{'step_id': 's1', 'depends_on': ['s0']}, {'step_id': 's0', 'depends_on': []}, {'name': '末尾'}]
    assert [s.get('step_id') for s in rules._topological_steps(steps, 'A', warnings)] == ['s0', 's1', None]
    for invalid in [[{'step_id':'s0','depends_on':['s0','other']}], [{'step_id':'s0'},{'step_id':'s0'}], [{'step_id':'s0','depends_on':['s1']},{'step_id':'s1','depends_on':['s0']}]]:
        warnings = []; rules._topological_steps(invalid, 'A', warnings); assert warnings


def test_lead_maximum_deletion_skipped_and_recomputation():
    raw = ['device.sleep(duration_ms=10000)', 'device.deliver_ingredient("鸡丁")', 'device.deliver_seasoning("盐")']
    calls, changes, skipped = apply_lead_time_with_skipped(raw)
    assert changes[0]['lead_ms'] == 15000 and changes[0]['adjusted_sleep_ms'] == -5000 and changes[0]['sleep_removed']
    assert len(calls) == 2 and not skipped
    validate_lead_adjustment(raw, calls, changes)
    with pytest.raises(LeadTimeValidationError): validate_lead_adjustment(raw, calls + ['device.sleep(duration_ms=0)'], changes)
    assert apply_lead_time_with_skipped(['device.deliver_ingredient("鸡丁")'])[2][0]['reason'] == 'no_previous_sleep'
    result = btbu.translate(process('加入鸡肉', ingredients=[{'name': '鸡肉', 'category': 'ingredient'}]))
    assert '# 名称映射: 鸡肉 -> 鸡丁' in result['execution']['calls']
    assert result['audit']['anomalies'][0]['type'] == 'no_previous_sleep'
    bad = deepcopy(result); bad['execution']['calls'] = ['device.dispatch()']
    with pytest.raises(ValueError): validate_btbu_execution(bad)
    bad = deepcopy(result); del bad['audit']['verdict']
    with pytest.raises(ValidationError): validate_btbu_execution(bad)


@pytest.mark.parametrize('text,action,executor', [('预热至180℃', 'PREHEAT', 'DEVICE'), ('蒸10分钟180℃', 'COOK', 'DEVICE'), ('放入烤箱', 'OPERATOR_CONFIRM', 'HUMAN')])
def test_midea_fields_and_old_step_schema(text, action, executor):
    document = midea.translate(process(text))
    step = document['cooking_workflow'][0]
    assert step['action'] == action and step['executor'] == executor and step['step_id'] == 'S1'
    assert step['source_function_id'] == 'F_leaf' and step['source_step_numbers'] == [1]
    assert step['parameters']['note'] == '来自烹调/加热'
    validate_midea_workflow(document)
    bad = deepcopy(document); bad['cooking_workflow'][0]['action'] = 'INVALID'
    with pytest.raises(ValidationError): validate_midea_workflow(bad)
    bad = deepcopy(document); del bad['cooking_workflow'][0]['executor']
    with pytest.raises(ValidationError): validate_midea_workflow(bad)


def test_midea_accumulated_duration_unknown_mode_and_confirmation():
    assert midea._duration('1分钟30秒') == 90
    result = midea.translate(process('煮至熟透'))
    step = result['cooking_workflow'][0]
    assert step['requires_confirmation'] and 'mode' not in step['parameters']
    assert len(result['warnings']) == 2


@pytest.mark.parametrize('path', sorted((OLD/'20260707-cooking-v3/Auto_Recipe/data/standard_process').glob('*_standard.json')), ids=lambda p:p.stem)
def test_old_standard_process_outputs_are_schema_valid_and_deterministic(path):
    document = json.loads(path.read_text(encoding='utf-8-sig'))
    assert btbu.translate(document) == btbu.translate(document)
    validate_btbu_execution(btbu.translate(document))
    validate_midea_workflow(midea.translate(document))
    validate_openfire_execution(openfire.translate(document))


@pytest.mark.parametrize('name', ['酸辣土豆丝', '青椒炒肉丝'])
def test_execution_api_envelope_and_current_asset_lineage(tmp_path, monkeypatch, name):
    from legacy_graph_helpers import contract_sample
    from apps.api import main
    from fastapi.testclient import TestClient
    document = contract_sample()
    old_id = document['dish']['dish_id']
    document = json.loads(json.dumps(document, ensure_ascii=False).replace(old_id, 'dish_'+name))
    document['dish']['name'] = name
    canonical = to_canonical(document, Provenance('test', [], 'sha256:test'))
    database, blobs = tmp_path/'registry.sqlite3', tmp_path/'assets'
    with SQLiteAssetRepository(database, blobs) as repo:
        AssetStore(repo).save_compile_result(CompileResult('ok','complete',canonical=canonical))
    monkeypatch.setattr(main, '_store', lambda: AssetStore(SQLiteAssetRepository(database, blobs)))
    client = TestClient(main.app)
    for device, validate in [('btbu_robot', validate_btbu_execution), ('midea_steam_roast', validate_midea_workflow), ('openfire_household', validate_openfire_execution)]:
        process_response = client.get(f'/api/recipes/{canonical.recipe_id}/process')
        assert process_response.json()['metadata']['generation_mode'] == 'llm'
        response = client.post(f'/api/recipes/{canonical.recipe_id}/execution', json={'device_id': device})
        assert response.status_code == 200, response.text
        result = response.json()
        assert result['dispatched'] is False and result['status'] == 'MISS'
        validate(result['artifact']['payload'])
        repeated = client.post(f'/api/recipes/{canonical.recipe_id}/execution', json={'device_id': device}).json()
        assert repeated['status'] == 'HIT' and repeated['asset_id'] == result['asset_id']
        with SQLiteAssetRepository(database, blobs) as repo:
            asset = repo.get('artifact',result['asset_id'])
            assert repeated['artifact_revision'] == result['artifact_revision'] == asset.revision.revision
            robot = device == 'btbu_robot'
            assert asset.provenance.generator_version == {'btbu_robot': '2.1', 'midea_steam_roast': '2.0', 'openfire_household': '1.0'}[device]
            assert asset.provenance.generator_id == 'device-adapter:' + {'btbu_robot': 'btbu', 'midea_steam_roast': 'midea', 'openfire_household': 'openfire'}[device]
            assert asset.payload['schema_version'] == ('1.1' if robot else '1.0')
            if robot:
                from cooking.devices.identity import identity_tag
                assert result['artifact']['payload']['tag'] == identity_tag(canonical.recipe_id)
            else:
                assert 'tag' not in result['artifact']['payload']
            assert len(asset.provenance.inputs) == 1 and asset.provenance.inputs[0].asset_kind == 'process'
            current_process = repo.latest_for_recipe(canonical.recipe_id)['process']
            assert (asset.provenance.inputs[0].asset_id, asset.provenance.inputs[0].revision,
                    asset.provenance.inputs[0].content_hash) == (current_process.asset_id,
                    current_process.revision.revision, current_process.revision.content_hash)


@pytest.mark.parametrize('path', sorted((OLD/'20260707-cooking-v3/Auto_Recipe/data/standard_process').glob('*_standard.json')), ids=lambda p:p.stem)
def test_btbu_calls_and_lead_changes_match_old_generated_files(path):
    document = json.loads(path.read_text(encoding='utf-8-sig'))
    rid = document['dish_id']; output = btbu.translate(document)
    directory = OLD/'20260707-cooking-v3/Auto_Recipe/data/device_execution/btbu'
    expected = json.loads((directory/(rid+'_btbu.json')).read_text(encoding='utf-8-sig'))['dishes'][0]
    audit = json.loads((directory/(rid+'_btbu_audit.json')).read_text(encoding='utf-8-sig'))['dishes'][0]
    assert output['execution']['calls'] == expected['calls']
    assert output['audit']['changes'] == audit['changes']
    assert output['audit']['skipped'] == audit['skipped']
    assert all(warning in output['execution']['warnings'] for warning in expected['warnings'])

    # Compare the complete legacy documents, allowing only reviewed differences.
    original = json.loads((directory.parent/'midea'/(rid+'_midea.json')).read_text(encoding='utf-8-sig'))
    differences = golden_diff({'execution': expected, 'audit': audit, 'midea': original.get('dishes', [original])[0]},
                              {**output, 'midea': midea.translate(document)})
    baseline = Path(__file__).parents[1]/'fixtures'/'v214-device-differences.json'
    assert differences == json.loads(baseline.read_text(encoding='utf-8'))[rid]


def golden_diff(old, new, path=''):
    if isinstance(old, dict) and isinstance(new, dict):
        result = {}
        for key in sorted(old.keys() | new.keys()):
            field = path + '/' + key
            if key in old and key in new:
                result.update(golden_diff(old[key], new[key], field))
            else:
                result[field] = {'old': old[key]} if key in old else {'new': new[key]}
        return result
    if isinstance(old, list) and isinstance(new, list) and path.endswith('/cooking_workflow'):
        return {k: v for i, (a, b) in enumerate(zip(old, new, strict=True), 1)
                for k, v in golden_diff(a, b, f'{path}/S{i}').items()}
    return {} if old == new else {path: {'old': old, 'new': new}}
