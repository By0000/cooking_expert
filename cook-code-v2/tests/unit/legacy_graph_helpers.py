"""Read-only historical references and explicitly isolated contract fixtures."""
from copy import deepcopy
import json
import os
from pathlib import Path

from cooking.compiler.constants import PHASE_DEFINITIONS

OLD = Path(os.environ.get("COOKING_LEGACY_ROOT", Path(__file__).resolve().parents[2]))
JSON_ROOT = OLD / "20260707-cooking-v3/Auto_Recipe/data/graph_data/json"
SERVER = OLD / "20260707-cooking-v3/cooking/server.py"
SVG_ROOT = OLD / "20260707-cooking-v3/Auto_Recipe/data/graph_data/svg"


def strict_fixture(source):
    """Test-only input for new strict writes; never changes baseline files or dependencies."""
    document = deepcopy(source)
    document['phases'] = deepcopy(PHASE_DEFINITIONS)
    for group in document['steps'].values():
        for step in group:
            for state in (step['input_state'], step['output_state']):
                if state['category'] not in {'ingredient', 'seasoning', 'intermediate'}:
                    state['category'] = 'intermediate'
    return document


def historical(name="宫保鸡丁"):
    candidate = JSON_ROOT / f"dish_{name}_graph.json"
    if not candidate.exists():
        candidates = sorted((OLD / "tests" / "golden" / "baseline" / "standard_process").glob("*/source_graph.json"))
        if not candidates:
            raise FileNotFoundError(candidate)
        candidate = candidates[0]
    return json.loads(candidate.read_text(encoding="utf-8-sig"))


def contract_sample():
    # A test-only derivative. It is never called a repaired historical asset.
    document = deepcopy(historical())
    document["phases"] = deepcopy(PHASE_DEFINITIONS)
    for group in document["steps"].values():
        for step in group:
            step["depends_on"] = []
            for state in (step["input_state"], step["output_state"]):
                if state["category"] not in {"ingredient", "seasoning", "intermediate"}:
                    state["category"] = "intermediate"
    return document
