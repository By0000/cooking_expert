"""Configurable, unbound OpenFire mappings. No hardware transport."""
from cook_data_core.devices import display_name
import json
from pathlib import Path
import re

from cooking.core.paths import project_root

EXECUTORS = ['DEVICE', 'HUMAN', 'HUMAN_DEVICE', 'MULTI_DEVICE', 'UNBOUND']
CONTROLS = ['SEQUENTIAL', 'TIME_BASED', 'STATE_BASED', 'CONFIRMATION_BASED', 'HYBRID']
BINDINGS = ['BOUND', 'PARTIALLY_BOUND', 'UNBOUND', 'UNSUPPORTED']


def _require(value):
    if not value:
        raise ValueError(display_name("openfire_household") + " 配置无效")


def load_rules(path=None):
    try:
        rules = json.loads(Path(path or project_root() / 'config/openfire_rules.json').read_text(encoding='utf-8'))
        _require(rules['schema_version'] == '1.0' and rules['device_type'] == 'openfire')
        functions, catalog, profiles = rules['functions'], rules['equipment_catalog'], rules['calibration_profiles']
        _require(isinstance(functions, list) and functions and isinstance(catalog, dict) and isinstance(profiles, list))
        for field in ('function_ref', 'function_name', 'action'):
            _require(len({f[field] for f in functions}) == len(functions))
        keywords = set()
        for f in functions:
            _require(f['function_ref'].startswith('OF_') and f['function_name'] and f['action'])
            _require(f['executor'] in EXECUTORS and f['control_type'] in CONTROLS)
            _require(isinstance(f['keywords'], list) and all(isinstance(k, str) and k for k in f['keywords']))
            _require(not keywords.intersection(f['keywords']))
            keywords.update(f['keywords'])
            _require(isinstance(f['equipment_refs'], list) and all(k in catalog for k in f['equipment_refs']))
            for field in ('requires_time', 'requires_temperature'):
                _require(isinstance(f.get(field, False), bool))
        _require(functions[-1]['function_ref'] == 'OF_OPERATOR_CONFIRM' and not functions[-1]['keywords'])
        _require(all(f['keywords'] for f in functions[:-1]))
        for eq in catalog.values():
            _require(isinstance(eq['name'], str) and isinstance(eq['equipment_type'], str))
            _require(isinstance(eq['capabilities'], list) and all(isinstance(c, str) for c in eq['capabilities']))
        _require(len({p['profile_id'] for p in profiles}) == len(profiles))
        for p in profiles:
            _require(p['profile_id'] == p['document']['profile_id'])
            _require(isinstance(p['applies_to']['dish_ids'], list) and isinstance(p['applies_to']['target_keywords'], list))
        return rules
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ValueError(display_name("openfire_household") + '规则配置缺失或不合法') from exc


def duration(text):
    # Treat adjacent minute/second tokens as one duration; select the longest mention.
    pattern = r'(?:(\d+(?:\.\d+)?)\s*(?:分钟|min(?:utes?)?)(?:\s*(\d+(?:\.\d+)?)\s*(?:秒|s(?:ec(?:onds?)?)?))?|(\d+(?:\.\d+)?)\s*(?:秒|s(?:ec(?:onds?)?)?))(?![A-Za-z])'
    values = [float(m or 0) * 60 + float(s or sec or 0) for m, s, sec in re.findall(pattern, text, re.I)]
    return int(max(values)) if values else None


def temperature(text):
    match = re.search(r'(-?\d+(?:\.\d+)?)\s*(?:℃|°\s*C|摄氏度|度)', text, re.I)
    return int(float(match.group(1))) if match else None
