from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
from pathlib import Path
import json


SAFE_STAGE_NAMES = ("01_draft.json", "02_standardized.json", "03_refined.json", "04_structured.json")


@dataclass(frozen=True)
class AssetRecord:
    source_path: str
    sha256: str
    stage: str
    generation_group: str
    suitable_for: str
    source_uncertainty: str


def _hash(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def collect_inventory(old_root: Path) -> dict:
    auto = old_root / "20260707-cooking-v3" / "Auto_Recipe"
    records: list[AssetRecord] = []
    intermediate = auto / "data" / "intermediate"
    for dish_dir in sorted(path for path in intermediate.iterdir() if path.is_dir()):
        for stage_name in SAFE_STAGE_NAMES:
            path = dish_dir / stage_name
            if not path.is_file():
                continue
            records.append(AssetRecord(
                source_path=path.relative_to(old_root).as_posix(),
                sha256=_hash(path),
                stage=stage_name.removesuffix(".json"),
                generation_group=dish_dir.name,
                suitable_for="same-directory stage lineage; replay input/output evidence only",
                source_uncertainty="stage artifact does not contain a recorded LLM response sequence",
            ))

    for path in sorted((auto / "data" / "input").glob("*.txt")):
        records.append(AssetRecord(
            source_path=path.relative_to(old_root).as_posix(),
            sha256=_hash(path),
            stage="raw_input",
            generation_group=path.stem,
            suitable_for="raw-input identity and controlled adapter tests",
            source_uncertainty="input-to-stage generation timestamp/commit is not recorded",
        ))

    review_dir = auto / "data" / "review"
    for path in sorted(review_dir.glob("*_review.json")):
        records.append(AssetRecord(
            source_path=path.relative_to(old_root).as_posix(),
            sha256=_hash(path),
            stage="human_review",
            generation_group=path.stem.removesuffix("_review"),
            suitable_for="review payload shape and safe human-resolution semantics",
            source_uncertainty="review payload is not a complete raw-input/LLM-response recording",
        ))

    # These are deliberately inventory-only references; they are never replay inputs.
    for directory, suitable in (("output", "device/graph downstream evidence only"), ("device_execution", "device mapping only")):
        base = auto / "data" / ("graph_data/json" if directory == "output" else directory)
        if not base.exists():
            continue
        for path in sorted(base.glob("*.json")):
            records.append(AssetRecord(
                source_path=path.relative_to(old_root).as_posix(),
                sha256=_hash(path),
                stage=directory,
                generation_group="unknown",
                suitable_for=suitable,
                source_uncertainty="not asserted to be same generation as intermediate artifacts; not pure Compiler output",
            ))

    return {
        "schema_version": "V2-3-replay-inventory-1",
        "old_root_reference": "D:/work/cooking-code",
        "records": [asdict(item) for item in records],
        "counts": {
            "stage_artifacts": sum(item.stage in {name.removesuffix(".json") for name in SAFE_STAGE_NAMES} for item in records),
            "raw_inputs": sum(item.stage == "raw_input" for item in records),
            "human_review": sum(item.stage == "human_review" for item in records),
            "downstream_non_compiler": sum(item.stage in {"output", "device_execution"} for item in records),
        },
    }


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    old_root = Path(r"D:\work\cooking-code")
    output = root / "tests" / "replay" / "asset_inventory.json"
    output.write_text(json.dumps(collect_inventory(old_root), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
