"""阶段3 步骤精细化测试：分类 + 按优先级选任务 + 具体任务改写逻辑。"""
import json

from cooking.compiler.refine.classifier import classify_step
from cooking.compiler.refine.refiner import refine_recipe
from cooking.compiler.refine.task_registry import get_task_instance
from cooking.compiler.refine.temperature_task import TemperatureRefineTask

RECIPE = {"name": "青椒炒肉丝", "ingredients": [{"name": "青椒"}, {"name": "猪肉"}]}


def test_classify_step_need_processing(fake_llm):
    fake_llm.register("classify", json.dumps(
        {"step": "大火炒一会儿", "task_category": ["temperature", "time"], "need_processing": True}
    ))
    result = classify_step(RECIPE, "大火炒一会儿")
    assert result["need_processing"] is True
    assert "temperature" in result["task_category"]


def test_classify_step_malformed_response_falls_back_to_other(fake_llm):
    """分类LLM重试耗尽时应该退化成'不处理'，不能让流水线在这里崩掉。"""
    fake_llm.register("classify", "不是JSON也不是数组")
    result = classify_step(RECIPE, "随便一个步骤", max_retry=1)
    assert result == {"step": "随便一个步骤", "task_category": ["other"], "need_processing": False}


def test_task_registry_priority_order():
    """shape优先级高于temperature（TASK_PRIORITY顺序），命中两个类别时只选shape。"""
    task = get_task_instance(["temperature", "shape"])
    assert task.task_name == "shape"


def test_task_registry_no_match_returns_none():
    assert get_task_instance(["other"]) is None


def test_temperature_task_compresses_range_to_midpoint():
    task = TemperatureRefineTask()
    result = task.extract_prediction("热锅下油，160-180°C炒制")
    assert "170°C" in result
    assert "160-180" not in result


def test_refine_recipe_end_to_end(fake_llm):
    """验证refiner.py编排：need_processing=False的步骤原样保留，=True的步骤被改写。"""
    def classify_handler(prompt):
        # 只匹配「待判断步骤」行，避免 prompt 模板里的示例词「大火」误触发
        if "待判断步骤：大火" in prompt:
            return json.dumps({"step": "x", "task_category": ["temperature"], "need_processing": True})
        return json.dumps({"step": "x", "task_category": ["other"], "need_processing": False})

    fake_llm.register("classify", classify_handler)
    fake_llm.register("refine", "大火炒制" + " -> 180°C炒制")

    recipe = dict(RECIPE, steps=["青椒切丝。", "大火炒制。"])
    result = refine_recipe(recipe)

    assert result["steps"][0] == "青椒切丝。"          # 未处理，原样保留
    assert "180°C" in result["steps"][1]              # 已被精细化任务改写
    assert len(result["_refine_report"]) == 2
