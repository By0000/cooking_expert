from __future__ import annotations

import copy
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from cooking.cdm.canonical import canonical_dict
from cooking.cdm.legacy import to_legacy_final_json
from cooking.cdm.types import Diagnostic, DiagnosticLocation, Provenance, model_dict
from cooking.compiler.canonicalize import to_canonical
from cooking.infra.canonical import content_hash

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_ROOT = ROOT / "src" / "cooking" / "cdm" / "schemas"


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _test_provenance(structured: dict) -> Provenance:
    return Provenance("gm-test", [], content_hash(structured))


def _examples() -> dict[str, dict]:
    structured = _read_json(ROOT / "tests/golden/baseline/compiler/dish_宫保鸡丁_graph.json")
    canonical = canonical_dict(to_canonical(structured, _test_provenance(structured)))
    process = _read_json(ROOT / "tests/golden/baseline/process_reference/dish_酸辣土豆丝_standard.json")
    return {
        "draft.schema.json": {"source_type": "text", "raw_text": "recipe text", "hint_name": "菜名", "hint_ingredients": [], "hint_steps": [], "source_ref": "input"},
        "standardized_recipe.schema.json": {"dish_id": "dish_菜名", "name": "菜名", "ingredients": [{"name": "盐", "amount": 2, "unit": "g", "category": "seasoning"}], "steps": ["加盐" ]},
        "refined_recipe.schema.json": {"dish_id": "dish_菜名", "name": "菜名", "ingredients": [], "steps": ["翻炒"], "_refine_report": []},
        "structured_recipe.schema.json": structured,
        "canonical_recipe.schema.json": canonical,
        "standard_process_ir.schema.json": process,
        "artifact.schema.json": {"recipe_id": "dish_菜名", "device_id": "btbu", "schema_name": "btbu-artifact", "schema_version": "1", "payload": {"calls": []}},
        "diagnostic.schema.json": model_dict(Diagnostic("missing_tag", "warning", "tag is absent", DiagnosticLocation(phase_ord=1))),
    }


def test_all_eight_schemas_have_positive_and_negative_contract_examples() -> None:
    examples = _examples()
    schemas = sorted(SCHEMA_ROOT.glob("*.schema.json"))
    assert len(schemas) == 8
    assert {path.name for path in schemas} == set(examples)
    for path in schemas:
        schema = _read_json(path)
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        instance = examples[path.name]
        assert validator.is_valid(instance), path.name

        invalid = copy.deepcopy(instance)
        invalid.pop(schema["required"][0])
        assert not validator.is_valid(invalid), path.name


def test_structured_schema_accepts_every_gm01_fixture() -> None:
    schema = _read_json(SCHEMA_ROOT / "structured_recipe.schema.json")
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    files = sorted((ROOT / "tests/golden/baseline/compiler").glob("dish_*_graph.json"))
    for path in files:
        assert validator.is_valid(_read_json(path)), path.name


def test_canonical_schema_accepts_every_gm01_projection() -> None:
    schema = _read_json(SCHEMA_ROOT / "canonical_recipe.schema.json")
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    files = sorted((ROOT / "tests/golden/baseline/compiler").glob("dish_*_graph.json"))
    for path in files:
        structured = _read_json(path)
        canonical = canonical_dict(to_canonical(structured, _test_provenance(structured)))
        assert validator.is_valid(canonical), path.name
        assert to_legacy_final_json(to_canonical(structured, _test_provenance(structured))) == structured
