"""Legacy device schemas are validation only, never executable device instructions."""
from cook_data_core.devices import display_name
from functools import lru_cache
from importlib.resources import files
import json
import re

import jsonschema


def validate_openfire_execution(document):
    EXECUTORS = ['DEVICE', 'HUMAN', 'HUMAN_DEVICE', 'MULTI_DEVICE', 'UNBOUND']
    CONTROLS = ['SEQUENTIAL', 'TIME_BASED', 'STATE_BASED', 'CONFIRMATION_BASED', 'HYBRID']
    BINDINGS = ['BOUND', 'PARTIALLY_BOUND', 'UNBOUND', 'UNSUPPORTED']
    strings = {'type': 'array', 'items': {'type': 'string'}}
    nullable = {'type': ['string', 'null']}
    def obj(required, properties):
        return dict(type='object', required=required.split(), properties=properties)
    observation = obj('observation_id sensor_ref target_ref property', {
        **{k: {'type': 'string'} for k in ('observation_id', 'target_ref', 'property')}, 'sensor_ref': nullable})
    step = obj('step_id action function_ref executor equipment_refs inputs outputs parameters preconditions completion_condition control binding_status', {
        **{k: {'type': 'string'} for k in ('step_id', 'action', 'instruction', 'source_function_id')},
        'function_ref': {'type': 'string', 'pattern': '^OF_'}, 'executor': {'enum': EXECUTORS},
        **{k: strings for k in ('equipment_refs', 'inputs', 'outputs', 'preconditions', 'depends_on')},
        'parameters': {'type': 'object'}, 'completion_condition': nullable,
        'control': obj('type', {'type': {'enum': CONTROLS}, 'duration_seconds': {'type': ['integer', 'null']},
            'timeout_seconds': {'type': ['integer', 'null']}, 'failure_policy_ref': nullable, 'calibration_ref': nullable}),
        'binding_status': {'enum': BINDINGS}, 'requires_confirmation': {'type': 'boolean'},
        'device_calls': {'type': 'array'}, 'observations': {'type': 'array', 'items': observation},
        'source_step_numbers': {'type': 'array', 'items': {'type': 'integer', 'minimum': 1}}})
    top = obj('device_type schema_version recipe_name material_bindings equipment_bindings state_definitions cooking_workflow conditions calibration_profiles realization_mappings warnings validation', {
        'device_type': {'const': 'openfire'}, 'schema_version': {'const': '1.0'}, 'recipe_name': {'type': 'string'},
        'cooking_workflow': {'type': 'array', 'minItems': 1, 'items': step}, 'warnings': strings,
        'validation': obj('status errors unresolved_bindings', {'status': {'enum': ['EXECUTABLE', 'PARTIALLY_ADAPTED']},
            'errors': strings, 'unresolved_bindings': strings})})
    for field, key in [('material_bindings', 'material_id'), ('equipment_bindings', 'equipment_id'),
                       ('state_definitions', 'state_id'), ('conditions', 'condition_id'),
                       ('calibration_profiles', 'profile_id'), ('realization_mappings', 'mapping_id')]:
        props = {key: {'type': 'string'}}
        required = key
        if field == 'realization_mappings':
            required += ' device_step_ref'
            props['device_step_ref'] = {'type': 'string'}
        top['properties'][field] = {'type': 'array', 'items': obj(required, props)}
    top['properties']['tag'] = False
    jsonschema.Draft202012Validator(top).validate(document)

    def identities(items, key):
        ids = [item[key] for item in items]
        if len(ids) != len(set(ids)):
            raise ValueError(f'{display_name("openfire_household")} 重复标识: {key}')
        return set(ids)
    steps = document['cooking_workflow']
    ids = identities(steps, 'step_id')
    equipment = identities(document['equipment_bindings'], 'equipment_id')
    materials = identities(document['material_bindings'], 'material_id')
    conditions = identities(document['conditions'], 'condition_id')
    profiles = identities(document['calibration_profiles'], 'profile_id')
    identities(document['state_definitions'], 'state_id')
    identities(document['realization_mappings'], 'mapping_id')
    observations = {o['observation_id']: o for s in steps for o in s.get('observations', [])}
    identities([o for s in steps for o in s.get('observations', [])], 'observation_id')
    seen = set()
    for s in steps:
        valid = (set(s['equipment_refs']) <= equipment and set(s['inputs'] + s['outputs']) <= materials
                 and set(s['preconditions'] + s.get('depends_on', [])) <= seen
                 and (s['completion_condition'] is None or s['completion_condition'] in conditions)
                 and (s['control'].get('calibration_ref') is None or s['control']['calibration_ref'] in profiles))
        if not valid:
            raise ValueError(f'{display_name("openfire_household")} 步骤引用不完整: {s["step_id"]}')
        seen.add(s['step_id'])
        for o in s.get('observations', []):
            if o['target_ref'] != s['step_id']:
                raise ValueError(display_name("openfire_household") + ' 观测目标不匹配')
    for c in document['conditions']:
        oid = c.get('observation_ref')
        if c.get('target_ref') not in ids or (oid is not None and (
                oid not in observations or observations[oid]['target_ref'] != c['target_ref'])):
            raise ValueError(display_name("openfire_household") + ' 条件引用不完整')
    if any(s.get('target_ref') not in materials for s in document['state_definitions']):
        raise ValueError(display_name("openfire_household") + ' 状态物料引用不完整')
    mapped = [m['device_step_ref'] for m in document['realization_mappings']]
    if set(mapped) != ids or len(mapped) != len(ids):
        raise ValueError(display_name("openfire_household") + ' 实现映射未完整覆盖步骤')


@lru_cache(maxsize=None)
def _schema(name):
    return json.loads(files('cook_data_core.contracts').joinpath('schemas', name).read_text(encoding='utf-8-sig'))


def validate_function_interface(document):
    jsonschema.Draft202012Validator(_schema('function_interface.schema.json')).validate(document)


def validate_midea_workflow(document):
    jsonschema.validate(document, {'type': 'object', 'required': ['recipe_name', 'device_type', 'cooking_workflow', 'warnings'],
        'properties': {'recipe_name': {'type': 'string'}, 'device_type': {'const': 'midea'},
                       'cooking_workflow': {'type': 'array', 'minItems': 1}, 'warnings': {'type': 'array', 'items': {'type': 'string'}}}})
    schema = _schema('midea_recipe.schema.json')
    validator = jsonschema.Draft202012Validator({'$schema': schema['$schema'], '$defs': schema['$defs'], '$ref': '#/$defs/step'})
    for step in document['cooking_workflow']:
        validator.validate(step)


def validate_btbu_execution(document):
    jsonschema.validate(document, {'type': 'object', 'required': ['tag', 'execution', 'audit'], 'properties': {
        'tag': {'type': 'string', 'pattern': r'^88\.528\.909/chufang\.001\.002\.[0-9]{3}\Z'},
        'execution': {'type': 'object', 'required': ['dish_id', 'name', 'device_type', 'calls', 'warnings'], 'properties': {
            'dish_id': {'type': 'string'}, 'name': {'type': 'string'}, 'device_type': {'const': 'btbu'},
            'calls': {'type': 'array', 'items': {'type': 'string'}}, 'warnings': {'type': 'array', 'items': {'type': 'string'}}}},
        'audit': {'type': 'object', 'required': ['dish_id', 'changes', 'skipped', 'warnings', 'verdict', 'anomalies'], 'properties': {
            'dish_id': {'type': 'string'}, 'verdict': {'enum': ['pass', 'needs_human']}, 'anomalies': {'type': 'array'},
            'skipped': {'type': 'array'}, 'warnings': {'type': 'array'}, 'changes': {'type': 'array', 'items': {
                'type': 'object', 'required': ['line', 'instruction', 'instructions', 'lead_ms', 'previous_sleep_ms', 'adjusted_sleep_ms', 'sleep_removed'],
                'properties': {'line': {'type': 'integer'}, 'instruction': {'type': 'string'}, 'instructions': {'type': 'array', 'items': {'type': 'string'}},
                               'lead_ms': {'type': 'integer'}, 'previous_sleep_ms': {'type': 'integer'}, 'adjusted_sleep_ms': {'type': 'integer'}, 'sleep_removed': {'type': 'boolean'}}}}}}}})
    for call in document['execution']['calls']:
        if not call.startswith('#') and not re.fullmatch(r'device\.(cooking|sleep|deliver_ingredient|deliver_seasoning|plating|cleaning)\(.*\)', call):
            raise ValueError('机械臂调用不符合旧版接口规则')
