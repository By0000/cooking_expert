"""Freeze the read-only legacy stage assets used by the controlled replay."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OLD = Path(r"D:\work\cooking-code\20260707-cooking-v3\Auto_Recipe")
OUT = ROOT / "tests" / "replay" / "fixtures"


def sha256(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    dishes = sorted((p for p in (OLD / "data" / "intermediate").iterdir() if p.is_dir()), key=lambda p: p.name)
    records = []
    for index, dish in enumerate(dishes, 1):
        case = f"historical-{index:02d}"
        target = OUT / case
        target.mkdir(parents=True, exist_ok=True)
        for stage in ("03_refined", "04_structured"):
            source = dish / f"{stage}.json"
            destination = target / f"{stage}.json"
            destination.write_bytes(source.read_bytes())
            records.append({
                "fixture": case,
                "path": destination.relative_to(ROOT).as_posix(),
                "source_path": source.relative_to(OLD).as_posix(),
                "sha256": sha256(destination),
                "stage": stage,
                "provenance_kind": "historical_stage_replay",
                "source_uncertainty": "stage artifact; no original LLM recording",
            })

    # Synthetic fixtures are copied from already frozen contract assets.
    for case, source in {
        "abnormal-input": ROOT / "tests" / "golden" / "samples" / "abnormal-input.json",
        "llm-malformed-response": ROOT / "tests" / "fixtures" / "llm" / "malformed-response.json",
    }.items():
        target = OUT / case
        target.mkdir(parents=True, exist_ok=True)
        destination = target / "input.json"
        destination.write_bytes(source.read_bytes())
        records.append({
            "fixture": case,
            "path": destination.relative_to(ROOT).as_posix(),
            "source_path": source.relative_to(ROOT).as_posix(),
            "sha256": sha256(destination),
            "stage": "contract",
            "provenance_kind": "synthetic_contract_case",
            "source_uncertainty": "independently frozen contract input",
        })
    review_candidates = sorted((OLD / "data" / "review").glob("*_review.json"))
    review_source = next((candidate for candidate in review_candidates
                          if json.loads(candidate.read_text(encoding="utf-8")).get("status") == "resolved"), None)
    # The review record is evidence for the human-resolution branch only.
    if review_source is not None and review_source.is_file():
        target = OUT / "historical-real-sample"
        target.mkdir(parents=True, exist_ok=True)
        destination = target / "review.json"
        destination.write_bytes(review_source.read_bytes())
        records.append({
            "fixture": "historical-real-sample",
            "path": destination.relative_to(ROOT).as_posix(),
            "source_path": review_source.relative_to(OLD).as_posix(),
            "sha256": sha256(destination),
            "stage": "human_review",
            "provenance_kind": "historical_stage_replay",
            "source_uncertainty": "review payload is not a complete raw-input/LLM-response recording",
        })
    (OUT / "manifest.json").write_text(json.dumps({"schema": "GM-01b-fixtures-1", "records": records}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

