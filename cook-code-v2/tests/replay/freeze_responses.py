"""Freeze ordered, derived historical boundary responses for all nine dishes."""
import json
import hashlib
from pathlib import Path

from replay.replay_harness import FIXTURES, execute_pair, freeze_response_case


def main() -> None:
    differences = []
    for index in range(1, 10):
        case = f"historical-{index:02d}"
        print(freeze_response_case(case))
        pair = execute_pair(case)
        differences.extend({"fixture": case, **item} for item in pair["dependency_differences"])
    (FIXTURES / "approved_dependency_differences.json").write_text(
        json.dumps({"schema": "GM-01b-approved-differences-1", "differences": differences}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    manifest_path = FIXTURES / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    known = {(record["fixture"], record["path"]) for record in manifest["records"]}
    for index in range(1, 10):
        case = f"historical-{index:02d}"
        response_path = FIXTURES / case / "responses.json"
        relative = response_path.relative_to(FIXTURES.parents[2]).as_posix()
        if (case, relative) not in known:
            manifest["records"].append({
                "fixture": case,
                "path": relative,
                "source_path": f"{case}/03_refined.json + {case}/04_structured.json",
                "sha256": "sha256:" + hashlib.sha256(response_path.read_bytes()).hexdigest(),
                "stage": "derived_response_table",
                "provenance_kind": "derived_from_recorded_stage_artifact",
                "source_uncertainty": "fixed payloads derived from frozen adjacent stage artifacts; not raw historical LLM recordings",
            })
        else:
            for record in manifest["records"]:
                if record["fixture"] == case and record["path"] == relative:
                    record["sha256"] = "sha256:" + hashlib.sha256(response_path.read_bytes()).hexdigest()
    differences_path = FIXTURES / "approved_dependency_differences.json"
    relative = differences_path.relative_to(FIXTURES.parents[2]).as_posix()
    if not any(record["path"] == relative for record in manifest["records"]):
        manifest["records"].append({
            "fixture": "approved-dependency-differences",
            "path": relative,
            "source_path": "historical-01..historical-09/responses.json + actual old/V2 execution",
            "sha256": "sha256:" + hashlib.sha256(differences_path.read_bytes()).hexdigest(),
            "stage": "dependency-diff-report",
            "provenance_kind": "historical_stage_replay",
            "source_uncertainty": "execution result derived from controlled replay",
        })
    else:
        for record in manifest["records"]:
            if record["path"] == relative:
                record["sha256"] = "sha256:" + hashlib.sha256(differences_path.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

