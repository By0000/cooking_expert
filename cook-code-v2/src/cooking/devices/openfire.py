"""Deterministic partial adaptation of Standard Process; never dispatchable."""
from .openfire_rules import load_rules, duration, temperature
from .schemas import validate_openfire_execution


def _leaves(node, stage='', abstract='', scope=()):
    if node.get('kind') == 'stage':
        stage = node.get('name', '')
    if node.get('kind') == 'abstract':
        abstract = node.get('name', '')
        abstract_scope = scope
    else:
        abstract_scope = None
    if node.get('kind') == 'leaf':
        yield node, stage, abstract, scope
    for i, child in enumerate(node.get('children') or []):
        # Keep the abstract's structural identity, independent of repeated names/IDs.
        for leaf, st, ab, child_scope in _leaves(child, stage, abstract, scope + (i,)):
            yield leaf, st, ab, abstract_scope if abstract_scope is not None else child_scope


def translate(process, *, spec=None):
    rules = load_rules()
    result = dict(device_type='openfire', schema_version='1.0', recipe_name=process.get('recipe_name') or process.get('dish_id', ''),
                  material_bindings=[], equipment_bindings=[], state_definitions=[], cooking_workflow=[], conditions=[],
                  calibration_profiles=[], realization_mappings=[], warnings=[],
                  validation=dict(status='PARTIALLY_ADAPTED', errors=[], unresolved_bindings=[]))
    warnings = result['warnings']
    leaves = list(_leaves(process.get('root_function') or {}))
    materials, equipment, states = {}, set(), set()

    def material(value, source):
        if not isinstance(value, dict) or not value.get('name'):
            return None
        name = value['name']
        if name not in materials:
            mid = f'MAT_{len(materials)+1:02d}'
            materials[name] = mid
            quantity = {k: value.get(k) for k in ('amount', 'unit')} if value.get('amount') is not None else None
            result['material_bindings'].append(dict(material_id=mid, name=name, category=value.get('category') or 'intermediate',
                quantity=quantity, source=source, binding_status='UNBOUND'))
        return materials[name]

    for ingredient in process.get('ingredients') or []:
        material(ingredient, 'process.ingredients')
    profiles = [p for p in rules['calibration_profiles'] if process.get('dish_id', '') in p['applies_to']['dish_ids']]
    result['calibration_profiles'] = [p['document'] for p in profiles]
    local_ids, global_ids = {}, {}
    for n, (leaf, _, _, scope) in enumerate(leaves, 1):
        sid = (leaf.get('params') or {}).get('step_id')
        if sid is not None:
            local_ids.setdefault((scope, str(sid)), []).append(n)
            global_ids.setdefault(str(sid), []).append(n)
    bound_profiles = set()
    for n, (leaf, stage, abstract, scope) in enumerate(leaves, 1):
        eid, params = f'E{n:02d}', leaf.get('params') or {}
        actions, times = params.get('actions') or [], params.get('times') or []
        instruction = leaf.get('name') or ''
        text = ' '.join([instruction, *(str(a) for a in actions), *(str(t) for t in times)])
        matches = [f for f in rules['functions'] if any(k in text for k in f['keywords'])]
        function = matches[0] if matches else rules['functions'][-1]
        if not matches:
            warnings.append(f'[{eid}] 未识别具体动作，已标记为人工确认')
        if len(matches) > 1:
            warnings.append(f'[{eid}] 包含多个动作，已按主操作映射，其余动作需人工核对')
        seconds, degrees = duration(text), temperature(text)
        for required, value, name in [('requires_time', seconds, '时长'), ('requires_temperature', degrees, '温度')]:
            if function.get(required) and value is None:
                warnings.append(f'[{eid}] 缺少{name}参数，需人工核对')
        deps = []
        for dep in params.get('depends_on') or []:
            candidates = local_ids.get((scope, str(dep)), [])
            if not candidates:
                candidates = global_ids.get(str(dep), [])
            if len(candidates) == 1 and candidates[0] < n:
                deps.append(f'E{candidates[0]:02d}')
            else:
                warnings.append(f'[{eid}] 依赖步骤无法解析，已忽略前置依赖')
        io = {}
        for field in ('inputs', 'outputs'):
            value = leaf.get(field)
            mid = material(value, 'standard_process')
            io[field] = [mid] if mid else []
            if not mid:
                warnings.append(f'[{eid}] {"输入" if field == "inputs" else "输出"}缺少名称，未建立物料引用')
            if field == 'outputs' and mid and value['name'] not in states:
                states.add(value['name'])
                result['state_definitions'].append(dict(state_id=f'ST_{len(states):02d}', target_ref=mid, property='stage',
                    expected_value=value['name'], binding_status='UNBOUND'))
        for ref in function['equipment_refs']:
            if ref not in equipment:
                equipment.add(ref)
                result['equipment_bindings'].append(dict(equipment_id=ref, **rules['equipment_catalog'][ref],
                                                         binding_status='UNBOUND', api_binding=None))
        calibration = next((p['profile_id'] for p in profiles if any(k in text for k in p['applies_to']['target_keywords'])), None)
        if calibration:
            bound_profiles.add(calibration)
        step = dict(step_id=eid, action=function['action'], function_ref=function['function_ref'], instruction=instruction,
            executor=function['executor'], equipment_refs=list(function['equipment_refs']), **io,
            parameters=dict(actions=actions, times=times, duration_seconds=seconds, temperature_c=degrees, stage=stage, abstract=abstract),
            observations=[], preconditions=list(dict.fromkeys(deps)), completion_condition=None, depends_on=list(dict.fromkeys(deps)),
            requires_confirmation=True, control=dict(type=function['control_type'], duration_seconds=seconds,
                timeout_seconds=None, failure_policy_ref=None, calibration_ref=calibration), source_function_id=leaf.get('function_id', ''),
            source_step_numbers=[n], device_calls=[], binding_status='UNBOUND' if function['executor'] == 'UNBOUND' else 'PARTIALLY_BOUND')
        for value, prop, unit in [(seconds, 'duration_seconds', 's'), (degrees, 'temperature_c', 'C')]:
            if value is None:
                continue
            cid = f'C{len(result["conditions"])+1:02d}'
            oid = None
            if prop == 'temperature_c':
                oid = f'OBS_{n:02d}'
                step['observations'].append(dict(observation_id=oid, sensor_ref=None, target_ref=eid, property=prop))
            result['conditions'].append(dict(condition_id=cid, condition_type='TRIGGER' if oid else 'TIME_BASED', target_ref=eid,
                property=prop, operator='EQUALS' if oid else 'GTE', expected_value=value, unit=unit,
                evaluation_method='SENSOR_COMPARISON' if oid else 'TIME_BASED', observation_ref=oid, source_ref=leaf.get('function_id', '')))
            if step['completion_condition'] is None:
                step['completion_condition'] = cid
        result['cooking_workflow'].append(step)
        result['realization_mappings'].append(dict(mapping_id=f'RM{n:02d}', standard_source=leaf.get('function_id', ''),
            source_step_numbers=[n], function_ref=function['function_ref'], device_step_ref=eid))
    for p in profiles:
        if p['profile_id'] not in bound_profiles:
            warnings.append(f'标定配置 {p["profile_id"]} 未匹配到步骤，尚未绑定')
    result['validation']['unresolved_bindings'] = [e['equipment_id'] for e in result['equipment_bindings']] + [
        o['observation_id'] for s in result['cooking_workflow'] for o in s['observations']] + [p['profile_id'] for p in profiles]
    warnings.append('设备资源、观测与标定尚未全部绑定，本文件仅供人工核对，不可直接下发')
    result['warnings'] = list(dict.fromkeys(warnings))
    validate_openfire_execution(result)
    return result
