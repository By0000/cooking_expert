"""Legacy BTBU translation and deterministic lead-time audit; never dispatches."""
from __future__ import annotations

from .robot_rules import _map_one_step, _topological_steps
from .lead_apply import apply_lead_time_with_skipped, validate_lead_adjustment
from .identity import identity_tag
from .schemas import validate_btbu_execution


def _leaves(node, stage='', abstract='', abstract_id=''):
    if node.get('kind') == 'stage': stage = node.get('name', '')
    if node.get('kind') == 'abstract': abstract, abstract_id = node.get('name', ''), node['function_id']
    if node.get('kind') == 'leaf': yield node, stage, abstract, abstract_id
    for child in node.get('children', []):
        yield from _leaves(child, stage, abstract, abstract_id)


def translate(process, *, spec=None, tag: str | None = None):
    if tag is None:
        tag = identity_tag(process["dish_id"])
    groups, warnings, raw = {}, [], []
    for leaf, stage, abstract, aid in _leaves(process['root_function']):
        params = leaf.get('params') or {}
        step = {'step_id': params.get('step_id', leaf['function_id']), 'name': leaf.get('name', params.get('name', '')),
                'actions': params.get('actions', []), 'times': params.get('times', []), 'depends_on': params.get('depends_on', []),
                'input_state': leaf.get('inputs', {}), 'output_state': leaf.get('outputs', {}), '_leaf': leaf, '_stage': stage, '_abstract': abstract}
        groups.setdefault(aid, []).append(step)
    for aid, steps in groups.items():
        for step in _topological_steps(steps, aid, warnings):
            leaf = step['_leaf']
            raw.extend([f"# 阶段: {step['_stage']}", f"# 抽象步骤: {step['_abstract']}", f"# 函数: {leaf['function_id']}"])
            calls, issues = _map_one_step(step, process.get('ingredients', []), leaf.get('source_ref', {}).get('key', ''))
            raw.extend(calls); warnings.extend(issues)
    calls, changes, skipped = apply_lead_time_with_skipped(raw)
    validate_lead_adjustment(raw, calls, changes)
    anomalies = [{'type': 'no_previous_sleep', 'line': item['line'], 'detail': '投料前没有可折算的 sleep，未执行提前量折算', 'needs_human': True} for item in skipped]
    anomalies.extend({'type': 'not_in_whitelist', 'line': None, 'detail': warning, 'needs_human': True} for warning in warnings if '不在机械臂白名单' in warning)
    result = {'tag': tag, 'execution': {'dish_id': process['dish_id'], 'name': process.get('recipe_name', process['dish_id']), 'device_type': 'btbu', 'calls': calls, 'warnings': warnings},
              'audit': {'dish_id': process['dish_id'], 'changes': changes, 'skipped': skipped, 'warnings': warnings,
                        'verdict': 'needs_human' if anomalies else 'pass', 'anomalies': anomalies}}
    validate_btbu_execution(result)
    return result
