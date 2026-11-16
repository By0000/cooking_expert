"""落盘最终图谱JSON到 data/output/{dish_id}_graph.json。"""
import json
from pathlib import Path

from config.settings import OUTPUT_DIR, REFINED_DIR


def save_refined_recipe(recipe: dict) -> Path:
    """Persist the LLM-refined recipe that becomes the pipeline's next input."""
    REFINED_DIR.mkdir(parents=True, exist_ok=True)
    dish_id = recipe["dish_id"]
    path = REFINED_DIR / f"{dish_id}_refined.json"
    path.write_text(json.dumps(recipe, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def save_final_json(final_json: dict) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    dish_id = final_json["dish"]["dish_id"]
    path = OUTPUT_DIR / f"{dish_id}_graph.json"
    path.write_text(json.dumps(final_json, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
