from copy import deepcopy
import json

import pytest
from jsonschema import ValidationError

from cooking.devices.openfire import translate
from cooking.devices.openfire_rules import load_rules, duration
from cooking.devices.schemas import validate_openfire_execution
from test_device_execution_schema import process
from test_execution_tasks import setup
from phase1_helpers import business


def test_deterministic_partial_document():
    p = process('预热180℃，翻炒1分钟30秒')
    doc = translate(p)
    assert doc == translate(p)
    validate_openfire_execution(doc)
    assert doc['device_type'] == 'openfire' and doc['schema_version'] == '1.0'
    assert 'tag' not in doc and doc['warnings'] and doc['validation']['status'] == 'PARTIALLY_ADAPTED'
    assert doc['cooking_workflow'][0]['action'] == 'STIR_FRY'
    assert any('多个动作' in w for w in doc['warnings'])
    assert all(s['requires_confirmation'] and not s['device_calls'] for s in doc['cooking_workflow'])


@pytest.mark.parametrize('text,action,executor,control,temp,seconds', [
    ('预热至180℃', 'PREHEAT', 'DEVICE', 'STATE_BASED', 180, None),
    ('翻炒120秒', 'STIR_FRY', 'DEVICE', 'STATE_BASED', None, 120),
    ('装盘', 'PLATE', 'HUMAN', 'CONFIRMATION_BASED', None, None),
    ('腌制600s', 'MARINATE', 'HUMAN', 'TIME_BASED', None, 600),
    ('称取', 'WEIGH', 'HUMAN', 'CONFIRMATION_BASED', None, None),
    ('切丝', 'SLICE', 'HUMAN', 'CONFIRMATION_BASED', None, None),
    ('未知操作', 'OPERATOR_CONFIRM', 'HUMAN', 'CONFIRMATION_BASED', None, None),
    ('搅拌1分钟30秒', 'STIR', 'HUMAN', 'TIME_BASED', None, 90),
    ('关火', 'STOP_HEATING', 'DEVICE', 'SEQUENTIAL', None, None),
    ('加入清水', 'ADD_MEDIUM', 'UNBOUND', 'CONFIRMATION_BASED', None, None),
])
def test_rules_and_conditions(text, action, executor, control, temp, seconds):
    doc = translate(process(text))
    s = doc['cooking_workflow'][0]
    assert (s['action'], s['executor'], s['control']['type']) == (action, executor, control)
    assert s['function_ref'] == 'OF_' + action
    assert (s['parameters']['temperature_c'], s['parameters']['duration_seconds']) == (temp, seconds)
    assert s['completion_condition'] == ('C01' if temp is not None or seconds is not None else None)
    if action == 'OPERATOR_CONFIRM':
        assert any('未识别具体动作' in w for w in doc['warnings'])


def test_configuration_reload_validation(tmp_path):
    rules = load_rules()
    assert len(rules['functions']) == 14
    target = tmp_path / 'rules.json'
    with pytest.raises(ValueError):
        load_rules(target)
    target.write_text('{', encoding='utf8')
    with pytest.raises(ValueError):
        load_rules(target)
    rules['functions'][1]['action'] = rules['functions'][0]['action']
    target.write_text(json.dumps(rules), encoding='utf8')
    with pytest.raises(ValueError):
        load_rules(target)
    assert duration('1min30s') == 90 and duration('10秒，2分钟') == 120


def test_scope_dependencies_materials_and_states():
    p = process('切丝', ingredients=[dict(name='肉', amount=100, unit='g')])
    abstract = p['root_function']['children'][0]['children'][0]
    first = abstract['children'][0]
    first.update(inputs=dict(name='肉'), outputs=dict(name='肉丝'))
    second = deepcopy(first)
    second.update(function_id='F2', name='翻炒20秒')
    second['params'].update(step_id='s1', depends_on=['s0'])
    abstract['children'].append(second)
    other = deepcopy(abstract)
    other['children'][0]['params']['depends_on'] = ['s1']  # forward local, must not use other abstract
    p['root_function']['children'][0]['children'].append(other)
    doc = translate(p)
    steps = doc['cooking_workflow']
    assert [s['depends_on'] for s in steps] == [[], ['E01'], [], ['E03']]
    assert len(doc['material_bindings']) == 2 and len(doc['state_definitions']) == 1
    assert doc['material_bindings'][0]['quantity'] == dict(amount=100, unit='g')
    assert any('依赖步骤无法解析' in w for w in doc['warnings'])
    # Global lookup is allowed only when the step_id is unique across the whole tree.
    other['children'][0]['params']['step_id'] = 'unique'
    other['children'][1]['params']['depends_on'] = ['unique']
    assert translate(p)['cooking_workflow'][-1]['depends_on'] == ['E03']


@pytest.mark.parametrize('field', ['equipment_refs', 'inputs', 'outputs', 'preconditions', 'depends_on'])
def test_bad_step_references(field):
    doc = translate(process('翻炒30秒'))
    doc['cooking_workflow'][0][field] = ['missing']
    with pytest.raises(ValueError):
        validate_openfire_execution(doc)


def test_schema_bad_enums_and_other_references():
    doc = translate(process('预热180℃1分钟'))
    for field in ['executor', 'binding_status', 'control']:
        bad = deepcopy(doc)
        bad['cooking_workflow'][0][field] = {'type': 'bad'} if field == 'control' else 'bad'
        with pytest.raises(ValidationError):
            validate_openfire_execution(bad)
    bad = deepcopy(doc); del bad['material_bindings']
    with pytest.raises(ValidationError): validate_openfire_execution(bad)
    for change in ['completion', 'calibration', 'mapping', 'observation', 'duplicate']:
        bad = deepcopy(doc)
        if change == 'completion': bad['cooking_workflow'][0]['completion_condition'] = 'bad'
        if change == 'calibration': bad['cooking_workflow'][0]['control']['calibration_ref'] = 'bad'
        if change == 'mapping': bad['realization_mappings'] = []
        if change == 'observation': bad['conditions'][-1]['observation_ref'] = 'bad'
        if change == 'duplicate': bad['cooking_workflow'].append(deepcopy(bad['cooking_workflow'][0]))
        with pytest.raises(ValueError): validate_openfire_execution(bad)


def test_calibration_is_explicit_and_not_interpolated():
    p = process('翻炒肉丝60秒')
    assert translate(p)['calibration_profiles'] == []
    p['dish_id'] = 'dish_辣椒炒肉'
    doc = translate(p)
    assert doc['calibration_profiles'] == [load_rules()['calibration_profiles'][0]['document']]
    assert doc['cooking_workflow'][0]['control']['calibration_ref'] == 'PorkDonenessProfile_01'
    assert doc['calibration_profiles'][0]['continuous_model'] is None
    assert 'applies_to' not in doc['calibration_profiles'][0]


def test_openfire_tasks_agent_and_superseded_revision(setup):
    from cooking.agent.service import AgentService
    c, store, args = setup
    args['device_id'] = 'openfire_household'
    devices = c.get('/api/devices').json()['devices']
    assert len(devices) == 3
    assert devices['openfire_household']['name'] == '家庭明火炒菜机'
    assert devices['openfire_household']['adapter_available'] and not devices['openfire_household']['dispatch_available']
    task = c.post('/api/execution-tasks', json=args).json()
    url = '/api/execution-tasks/' + task['task_id']
    generated = c.post(url + '/artifact', json=dict(generate=True)).json()
    assert generated['events'][-1]['event_type'] == 'artifact_generated' and generated['requires_review']
    assert c.post(url + '/wait-for-device').status_code == 409
    assert c.post(url + '/acknowledge').status_code == 200
    assert c.post(url + '/wait-for-device').json()['status'] == 'waiting_device'
    assert c.post(url + '/cancel').json()['status'] == 'cancelled'
    response = c.post('/api/recipes/' + args['recipe_id'] + '/execution', json=dict(device_id='openfire_household', device_spec=dict(test='new')))
    assert response.status_code == 200, response.text
    repo = store.repository
    aid = generated['artifact_asset_id']
    assert repo.get('artifact', aid, 1).revision.status == 'legacy'
    assert repo.get('artifact', aid, 2).revision.status == 'valid'
    agent = AgentService(store)
    assert agent._intent('明火制作')['device_id'] == 'openfire_household'
