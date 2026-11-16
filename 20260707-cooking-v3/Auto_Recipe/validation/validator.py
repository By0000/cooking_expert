"""
阶段5：校验与自检。纯代码规则，不调用LLM。产出 issue 列表交给阶段6处理，
不直接抛异常中断流水线（除非 schema 校验都过不了，那种情况数据已经严重损坏）。
"""
import jsonschema

from validation.issue import Issue
from validation.schema import TAGS_SCHEMA, PHASES_SCHEMA, ABSTRACTS_SCHEMA, STEPS_SCHEMA


def _validate_schema(data, schema, stage: str, label: str) -> list[Issue]:
    try:
        jsonschema.validate(data, schema)
        return []
    except jsonschema.ValidationError as e:
        return [Issue(stage=stage, severity="error", message=f"{label} schema校验失败: {e.message}")]


def validate_recipe_graph(structured: dict) -> list[Issue]:
    issues: list[Issue] = []

    issues += _validate_schema(structured["tags"], TAGS_SCHEMA, "schema", "tags")
    issues += _validate_schema(structured["phases"], PHASES_SCHEMA, "schema", "phases")

    for ord_, ab_list in structured["abstracts"].items():
        clean_list = [{"name": a["name"]} for a in ab_list]
        issues += _validate_schema(clean_list, ABSTRACTS_SCHEMA, "schema", f"abstracts[ord={ord_}]")

    for abstract_id, step_list in structured["steps"].items():
        clean_list = [{k: v for k, v in s.items() if not k.startswith("_")} for s in step_list]
        issues += _validate_schema(clean_list, STEPS_SCHEMA, "schema", f"steps[{abstract_id}]")

    issues += [Issue(**i) if isinstance(i, dict) else i for i in _collect_cluster_issues(structured)]
    issues += _check_phase_coverage(structured["phases"], structured["abstracts"])
    issues += _check_state_chain(structured["steps"])
    issues += _check_depends_on_reference(structured["steps"])
    issues += _check_llm_uncertain_hints(structured["steps"])

    return issues


def _collect_cluster_issues(structured: dict) -> list[dict]:
    """把 structurer.py 阶段4c产出的聚类一致性问题（_structure_issues）转成统一Issue格式。"""
    result = []
    for item in structured.get("_structure_issues", []):
        result.append({
            "stage": "4c_abstracts", "severity": "error",
            "message": f"phase_ord={item['phase_ord']} 抽象步骤聚类覆盖不完整: {item['details']}",
            "context": {"phase_ord": item["phase_ord"]},
        })
    return result


def _abstracts_for_ord(abstracts: dict, ord_: int) -> list:
    """兼容 int ord（流水线内部）与 str ord（assembler 落盘 JSON）两种 key 形态。"""
    ab_list = abstracts.get(ord_)
    if ab_list:
        return ab_list
    return abstracts.get(str(ord_), [])


_OPTIONAL_PHASE_ORD = {3}


def _check_phase_coverage(phases: list[dict], abstracts: dict) -> list[Issue]:
    """备菜(ord=1) 与 烹调(ord=2) 必须非空；美化(ord=3) 允许为空。
    必填阶段为空说明 phase 划分或聚类严重失衡，记为 error。"""
    issues = []
    for phase in phases:
        ord_ = phase["ord"]
        if ord_ in _OPTIONAL_PHASE_ORD:
            continue
        ab_list = _abstracts_for_ord(abstracts, ord_)
        if not ab_list:
            issues.append(Issue(
                stage="phase_coverage", severity="error",
                message=f"阶段「{phase['name']}」(ord={ord_}) 没有任何抽象步骤",
                context={"phase_ord": ord_},
            ))
    return issues


def _check_state_chain(steps_by_abstract: dict) -> list[Issue]:
    """状态链完整性：同一抽象步骤内，后一步的 input_state.name 若为空，标记断链。
    跨抽象步骤的状态引用交给 state_pool 在构建时处理，这里只做兜底检查。"""
    issues = []
    for abstract_id, step_list in steps_by_abstract.items():
        for step in step_list:
            input_name = (step.get("input_state") or {}).get("name", "").strip()
            output_name = (step.get("output_state") or {}).get("name", "").strip()
            if not input_name:
                issues.append(Issue(
                    stage="state_chain", severity="error",
                    message=f"步骤缺少input_state.name",
                    context={"abstract_id": abstract_id, "step_id": step.get("step_id")},
                ))
            if not output_name:
                issues.append(Issue(
                    stage="state_chain", severity="warning",
                    message=f"步骤缺少output_state.name",
                    context={"abstract_id": abstract_id, "step_id": step.get("step_id")},
                ))
    return issues


def _check_depends_on_reference(steps_by_abstract: dict) -> list[Issue]:
    """depends_on引用的step_id必须在同一抽象步骤分组内存在（当前实现depends_on只在组内建立）。"""
    issues = []
    for abstract_id, step_list in steps_by_abstract.items():
        valid_ids = {s["step_id"] for s in step_list}
        for step in step_list:
            for dep in step.get("depends_on", []):
                if dep not in valid_ids:
                    issues.append(Issue(
                        stage="depends_on", severity="error",
                        message=f"depends_on引用了不存在的step_id: {dep}",
                        context={"abstract_id": abstract_id, "step_id": step.get("step_id")},
                    ))
    return issues


def _check_llm_uncertain_hints(steps_by_abstract: dict) -> list[Issue]:
    """steps.py 阶段4d里LLM标注的“不确定依赖提示”，规则无法自动处理，全部转成warning级issue，
    供阶段6人工审核参考（这类问题不阻断自动放行，但要留痕）。"""
    issues = []
    for abstract_id, step_list in steps_by_abstract.items():
        for step in step_list:
            hint = step.get("_llm_depends_on_hint", "")
            if hint:
                issues.append(Issue(
                    stage="uncertain_depends_on", severity="warning",
                    message=f"LLM提示存在未规则化的依赖关系: {hint}",
                    context={"abstract_id": abstract_id, "step_id": step.get("step_id")},
                ))
    return issues
