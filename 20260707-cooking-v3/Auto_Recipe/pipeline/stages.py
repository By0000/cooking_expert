"""
把每个阶段包装成 (dish_id, stage_name, callable) 的统一形式，供 runner.py 编排。
任何一步抛异常都会被 runner 捕获并送入失败队列，这里只管实现阶段本身的逻辑。
"""
from adapters.base import RecipeDraft
from adapters.dispatcher import dispatch_file, dispatch_raw
from refine.refiner import refine_recipe
from standardize.standardizer import standardize
from storage.intermediate import save_stage
from structure.structurer import structure_recipe
from validation.validator import validate_recipe_graph


def stage_adapt(file_path: str = "", raw_content=None, input_type: str = "") -> RecipeDraft:
    if file_path:
        return dispatch_file(file_path, input_type=input_type)
    return dispatch_raw(raw_content, input_type=input_type)


def stage_standardize(draft: RecipeDraft, max_retry: int) -> dict:
    recipe = standardize(draft, max_retry=max_retry)
    save_stage(recipe["dish_id"], "draft", draft)
    save_stage(recipe["dish_id"], "standardized", recipe)
    return recipe


def stage_refine(recipe: dict) -> dict:
    refined = refine_recipe(recipe)
    save_stage(recipe["dish_id"], "refined", refined)
    return refined


def stage_structure(recipe: dict) -> dict:
    structured = structure_recipe(recipe)
    save_stage(recipe["dish_id"], "structured", structured)
    return structured


def stage_validate(structured: dict) -> list:
    return validate_recipe_graph(structured)
