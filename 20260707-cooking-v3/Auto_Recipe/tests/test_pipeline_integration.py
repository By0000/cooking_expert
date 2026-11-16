"""
端到端集成测试：跑通 run_pipeline() 的完整7个阶段，只mock LLM，不碰真实网络。
这是回归测试的核心——改任何一个阶段的代码后，跑这个文件能快速确认整条链路
（字段传递、depends_on推断、schema校验、输出组装）没有被破坏。
"""
import json

import pytest

from pipeline.runner import run_pipeline

STANDARDIZE_RESPONSE = json.dumps({
    "name": "青椒炒肉丝",
    "ingredients": [
        {"name": "青椒", "amount": 150, "unit": "g", "category": "ingredient"},
        {"name": "猪肉", "amount": 500, "unit": "g", "category": "ingredient"},
    ],
    "steps": ["青椒切丝。", "猪肉切丝腌制。", "热锅翻炒肉丝。", "加入青椒丝炒熟。", "装盘点缀。"],
}, ensure_ascii=False)


def _make_structure_handler(phase_map: dict | None = None):
    """构造 structure task 的 mock 响应；phase_map 可覆盖 4b 阶段划分结果。"""
    default_phase_map = {"0": 1, "1": 1, "2": 2, "3": 2, "4": 3}

    def structure_handler(prompt):
        if "菜系" in prompt or "维度" in prompt:
            return json.dumps([{"dimension": "菜系", "value": "家常菜"}], ensure_ascii=False)
        if "固定三阶段模型" in prompt:
            return json.dumps(phase_map if phase_map is not None else default_phase_map)
        if "local_index" in prompt:
            if "青椒切丝" in prompt:
                return json.dumps([
                    {"local_index": 0, "actions": ["切"], "times": [],
                     "input_state": {"name": "青椒", "category": "ingredient"},
                     "output_state": {"name": "青椒丝", "category": "intermediate"},
                     "uncertain_depends_on_hint": ""},
                    {"local_index": 1, "actions": ["切", "腌制"], "times": [],
                     "input_state": {"name": "猪肉", "category": "ingredient"},
                     "output_state": {"name": "腌好的肉丝", "category": "intermediate"},
                     "uncertain_depends_on_hint": ""},
                ], ensure_ascii=False)
            if "装盘" in prompt:
                return json.dumps([
                    {"local_index": 0, "actions": ["装盘"], "times": [],
                     "input_state": {"name": "炒好的菜", "category": "intermediate"},
                     "output_state": {"name": "成品", "category": "intermediate"},
                     "uncertain_depends_on_hint": ""},
                ], ensure_ascii=False)
            return json.dumps([
                {"local_index": 0, "actions": ["翻炒"], "times": [],
                 "input_state": {"name": "腌好的肉丝", "category": "intermediate"},
                 "output_state": {"name": "炒熟的肉丝", "category": "intermediate"},
                 "uncertain_depends_on_hint": ""},
                {"local_index": 1, "actions": ["翻炒"], "times": [],
                 "input_state": {"name": "青椒丝", "category": "intermediate"},
                 "output_state": {"name": "炒好的菜", "category": "intermediate"},
                 "uncertain_depends_on_hint": ""},
            ], ensure_ascii=False)
        # 4c 抽象步骤聚类
        local_indices = [
            int(line.split(":", 1)[0])
            for line in prompt.splitlines()
            if line.split(":", 1)[0].strip().isdigit()
        ]
        return json.dumps({"阶段步骤": local_indices}, ensure_ascii=False)

    return structure_handler


def _register_full_success_handlers(fake_llm):
    fake_llm.register("standardize", STANDARDIZE_RESPONSE)
    fake_llm.register("classify", json.dumps({"step": "x", "task_category": ["other"], "need_processing": False}))
    fake_llm.register("structure", _make_structure_handler())


@pytest.fixture
def isolated_dirs(tmp_path, monkeypatch):
    """把所有落盘路径重定向到临时目录，测试不污染真实data/目录，也不用清理。"""
    import config.settings as settings
    for name in ("OUTPUT_DIR", "INTERMEDIATE_DIR", "REVIEW_DIR", "FAILED_DIR", "INPUT_DIR"):
        monkeypatch.setattr(settings, name, tmp_path / name)

    import storage.output_writer as output_writer_module
    import storage.intermediate as intermediate_module
    import review.queue as review_queue_module
    import review.failed_queue as failed_queue_module
    monkeypatch.setattr(output_writer_module, "OUTPUT_DIR", tmp_path / "OUTPUT_DIR")
    monkeypatch.setattr(intermediate_module, "INTERMEDIATE_DIR", tmp_path / "INTERMEDIATE_DIR")
    monkeypatch.setattr(review_queue_module, "REVIEW_DIR", tmp_path / "REVIEW_DIR")
    monkeypatch.setattr(failed_queue_module, "FAILED_DIR", tmp_path / "FAILED_DIR")
    return tmp_path


def test_full_pipeline_success_produces_output_json(fake_llm, isolated_dirs):
    _register_full_success_handlers(fake_llm)

    result = run_pipeline(raw_content={
        "name": "青椒炒肉丝",
        "recipeIngredient": ["150g青椒", "500g猪肉"],
        "recipeInstructions": ["青椒切丝。", "猪肉切丝腌制。", "热锅翻炒肉丝。", "加入青椒丝一起炒熟。", "装盘点缀。"],
    }, input_type="structured_json")

    assert result["status"] == "ok", result.get("issues")
    final_json = json.loads((isolated_dirs / "OUTPUT_DIR" / "dish_青椒炒肉丝_graph.json").read_text(encoding="utf-8"))
    assert final_json["dish"]["name"] == "青椒炒肉丝"
    assert len(final_json["phases"]) == 3

    # depends_on应该已经通过状态池规则推断出来，而不是空的
    ph2_steps = final_json["steps"]["dish_青椒炒肉丝_ph2_ab0"]
    assert ph2_steps[1]["depends_on"] == ["s0"]


def test_pipeline_stops_at_review_when_validation_fails(fake_llm, isolated_dirs):
    """故意让必填阶段「备菜」(ord=1) 为空，验证流水线会在阶段5后停在pending_review，
    而不是继续往下走产出一份有问题的最终JSON。"""
    _register_full_success_handlers(fake_llm)
    fake_llm.register("structure", _make_structure_handler(
        {"0": 2, "1": 2, "2": 2, "3": 2, "4": 2},  # 故意不给 ord=1（备菜）
    ))

    result = run_pipeline(raw_content={
        "name": "青椒炒肉丝",
        "recipeIngredient": ["150g青椒", "500g猪肉"],
        "recipeInstructions": ["青椒切丝。", "猪肉切丝腌制。", "热锅翻炒肉丝。", "加入青椒丝一起炒熟。", "装盘点缀。"],
    }, input_type="structured_json")

    assert result["status"] == "pending_review"
    assert any(i["stage"] == "phase_coverage" for i in result["issues"])


def test_pipeline_proceeds_when_only_beautify_phase_missing(fake_llm, isolated_dirs):
    """仅「美化」(ord=3) 缺失，备菜/烹调齐全且聚类完整，流水线应正常产出 ok。"""
    _register_full_success_handlers(fake_llm)
    fake_llm.register("standardize", json.dumps({
        "name": "青椒炒肉丝",
        "ingredients": [
            {"name": "青椒", "amount": 150, "unit": "g", "category": "ingredient"},
            {"name": "猪肉", "amount": 500, "unit": "g", "category": "ingredient"},
        ],
        "steps": ["青椒切丝。", "猪肉切丝腌制。", "热锅翻炒肉丝。", "加入青椒丝一起炒熟。"],
    }, ensure_ascii=False))
    fake_llm.register("structure", _make_structure_handler(
        {"0": 1, "1": 1, "2": 2, "3": 2},  # 不给 ord=3，但 ord=1/2 齐全
    ))

    result = run_pipeline(raw_content={
        "name": "青椒炒肉丝",
        "recipeIngredient": ["150g青椒", "500g猪肉"],
        "recipeInstructions": ["青椒切丝。", "猪肉切丝腌制。", "热锅翻炒肉丝。", "加入青椒丝一起炒熟。"],
    }, input_type="structured_json")

    assert result["status"] == "ok", result.get("issues")


def test_pipeline_sends_to_failed_queue_when_standardize_raises(fake_llm, isolated_dirs):
    """standardize返回的steps为空时standardizer.py会抛ValueError，验证流水线正确转入失败队列。"""
    fake_llm.register("standardize", json.dumps({"name": "坏菜谱", "ingredients": [], "steps": []}))

    result = run_pipeline(raw_content={"name": "坏菜谱", "steps": ["任意"]}, input_type="structured_json")

    assert result["status"] == "failed"
    assert result["stage"] == "standardize"
    assert (isolated_dirs / "FAILED_DIR").exists()
