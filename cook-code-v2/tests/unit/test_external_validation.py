import json
from pathlib import Path

from cooking.cdm.validation import validate_external_structured


def test_abnormal_input_has_explainable_validation_error_not_typeerror():
    path = Path(__file__).parents[1] / "golden" / "samples" / "abnormal-input.json"
    errors = validate_external_structured(json.loads(path.read_text(encoding="utf-8")))
    assert errors
    assert "phases must be a list" in errors[0]
    assert "TypeError" not in errors[0]
