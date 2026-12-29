import json
from pathlib import Path

import pytest

from cooking.process.schema import V1_2_KEYS, validate_v1_2_keys


def test_v1_2_keys_match_current_frozen_standard_process() -> None:
    root = Path(__file__).resolve().parents[2]
    sample = root / "tests" / "golden" / "baseline" / "process_reference" / "dish_酸辣土豆丝_standard.json"
    payload = json.loads(sample.read_text(encoding="utf-8"))
    assert frozenset(payload) == V1_2_KEYS
    validate_v1_2_keys(payload)


def test_v1_2_payload_rejects_asset_management_field() -> None:
    with pytest.raises(ValueError, match="extra=.*asset_id"):
        validate_v1_2_keys({key: None for key in V1_2_KEYS} | {"asset_id": "asset-1"})
