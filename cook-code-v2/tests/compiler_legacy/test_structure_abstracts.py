"""阶段4c 抽象步骤聚类测试，重点覆盖一致性检查逻辑。"""
import json

from cooking.compiler.structure.abstracts import cluster_abstracts, check_cluster_coverage


def test_cluster_abstracts_happy_path(fake_llm):
    fake_llm.register("structure", json.dumps({"预处理": [0, 1], "翻炒": [2]}, ensure_ascii=False))
    clusters = cluster_abstracts(["切菜", "腌制", "炒菜"])
    assert clusters == {"预处理": [0, 1], "翻炒": [2]}


def test_cluster_abstracts_empty_input_returns_empty():
    assert cluster_abstracts([]) == {}


def test_cluster_abstracts_llm_failure_falls_back_to_single_group(fake_llm):
    """LLM失败时兜底成一个大分组，保证流水线不中断，问题交给coverage检查暴露。"""
    fake_llm.register("structure", "崩溃响应", )
    clusters = cluster_abstracts(["s1", "s2"], max_retry=1)
    assert clusters == {"未分类步骤": [0, 1]}


def test_check_cluster_coverage_detects_missing_index():
    issues = check_cluster_coverage({"组1": [0]}, total_steps=2)
    assert len(issues) == 1
    assert "遗漏" in issues[0]


def test_check_cluster_coverage_detects_duplicate_index():
    issues = check_cluster_coverage({"组1": [0, 1], "组2": [1]}, total_steps=2)
    assert any("重复" in i for i in issues)


def test_check_cluster_coverage_clean_case_returns_empty():
    issues = check_cluster_coverage({"组1": [0, 1]}, total_steps=2)
    assert issues == []
