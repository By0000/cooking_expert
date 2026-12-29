from __future__ import annotations

import hashlib
import json
from pathlib import Path

PHASE_DEFINITIONS = [
    {"name": "备菜", "ord": 1, "description": "原料清洗、切配、预处理"},
    {"name": "烹调", "ord": 2, "description": "加热烹制、翻炒煎炸、调味入味的过程"},
    {"name": "美化", "ord": 3, "description": "装盘、点缀、摆盘"},
]


def _sha(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def analyze(root: Path, old_root: Path) -> dict:
    baseline = root / "tests" / "golden" / "baseline" / "compiler"
    expected = {item["ord"]: item for item in PHASE_DEFINITIONS}
    self_loops = []
    phase_mismatches = []
    for path in sorted(baseline.glob("dish_*_graph.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for abstract_id, steps in data.get("steps", {}).items():
            for step in steps:
                if step.get("step_id") in step.get("depends_on", []):
                    self_loops.append({"file": path.name, "abstract_id": abstract_id, "step_id": step.get("step_id")})
        differences = []
        for phase in data.get("phases", []):
            current = expected.get(phase.get("ord"))
            if current and (phase.get("name") != current["name"] or phase.get("description", "") != current["description"]):
                differences.append({"ord": phase.get("ord"), "recorded": phase, "current": current})
        if differences:
            phase_mismatches.append({"file": path.name, "differences": differences})

    generation_mismatches = []
    auto = old_root / "20260707-cooking-v3" / "Auto_Recipe" / "data"
    for dish_dir in sorted((auto / "intermediate").glob("dish_*")):
        structured = dish_dir / "04_structured.json"
        output = auto / "output" / f"{dish_dir.name}_graph.json"
        if structured.is_file() and output.is_file() and _sha(structured) != _sha(output):
            generation_mismatches.append({
                "dish": dish_dir.name,
                "intermediate_path": structured.relative_to(old_root).as_posix(),
                "intermediate_sha256": _sha(structured),
                "output_path": output.relative_to(old_root).as_posix(),
                "output_sha256": _sha(output),
                "interpretation": "generation mismatch; output is not assumed to be the same pure Compiler generation",
            })
    return {"schema_version": "V2-3-golden-analysis-1", "frozen_files": 53, "self_loop_count": len(self_loops), "self_loops": self_loops, "phase_mismatch_file_count": len(phase_mismatches), "phase_mismatches": phase_mismatches, "intermediate_output_mismatch_count": len(generation_mismatches), "intermediate_output_mismatches": generation_mismatches}


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    output = root / "tests" / "replay" / "golden_analysis.json"
    result = analyze(root, Path(r"D:\work\cooking-code"))
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("frozen_files", "self_loop_count", "phase_mismatch_file_count", "intermediate_output_mismatch_count")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
