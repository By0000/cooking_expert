#!/usr/bin/env python3
"""
并行烹饪推理对比实验：裸LLM vs 扁平图+LLM vs 超图结构+LLM

验证问题：给定同一抽象步骤内的两个具体步骤，判断它们能否并行执行。
Ground truth 由人工重新标注（原 hypergraph.json 里的"下一步"边与其自身
parallel_groups 标注矛盾，已弃用，见对话记录）。

用法：
    python workspace/experiments/parallel_cooking_eval.py

依赖：项目根目录的 config.json 需要配置好至少一个可用渠道的 api_key。
"""
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

from llm_client import call_llm, parse_response, get_channel  # noqa: E402

RECIPE_JSON = ROOT / "workspace" / "recipes" / "0_青椒炒肉丝_hypergraph.json"
COOKING_JSON = ROOT / "workspace" / "recipes" / "0_青椒炒肉丝_cooking.json"

# ── Ground truth（人工重新标注，理由见脚本头部注释） ──────────────
# 每项：(抽象步骤名, 步骤A id, 步骤B id, 正确判定)
GOLDEN_PAIRS = [
    {
        "abstract": "姜蒜切制",
        "a": "tr_stage_01_dish_qingjiao_chaorousi_00_s00",  # 生姜切丝
        "b": "tr_stage_01_dish_qingjiao_chaorousi_00_s01",  # 蒜切片
        "label": "parallel",
        "reason": "两步骤输入食材(生姜/蒜)互不重叠，无数据依赖",
    },
    {
        "abstract": "青红椒切丝",
        "a": "tr_stage_01_dish_qingjiao_chaorousi_01_s00",  # 青椒切丝
        "b": "tr_stage_01_dish_qingjiao_chaorousi_01_s01",  # 红椒切丝
        "label": "parallel",
        "reason": "两步骤输入食材(青椒/红椒)互不重叠，无数据依赖",
    },
    {
        "abstract": "猪肉切丝腌拌",
        "a": "tr_stage_01_dish_qingjiao_chaorousi_02_s00",  # 猪肉切丝
        "b": "tr_stage_01_dish_qingjiao_chaorousi_02_s01",  # 加盐淀粉料酒拌匀
        "label": "sequential",
        "reason": "后者输入(肉丝)=前者输出，存在数据依赖",
    },
    {
        "abstract": "热油爆香姜蒜",
        "a": "tr_stage_02_dish_qingjiao_chaorousi_00_s00",  # 加热食用油
        "b": "tr_stage_02_dish_qingjiao_chaorousi_00_s01",  # 放入姜蒜爆香
        "label": "sequential",
        "reason": "后者输入(160℃热油)=前者输出，存在数据依赖",
    },
]

RESPONSE_FORMAT_HINT = (
    "请只回答 JSON，格式为 {\"verdict\": \"parallel\" 或 \"sequential\", \"reason\": \"一句话理由\"}，"
    "不要输出任何其他文字。"
)


def load_hypergraph() -> dict:
    return json.loads(RECIPE_JSON.read_text("utf-8"))["hypergraph"]


def load_cooking_text() -> dict:
    return json.loads(COOKING_JSON.read_text("utf-8"))


def _layer(hg: dict, layer_key: str) -> dict:
    for layer in hg["project_layers"]:
        if layer["layer"] == layer_key:
            return layer
    raise KeyError(layer_key)


def find_step_label(hg: dict, step_id: str) -> str:
    for node in _layer(hg, "L4")["nodes"]:
        if node["node_id"] == step_id:
            return node["label"]
    return step_id


# ── 三种输入构造方式 ──────────────────────────────────────────

def build_bare_llm_prompt(cooking: dict, a_label: str, b_label: str) -> str:
    """裸LLM：只给菜谱原始文本，不给任何图结构。"""
    steps_text = "\n".join(f"{i+1}. {s}" for i, s in enumerate(cooking["recipeInstructions"]))
    return (
        f"这是菜谱《{cooking['name']}》的步骤：\n{steps_text}\n\n"
        f"请判断步骤「{a_label}」和步骤「{b_label}」这两个具体操作能否并行执行"
        f"（即两人分头同时做，互不干扰、无先后依赖）。\n{RESPONSE_FORMAT_HINT}"
    )


def build_flat_triples_prompt(hg: dict, dish_name: str, a_id: str, b_id: str, a_label: str, b_label: str) -> str:
    """扁平图+LLM：把该菜品L4层的输入/输出边导出为无层级标注的三元组列表。"""
    l4 = _layer(hg, "L4")
    node_label = {n["node_id"]: n["label"] for n in l4["nodes"]}
    triples = []
    for e in l4["edges"]:
        src = node_label.get(e["source_node_id"], e["source_node_id"])
        tgt = node_label.get(e["target_node_id"], e["target_node_id"])
        if e["relation_type"] in ("输入", "输出"):
            triples.append(f"({src}, {e['relation_type']}, {tgt})")
    triples_text = "\n".join(triples)
    return (
        f"这是菜品《{dish_name}》的知识图谱三元组列表（头实体, 关系, 尾实体）：\n{triples_text}\n\n"
        f"请判断步骤「{a_label}」和步骤「{b_label}」这两个具体操作能否并行执行"
        f"（即两人分头同时做，互不干扰、无先后依赖）。\n{RESPONSE_FORMAT_HINT}"
    )


def build_hypergraph_prompt(hg, dish_name, abstract_name, a_id, b_id, a_label, b_label) -> str:
    """超图结构+LLM：显式给出输入/输出状态数据流（超图特有的分层语义），
    而不是像扁平图那样把关系拍平成无方向语义的三元组。"""
    l4 = _layer(hg, "L4")
    node_by_id = {n["node_id"]: n for n in l4["nodes"]}

    def io_desc(step_id: str) -> str:
        ins, outs = [], []
        for e in l4["edges"]:
            if e["source_node_id"] != step_id:
                continue
            tgt = node_by_id.get(e["target_node_id"], {}).get("label", e["target_node_id"])
            if e["relation_type"] == "输入":
                ins.append(tgt)
            elif e["relation_type"] == "输出":
                outs.append(tgt)
        return f"输入状态={ins or '无'}，输出状态={outs or '无'}"

    return (
        f"这是菜品《{dish_name}》超图中抽象步骤「{abstract_name}」下的两个具体步骤（L4层），"
        f"每个步骤都记录了它在数据流上消耗和产出的食材状态节点：\n"
        f"- 步骤A「{a_label}」：{io_desc(a_id)}\n"
        f"- 步骤B「{b_label}」：{io_desc(b_id)}\n\n"
        f"判断规则：若两个步骤的输入/输出状态节点无任何重叠（互不消耗对方产出、不共享同一输入），"
        f"则可并行；只要存在一方的输入等于另一方的输出，或共享同一输入食材的先后处理，则为顺序。\n"
        f"请据此判断步骤A和步骤B能否并行执行。\n{RESPONSE_FORMAT_HINT}"
    )


# ── 调用与解析 ─────────────────────────────────────────────

async def ask(prompt: str, task: str = "agent") -> dict:
    """调用配置好的LLM渠道，解析出 {verdict, reason}。默认走 task_mapping.agent（当前是
    唯一配了 api_key 的 glm 渠道）。如果你给 deepseek/siliconflow 配了 key，可以换成
    task='reasoning' 跑对比，或者在 main() 里循环多个 task 值。"""
    ch = get_channel(task)
    resp = await call_llm(task=task, system="你是一名精通中式烹饪工艺的助手。", messages=[
        {"role": "user", "content": prompt}
    ])
    parsed = parse_response(resp, protocol=ch["protocol"])
    text = parsed["text"].strip()
    try:
        start, end = text.index("{"), text.rindex("}") + 1
        data = json.loads(text[start:end])
        verdict = data.get("verdict", "").strip().lower()
        reason = data.get("reason", "")
    except (ValueError, json.JSONDecodeError):
        verdict, reason = "unparsed", text[:200]
    return {"verdict": verdict, "reason": reason, "raw": text}


# ── 主流程 ─────────────────────────────────────────────────

async def run_one_pair(hg: dict, cooking: dict, pair: dict) -> dict:
    a_label = find_step_label(hg, pair["a"])
    b_label = find_step_label(hg, pair["b"])
    dish_name = cooking["name"]

    prompts = {
        "bare_llm": build_bare_llm_prompt(cooking, a_label, b_label),
        "flat_graph": build_flat_triples_prompt(hg, dish_name, pair["a"], pair["b"], a_label, b_label),
        "hypergraph": build_hypergraph_prompt(hg, dish_name, pair["abstract"], pair["a"], pair["b"], a_label, b_label),
    }

    results = {}
    for method, prompt in prompts.items():
        results[method] = await ask(prompt)

    return {
        "abstract": pair["abstract"],
        "pair": f"{a_label} / {b_label}",
        "golden": pair["label"],
        "results": results,
    }


async def main():
    hg = load_hypergraph()
    cooking = load_cooking_text()

    rows = []
    for pair in GOLDEN_PAIRS:
        print(f"评测: {pair['abstract']} ...")
        rows.append(await run_one_pair(hg, cooking, pair))

    methods = ["bare_llm", "flat_graph", "hypergraph"]
    correct = {m: 0 for m in methods}

    print("\n" + "=" * 78)
    print(f"{'抽象步骤/步骤对':<28}{'金标准':<12}{'裸LLM':<12}{'扁平图':<12}{'超图':<12}")
    print("=" * 78)
    for row in rows:
        line = f"{row['pair']:<28}{row['golden']:<12}"
        for m in methods:
            v = row["results"][m]["verdict"]
            mark = "✓" if v == row["golden"] else "✗"
            if v == row["golden"]:
                correct[m] += 1
            line += f"{v}{mark:<4}"
        print(line)

    print("=" * 78)
    n = len(rows)
    for m in methods:
        print(f"{m} 准确率: {correct[m]}/{n} = {correct[m]/n:.0%}")

    out_path = Path(__file__).parent / "parallel_cooking_eval_result.json"
    out_path.write_text(json.dumps({"rows": rows, "accuracy": {m: correct[m] / n for m in methods}},
                                    ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n详细结果已写入: {out_path}")


if __name__ == "__main__":
    asyncio.run(main())
