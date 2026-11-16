"""
烹饪超图系统 — FastAPI 后端。

WebSocket: /ws  智能体交互
REST: /api/*   图谱查询、文件管理、系统状态
静态文件: /     前端页面
"""
import asyncio
import html
import json
import re
import shutil
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, UploadFile, File
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse

from agent_core import AgentLoop, _init_registry
from auto_recipe_service import (
    approve_review as approve_auto_recipe_review,
    build_device_preview,
    build_robot_preview,
    get_output as get_auto_recipe_output,
    get_overview as get_auto_recipe_overview,
    get_review_detail as get_auto_recipe_review,
    import_output_to_graph,
    resume_review as resume_auto_recipe_review,
    run_pipeline_request,
    stage_uploaded_recipe,
    write_process_artifact,
    write_svg_artifact,
    update_review as update_auto_recipe_review,
)
from graph_engine import check_neo4j_connection, get_store, switch_neo4j_connection
from credentials import load_config
from llm_client import get_channel

ROOT = Path(__file__).parent
AUTO_RECIPE_ROOT = ROOT.parent / "Auto_Recipe"
WORKSPACE = ROOT / "workspace" / "recipes"
EXPORT_DIR = ROOT / "workspace" / "knowledge" / "exports"

app = FastAPI(title="烹饪超图系统")


@app.middleware("http")
async def disable_frontend_cache(request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path == "/" or path.endswith((".js", ".css", ".html")):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response


# 静态文件
app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")


# ── 全局状态 ──────────────────────────────────────────────────

_sessions: dict[str, AgentLoop] = {}


def _get_or_create_session(sid: str) -> AgentLoop:
    if sid not in _sessions:
        _sessions[sid] = AgentLoop(_init_registry())
    return _sessions[sid]


def _safe_filename(value: str) -> str:
    cleaned = re.sub(r"[^0-9A-Za-z_\-\u4e00-\u9fff]+", "_", value or "knowledge").strip("_")
    return cleaned[:80] or "knowledge"


def _collect_dish_export(store, dish_id: str) -> dict:
    rows = store.run("MATCH (d:菜品 {id: $id}) RETURN d.id AS id, d.name AS name", {"id": dish_id})
    if not rows:
        raise HTTPException(404, f"菜品 {dish_id} 不存在")
    dish_node = rows[0]
    return {
        "dish_id": dish_id,
        "name": dish_node.get("name") or dish_id,
        "tags": store.read_tags(dish_id),
        "phases": store.read_phases(dish_id),
        "abstracts": store.read_abstracts(dish_id),
        "steps": store.read_steps(dish_id),
    }


def _list_knowledge_dishes(store) -> list[dict]:
    return store.run("""
        MATCH (d:菜品)
        RETURN d.id AS id, coalesce(d.name, d.id) AS name
        ORDER BY name
        LIMIT 1000
    """)


def _collect_many_dish_exports(store, dish_ids: list[str] | None = None) -> list[dict]:
    ids_filter = "WHERE d.id IN $ids" if dish_ids else ""
    params = {"ids": dish_ids or []}
    dishes = store.run(f"""
        MATCH (d:菜品)
        {ids_filter}
        RETURN d.id AS id, coalesce(d.name, d.id) AS name
        ORDER BY name
    """, params)
    if dish_ids and not dishes:
        raise HTTPException(404, "未找到要导出的菜品")

    ids = [d["id"] for d in dishes if d.get("id")]
    if not ids:
        return []

    tags = store.run("""
        MATCH (d:菜品)-[:标签]->(t:标签)
        WHERE d.id IN $ids
        RETURN d.id AS dish_id, t.id AS id, t.dimension AS dimension, t.value AS value
        ORDER BY dish_id, dimension, value
    """, {"ids": ids})
    phases = store.run("""
        MATCH (d:菜品)-[:拥有流程]->(:制作流程)-[:包含]->(stg:阶段)
        WHERE d.id IN $ids
        RETURN d.id AS dish_id, stg.id AS id, stg.name AS name, stg.ord AS ord, stg.description AS description
        ORDER BY dish_id, stg.ord
    """, {"ids": ids})
    abstracts = store.run("""
        MATCH (d:菜品)-[:拥有流程]->(:制作流程)-[:包含]->(stg:阶段)
              -[:拥有抽象步骤]->(:抽象步骤流程)-[:包含]->(tr:抽象步骤)
        WHERE d.id IN $ids
        RETURN d.id AS dish_id, stg.name AS phase, stg.ord AS ord, tr.id AS id, tr.name AS name
        ORDER BY dish_id, stg.ord, tr.id
    """, {"ids": ids})
    steps = store.run("""
        MATCH (d:菜品)-[:拥有流程]->(:制作流程)-[:包含]->(stg:阶段)
              -[:拥有抽象步骤]->(:抽象步骤流程)-[:包含]->(tr:抽象步骤)
              -[:包含]->(st:步骤)
        WHERE d.id IN $ids
        OPTIONAL MATCH (st)-[:输入]->(si:状态)
        OPTIONAL MATCH (st)-[:输出]->(so:状态)
        RETURN d.id AS dish_id, stg.name AS phase, stg.ord AS ord, tr.name AS abstract, tr.id AS trid,
               st.id AS step_id, st.name AS step_name, st.actions AS actions, st.times AS times,
               si.id AS input_id, si.name AS input_name, so.id AS output_id, so.name AS output_name
        ORDER BY dish_id, stg.ord, tr.id, st.id
    """, {"ids": ids})

    def by_dish(rows):
        grouped = {dish_id: [] for dish_id in ids}
        for row in rows:
            grouped.setdefault(row.get("dish_id"), []).append({k: v for k, v in row.items() if k != "dish_id"})
        return grouped

    grouped_tags = by_dish(tags)
    grouped_phases = by_dish(phases)
    grouped_abstracts = by_dish(abstracts)
    grouped_steps = by_dish(steps)
    return [
        {
            "dish_id": dish["id"],
            "name": dish.get("name") or dish["id"],
            "tags": grouped_tags.get(dish["id"], []),
            "phases": grouped_phases.get(dish["id"], []),
            "abstracts": grouped_abstracts.get(dish["id"], []),
            "steps": grouped_steps.get(dish["id"], []),
        }
        for dish in dishes
    ]


def _render_layered_graph_svg(dish: dict) -> str:
    """渲染单个菜品的分层知识图谱 SVG（L0菜品→L1标签→L2阶段→L3抽象步骤→L4步骤）。"""
    def esc(value):
        return html.escape(str(value or ""), quote=True)

    # ── 布局参数（增大间距为连线预留走线空间） ──────────────
    node_w, node_h = 240, 58
    row_gap = 130                # 同层多行之间的垂直间距
    layer_gap = 200              # 不同层级之间的垂直间距
    margin_x, margin_y = 280, 90
    col_gap = 100                # 同层节点水平间距
    min_graph_width = 1700
    max_per_row = 5
    NODE_PAD = 14                # 节点周围避让 padding

    layers = [
        ("L0", "菜品"),
        ("L1", "标签"),
        ("L2", "阶段"),
        ("L3", "抽象步骤"),
        ("L4", "具体步骤"),
    ]
    layer_names = [k for k, _ in layers]

    nodes_by_layer = {key: [] for key, _ in layers}
    node_layer = {}             # node_id -> layer_key
    node_kind = {}              # node_id -> kind
    node_label = {}             # node_id -> display label
    edges = []                  # [(src_id, dst_id, rel), ...]

    def short(value, limit=28):
        text = str(value or "")
        return text if len(text) <= limit else text[:limit - 1] + "…"

    def add_node(layer, node_id, label, kind):
        if not node_id:
            return
        bucket = nodes_by_layer[layer]
        if any(item["id"] == node_id for item in bucket):
            return
        bucket.append({"id": node_id, "label": label or node_id, "kind": kind})
        node_layer[node_id] = layer
        node_kind[node_id] = kind
        node_label[node_id] = label or node_id

    # ── 1. 收集节点和边 ─────────────────────────────────
    dish_id = dish["dish_id"]
    add_node("L0", dish_id, dish["name"], "dish")
    for tag in dish["tags"]:
        tid = tag.get("id") or f'tag_{tag.get("dimension", "")}_{tag.get("value", "")}'
        add_node("L1", tid, f'{tag.get("dimension", "")}:{tag.get("value", "")}', "tag")
        edges.append((dish_id, tid, "标签"))

    for phase in dish["phases"]:
        pid = phase.get("id") or f'phase_{phase.get("ord", "")}_{dish_id}'
        add_node("L2", pid, f'{phase.get("ord", "")}. {phase.get("name", "")}', "phase")
        edges.append((dish_id, pid, "阶段"))

    phase_id_by_ord = {
        phase.get("ord"): phase.get("id") or f'phase_{phase.get("ord", "")}_{dish_id}'
        for phase in dish["phases"]
    }
    for abstract in dish["abstracts"]:
        aid = abstract.get("id")
        add_node("L3", aid, abstract.get("name"), "abstract")
        parent = phase_id_by_ord.get(abstract.get("ord"))
        if parent:
            edges.append((parent, aid, "抽象"))
    for step in dish["steps"]:
        sid = step.get("step_id")
        add_node("L4", sid, step.get("step_name"), "step")
        if step.get("trid"):
            edges.append((step.get("trid"), sid, "步骤"))

    # ── 2. 颜色分配 ────────────────────────────────────
    branch_palette = ["#c18b21", "#4778b3", "#7661ad", "#52906f", "#b45f6a", "#2f8f9d", "#8b6f47", "#6f8f3a", "#9a63a9", "#cc6f2d"]
    node_color = {dish_id: "#1f7a5a"}

    def assign_layer_colors(layer_key):
        for index, node in enumerate(nodes_by_layer[layer_key]):
            node_color.setdefault(node["id"], branch_palette[index % len(branch_palette)])

    assign_layer_colors("L1")
    assign_layer_colors("L2")
    for src, dst, rel in edges:
        if rel in {"抽象", "步骤"} and src in node_color:
            node_color.setdefault(dst, node_color[src])
    assign_layer_colors("L3")
    for src, dst, rel in edges:
        if rel == "步骤" and src in node_color:
            node_color.setdefault(dst, node_color[src])
    assign_layer_colors("L4")

    # ── 3. 层内重排序（按父节点分组，减少连线交叉） ──────
    parent_of = {}  # child_id -> parent_id
    children_of = {}  # parent_id -> [child_id]
    for src, dst, _rel in edges:
        parent_of.setdefault(dst, src)
        children_of.setdefault(src, []).append(dst)

    def layer_children_by_parent(layer_key, parent_layer_key):
        """给定层中，以 parent_layer 中的父节点分组重排。"""
        items = nodes_by_layer[layer_key]
        if not items:
            return
        # 构建父子映射
        item_ids = {it["id"] for it in items}
        parent_groups = {}  # parent_id -> [node_dict]
        orphans = []
        for it in items:
            pid = parent_of.get(it["id"])
            if pid and pid in nodes_by_layer.get(parent_layer_key, []):
                # resolve pid to its actual node id in parent layer
                parent_ids_in_layer = {n["id"] for n in nodes_by_layer[parent_layer_key]}
                pid_found = pid if pid in parent_ids_in_layer else None
                if pid_found:
                    parent_groups.setdefault(pid_found, []).append(it)
                else:
                    orphans.append(it)
            else:
                orphans.append(it)
        # 各组内按名称排序
        for pid in parent_groups:
            parent_groups[pid].sort(key=lambda n: n["label"])
        # 按父节点在当前层中的顺序拼接
        ordered_parents = [n["id"] for n in nodes_by_layer[parent_layer_key]]
        result = []
        for pid in ordered_parents:
            if pid in parent_groups:
                result.extend(parent_groups[pid])
        result.extend(sorted(orphans, key=lambda n: n["label"]))
        nodes_by_layer[layer_key] = result

    # L1 标签按原始顺序（无父节点可分组）
    # L2 阶段按 dish (L0) 分组，但本身只有 dish 一个父节点，保持 ord 顺序
    nodes_by_layer["L2"].sort(key=lambda n: n["label"])
    # L3 抽象步骤按 L2 阶段分组
    layer_children_by_parent("L3", "L2")
    # L4 具体步骤按 L3 抽象步骤分组
    layer_children_by_parent("L4", "L3")

    # ── 4. 计算节点位置 ─────────────────────────────────
    max_count = max([len(items) for items in nodes_by_layer.values()] + [1])
    graph_width = max(min_graph_width, margin_x * 2 + min(max_count, max_per_row) * (node_w + col_gap))
    layer_tops = {}
    layer_bottoms = {}
    y_cursor = margin_y
    for layer_key, _ in layers:
        layer_tops[layer_key] = y_cursor
        count = len(nodes_by_layer[layer_key])
        rows = max(1, (count + max_per_row - 1) // max_per_row)
        layer_bottoms[layer_key] = y_cursor + rows * row_gap
        y_cursor += rows * row_gap + layer_gap
    width = graph_width
    height = y_cursor - layer_gap + margin_y
    positions = {}  # node_id -> (left_x, top_y)

    for layer_key, _ in layers:
        items = nodes_by_layer[layer_key]
        y_top = layer_tops[layer_key]
        for index, node in enumerate(items):
            row = index // max_per_row
            col = index % max_per_row
            x = margin_x + col * (node_w + col_gap)
            y_node = y_top + row * row_gap
            positions[node["id"]] = (x, y_node)

    # ── 5. 锚点分配（每条边使用独立的出入口） ─────────────
    # source_anchor[(src,dst)] = (ax, ay)  -- src 底边出口
    # target_anchor[(src,dst)] = (ax, ay)  -- dst 顶边入口
    source_anchor = {}
    target_anchor = {}

    # 为每个源节点的出边分配底部锚点
    out_edges = {}  # src_id -> [(dst_id, rel)]
    in_edges = {}   # dst_id -> [(src_id, rel)]
    for src, dst, rel in edges:
        out_edges.setdefault(src, []).append((dst, rel))
        in_edges.setdefault(dst, []).append((src, rel))

    for src_id, children in out_edges.items():
        if src_id not in positions:
            continue
        # 按目标 x 坐标排序
        children_sorted = sorted(
            [c for c in children if c[0] in positions],
            key=lambda c: positions[c[0]][0]
        )
        n = len(children_sorted)
        sx, sy = positions[src_id]
        for i, (dst_id, _rel) in enumerate(children_sorted):
            anchor_x = sx + node_w * (i + 0.5) / max(n, 1)
            source_anchor[(src_id, dst_id)] = (anchor_x, sy + node_h)

    for dst_id, parents in in_edges.items():
        if dst_id not in positions:
            continue
        parents_sorted = sorted(
            [p for p in parents if p[0] in positions],
            key=lambda p: positions[p[0]][0]
        )
        n = len(parents_sorted)
        dx, dy = positions[dst_id]
        for i, (src_id, _rel) in enumerate(parents_sorted):
            anchor_x = dx + node_w * (i + 0.5) / max(n, 1)
            target_anchor[(src_id, dst_id)] = (anchor_x, dy)

    # ── 6. 边缘路径生成（避让节点） ──────────────────────
    edge_parts = []
    marker_id = f"arrow-{_safe_filename(dish_id)}"

    def _node_x_range(nid):
        """返回节点水平范围 [left, right] + padding。"""
        x, _y = positions.get(nid, (0, 0))
        return (x - NODE_PAD, x + node_w + NODE_PAD)

    def _layer_y_range(layer_key):
        """返回该层节点的垂直范围 [top, bottom]。"""
        return (layer_tops[layer_key] - NODE_PAD, layer_bottoms[layer_key] + NODE_PAD)

    def _find_gap_in_layer(x_target, layer_key):
        """在指定层中找到最接近 x_target 的水平间隙。返回间隙中心 x。"""
        items = nodes_by_layer.get(layer_key, [])
        if not items:
            return x_target
        # 计算该层所有节点的 x 范围
        ranges = []
        for it in items:
            nid = it["id"]
            if nid in positions:
                lx, rx = _node_x_range(nid)
                ranges.append((lx, rx))
        ranges.sort(key=lambda r: r[0])
        # 合并重叠区间
        merged = []
        for lx, rx in ranges:
            if merged and lx <= merged[-1][1] + NODE_PAD:
                merged[-1] = (merged[-1][0], max(merged[-1][1], rx))
            else:
                merged.append((lx, rx))
        # 候选间隙：区间之间、最左侧之前、最右侧之后
        candidates = []
        # 最左侧外边
        candidates.append(merged[0][0] - col_gap / 2)
        for i in range(len(merged) - 1):
            gap_center = (merged[i][1] + merged[i + 1][0]) / 2
            candidates.append(gap_center)
        # 最右侧外边
        candidates.append(merged[-1][1] + col_gap / 2)
        candidates.sort(key=lambda c: abs(c - x_target))
        return candidates[0]

    def _build_edge_path(src_id, dst_id):
        """构建从 src 底部到 dst 顶部的路径，避开中间层节点。"""
        if src_id not in positions or dst_id not in positions:
            return ""
        sax, say = source_anchor.get((src_id, dst_id), (positions[src_id][0] + node_w / 2, positions[src_id][1] + node_h))
        tax, tay = target_anchor.get((src_id, dst_id), (positions[dst_id][0] + node_w / 2, positions[dst_id][1]))

        src_layer = node_layer.get(src_id)
        dst_layer = node_layer.get(dst_id)
        src_idx = layer_names.index(src_layer) if src_layer in layer_names else 0
        dst_idx = layer_names.index(dst_layer) if dst_layer in layer_names else 0

        # 相邻层：使用平滑三次贝塞尔
        if dst_idx == src_idx + 1:
            # 出口先垂直下行一段，入口前再垂直收拢
            dy_total = tay - say
            if dy_total <= 0:
                dy_total = layer_gap
            cp1_y = say + dy_total * 0.45
            cp2_y = tay - dy_total * 0.45
            return f"M{sax:.1f},{say:.1f} C{sax:.1f},{cp1_y:.1f} {tax:.1f},{cp2_y:.1f} {tax:.1f},{tay:.1f}"

        # 跨层：途经每一层间隙，在中间层寻找可用的水平通道
        waypoints = [(sax, say)]  # 起点：源锚点
        for cross_idx in range(src_idx + 1, dst_idx):
            # 在 cross_idx 层和 cross_idx-1 层之间找间隙
            gap_y_top = layer_tops[layers[cross_idx][0]] - layer_gap * 0.45
            gap_y_bot = layer_tops[layers[cross_idx][0]] - layer_gap * 0.25

            # 我们需要两个点：进入中间层前、离开中间层后
            mid_layer = layers[cross_idx][0]
            # 在中间层找间隙
            gap_x = _find_gap_in_layer(tax, mid_layer)

            # 从当前位置水平移动到间隙，再向下穿过该层
            cur_x = waypoints[-1][0]
            cur_y = waypoints[-1][1]
            # 上半部分：向下到间隙入口上方
            entry_y = layer_tops[mid_layer] - layer_gap * 0.4
            waypoints.append((cur_x, entry_y))
            if abs(gap_x - cur_x) > 20:
                waypoints.append((gap_x, entry_y))
            # 下半部分：穿过该层到下方
            exit_y = layer_bottoms[mid_layer] + layer_gap * 0.35
            waypoints.append((gap_x, exit_y))

        # 最后一步：到达目标锚点
        last_x = waypoints[-1][0]
        last_y = waypoints[-1][1]
        if abs(tax - last_x) > 20:
            approach_y = tay - layer_gap * 0.4
            waypoints.append((last_x, approach_y))
            waypoints.append((tax, approach_y))
        waypoints.append((tax, tay))

        # 将路点转换为三次贝塞尔曲线
        if len(waypoints) <= 2:
            # 简单情况：直接 S 曲线
            sx, sy_pos = waypoints[0]
            ex, ey_pos = waypoints[-1]
            dy = max(ey_pos - sy_pos, layer_gap * 0.5)
            return f"M{sx:.1f},{sy_pos:.1f} C{sx:.1f},{sy_pos + dy*0.45:.1f} {ex:.1f},{ey_pos - dy*0.45:.1f} {ex:.1f},{ey_pos:.1f}"

        # 每连续两个路点用一条贝塞尔段拼接
        segments = []
        for i in range(len(waypoints) - 1):
            sx, sy_pos = waypoints[i]
            ex, ey_pos = waypoints[i + 1]
            dy_seg = max(abs(ey_pos - sy_pos), 60)
            # 控制点：从当前点向下退出，向上进入下一点
            cp1_x, cp1_y = sx, sy_pos + dy_seg * 0.35
            cp2_x, cp2_y = ex, ey_pos - dy_seg * 0.35
            if i == 0:
                segments.append(f"M{sx:.1f},{sy_pos:.1f} C{cp1_x:.1f},{cp1_y:.1f} {cp2_x:.1f},{cp2_y:.1f} {ex:.1f},{ey_pos:.1f}")
            else:
                segments.append(f"C{cp1_x:.1f},{cp1_y:.1f} {cp2_x:.1f},{cp2_y:.1f} {ex:.1f},{ey_pos:.1f}")
        return " ".join(segments)

    for src, dst, rel in edges:
        if src not in positions or dst not in positions:
            continue
        color = node_color.get(dst) or node_color.get(src) or "#8b97a7"
        marker_index = branch_palette.index(color) if color in branch_palette else 0
        path_d = _build_edge_path(src, dst)
        if not path_d:
            continue
        edge_parts.append(
            f'<path class="edge" stroke="{color}" fill="none" d="{path_d}" marker-end="url(#{esc(marker_id)}-c{marker_index})">'
            f'<title>{esc(rel)}</title></path>'
        )

    # ── 7. 渲染 SVG ────────────────────────────────────
    def node_class(kind):
        return {
            "dish": "graph-node dish-node",
            "tag": "graph-node tag-node",
            "phase": "graph-node phase-node",
            "abstract": "graph-node abstract-node",
            "step": "graph-node step-node",
            "state": "graph-node state-node",
        }.get(kind, "graph-node")

    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" class="layered-graph" viewBox="0 0 {width} {height}" width="{width}" height="{height}" preserveAspectRatio="xMinYMin meet" role="img" aria-label="{esc(dish["name"])}分层知识图谱">',
        '<defs>',
        "".join(
            f'<marker id="{esc(marker_id)}-c{index}" markerWidth="9" markerHeight="9" refX="8" refY="4.5" orient="auto"><path d="M0,0 L9,4.5 L0,9 Z" fill="{color}"/></marker>'
            for index, color in enumerate(branch_palette)
        ),
        '</defs>',
    ]
    node_parts = []
    for _layer_index, (layer_key, layer_label) in enumerate(layers):
        y = layer_tops[layer_key]
        svg_parts.append(f'<text class="layer-label" x="16" y="{y + 24}">{esc(layer_key)} {esc(layer_label)}</text>')
        svg_parts.append(f'<line class="layer-line" x1="110" y1="{y + 19}" x2="{width - 24}" y2="{y + 19}"/>')
        items = nodes_by_layer[layer_key]
        if not items:
            continue
        for index, node in enumerate(items):
            row = index // max_per_row
            col = index % max_per_row
            x = margin_x + col * (node_w + col_gap)
            y_node = y + row * row_gap
            node_parts.append(
                f'<g><title>{esc(node["label"])}</title>'
                f'<rect class="{node_class(node["kind"])}" x="{x:.1f}" y="{y_node:.1f}" width="{node_w}" height="{node_h}" rx="8"/>'
                f'<text class="node-text" x="{x + node_w / 2:.1f}" y="{y_node + 31:.1f}">{esc(short(node["label"]))}</text></g>'
            )

    # 先画边，再画节点（边在下方，节点覆盖在上面）
    svg_parts.extend(edge_parts)
    svg_parts.extend(node_parts)
    svg_parts.append("</svg>")
    return '<section class="graph-section">' + "".join(svg_parts) + "</section>"


def _standalone_layered_svg(dish: dict) -> str:
    """Return only the SVG document, suitable for an image/blob response.

    The browser can inline the wrapped fragment above, but an ``<img>`` source
    must have ``<svg>`` as its XML document root. Keep the wrapper for the
    existing HTML views and strip it at the API boundary used by the React UI.
    """
    rendered = _render_layered_graph_svg(dish)
    start = rendered.find("<svg")
    end = rendered.rfind("</svg>")
    if start < 0 or end < 0:
        raise ValueError("分层图 SVG 渲染结果无效")
    svg = rendered[start:end + len("</svg>")]
    root_end = svg.find(">")
    image_styles = """<style>
      .layered-graph{background:#fbfcfe}
      .layer-label{fill:#697586;font:800 16px sans-serif}
      .layer-line{stroke:#dde3ea;stroke-width:1.2;stroke-dasharray:5 6}
      .edge{fill:none;stroke-width:2.1;opacity:.82}
      .graph-node{stroke-width:1.5}
      .dish-node{fill:#e6f4ee;stroke:#1f7a5a}
      .tag-node{fill:#fff8eb;stroke:#c18b21}
      .phase-node{fill:#eaf1fb;stroke:#4778b3}
      .abstract-node{fill:#f1eefb;stroke:#7661ad}
      .step-node{fill:#eef8f3;stroke:#52906f}
      .state-node{fill:#f8fafc;stroke:#8b97a7}
      .node-text{fill:#16202a;font:750 14px sans-serif;text-anchor:middle;dominant-baseline:middle;pointer-events:none}
    </style>"""
    if root_end < 0:
        raise ValueError("分层图 SVG 根节点格式无效")
    # An SVG displayed through <img> does not inherit the host page's CSS.
    return svg[:root_end + 1] + image_styles + svg[root_end + 1:]


def _render_export_html(dishes: list[dict], title: str) -> str:
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def esc(value):
        return html.escape(str(value or ""), quote=True)

    def render_tags(tags):
        if not tags:
            return '<p class="muted">无标签</p>'
        return "".join(
            f'<span class="tag">{esc(t.get("dimension"))}: {esc(t.get("value"))}</span>'
            for t in tags
            if t.get("dimension") or t.get("value")
        )

    def render_steps(dish, abstract_id):
        rows = [s for s in dish["steps"] if s.get("trid") == abstract_id]
        if not rows:
            return '<p class="muted">无具体步骤</p>'
        items = []
        for index, step in enumerate(rows, 1):
            actions = "、".join(map(str, step.get("actions") or [])) or "-"
            times = "、".join(map(str, step.get("times") or [])) or "-"
            items.append(
                "<li>"
                f'<div class="step-title">{index}. {esc(step.get("step_name"))}</div>'
                f'<div class="kv"><b>动作</b><span>{esc(actions)}</span></div>'
                f'<div class="kv"><b>时间</b><span>{esc(times)}</span></div>'
                f'<div class="state"><span>输入：{esc(step.get("input_name"))}</span>'
                f'<span>输出：{esc(step.get("output_name"))}</span></div>'
                "</li>"
            )
        return f'<ol class="steps">{"".join(items)}</ol>'

    def render_dish(dish):
        phase_blocks = []
        for phase in dish["phases"]:
            abstracts = [a for a in dish["abstracts"] if a.get("ord") == phase.get("ord")]
            abstract_html = "".join(
                f'<section class="abstract"><h4>L3 抽象步骤：{esc(ab.get("name"))}</h4>'
                f'{render_steps(dish, ab.get("id"))}</section>'
                for ab in abstracts
            ) or '<p class="muted">无抽象步骤</p>'
            phase_blocks.append(
                f'<section class="phase"><h3>L2 阶段 {esc(phase.get("ord"))}: {esc(phase.get("name"))}</h3>'
                f'<p>{esc(phase.get("description"))}</p>{abstract_html}</section>'
            )
        raw_json = esc(json.dumps(dish, ensure_ascii=False, indent=2))
        phase_html = "".join(phase_blocks) if phase_blocks else '<p class="muted">无阶段数据</p>'
        return (
            f'<article class="dish">'
            f'<div class="dish-head"><h2>{esc(dish["name"])}</h2><div class="idline">ID: <code>{esc(dish["dish_id"])}</code></div></div>'
            f'<section class="tab-panel graph-panel" id="{esc(dish["dish_id"])}-graph" data-panel><h3>上下分层知识图谱</h3><div class="legend"><span class="lg c1">分支 1</span><span class="lg c2">分支 2</span><span class="lg c3">分支 3</span><span class="lg c4">分支 4</span><span class="lg dashed">输入/输出为虚线</span></div><div class="graph-wrap">{_render_layered_graph_svg(dish)}</div></section>'
            f'<section class="tab-panel text-panel" id="{esc(dish["dish_id"])}-text" data-panel><h3>文本知识</h3><section><h4>L1 标签</h4><div class="tags">{render_tags(dish["tags"])}</div></section>'
            f'{phase_html}</section>'
            f'<section class="tab-panel json-panel" id="{esc(dish["dish_id"])}-json" data-panel><h3>机器可读 JSON</h3><pre>{raw_json}</pre></section>'
            "</article>"
        )

    nav = "".join(
        f'<div class="nav-dish"><div class="nav-title">{esc(d["name"])}</div>'
        f'<button type="button" data-target="{esc(d["dish_id"])}-graph">图谱</button><button type="button" data-target="{esc(d["dish_id"])}-text">文本</button><button type="button" data-target="{esc(d["dish_id"])}-json">JSON</button></div>'
        for d in dishes
    )
    body = "".join(render_dish(dish) for dish in dishes)
    data_json = html.escape(json.dumps({"generated_at": generated_at, "dishes": dishes}, ensure_ascii=False), quote=False)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<style>
*{{box-sizing:border-box}}
html,body{{height:100%;overflow:hidden}}body{{margin:0;background:#f5f7fb;color:#16202a;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei",sans-serif;line-height:1.65}}
header{{height:82px;padding:20px 32px;background:#fff;border-bottom:1px solid #dde3ea}}
h1{{margin:0 0 6px;font-size:24px}}.meta{{color:#697586;font-size:13px}}main{{height:calc(100vh - 82px);display:grid;grid-template-columns:172px minmax(0,1fr);gap:0;max-width:none;margin:0}}
nav{{background:#fff;border-right:1px solid #dde3ea;padding:10px;display:grid;gap:10px;align-content:start;overflow:auto}}
.nav-dish{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:6px;padding-bottom:10px;border-bottom:1px solid #dde3ea}}.nav-dish:last-child{{border-bottom:0;padding-bottom:0}}.nav-title{{grid-column:1 / -1;font-weight:800;color:#16202a;background:#f8fafc;border-radius:6px;padding:7px 8px;font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
nav button{{border:1px solid #c7d0dc;background:#fff;color:#1f7a5a;font-size:13px;padding:6px 8px;border-radius:6px;text-align:center;cursor:pointer}}nav button:hover,nav button.active{{background:#e6f4ee;border-color:#1f7a5a;color:#176448}}
.content{{min-width:0;overflow:auto;padding:12px 14px 24px}}.dish{{background:#fff;border:1px solid #dde3ea;border-radius:8px;padding:12px;box-shadow:0 10px 30px rgba(22,32,42,.05)}}.dish-head{{display:flex;align-items:baseline;justify-content:space-between;gap:16px;border-bottom:1px solid #dde3ea;padding-bottom:10px;margin-bottom:12px}}
h2{{margin:0;font-size:22px}}h3{{margin:0 0 12px;font-size:17px}}h4{{margin:14px 0 8px;font-size:14px}}code{{background:#f8fafc;padding:2px 5px;border-radius:4px}}.idline,.muted{{color:#697586;font-size:13px}}
.legend{{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 12px}}.lg{{display:inline-flex;align-items:center;gap:6px;padding:4px 8px;border:1px solid #dde3ea;border-radius:999px;background:#fff;font-size:12px;color:#4b5563}}.lg:before{{content:"";display:block;width:24px;height:3px;border-radius:999px;background:#8b97a7}}.lg.c1:before{{background:#c18b21}}.lg.c2:before{{background:#4778b3}}.lg.c3:before{{background:#7661ad}}.lg.c4:before{{background:#52906f}}.lg.dashed:before{{background:repeating-linear-gradient(90deg,#7c8794 0 7px,transparent 7px 12px)}}
.tab-panel{{display:none}}.tab-panel.active{{display:block}}.graph-wrap{{background:linear-gradient(180deg,#fbfcfe,#f7faf9);padding:18px;min-height:calc(100vh - 190px);overflow:auto;border:1px solid #dde3ea;border-radius:8px}}.layered-graph{{display:block;max-width:none;width:auto;height:auto;min-width:900px}}.layer-label{{fill:#697586;font-size:16px;font-weight:800}}.layer-line{{stroke:#dde3ea;stroke-width:1.2;stroke-dasharray:5 6}}.edge{{fill:none;stroke-width:2.1;opacity:.82}}.edge-tag{{stroke:#c18b21}}.edge-phase{{stroke:#4778b3}}.edge-abstract{{stroke:#7661ad}}.edge-step{{stroke:#52906f}}.edge-input{{stroke:#7c8794;stroke-dasharray:6 5}}.edge-output{{stroke:#1f7a5a;stroke-dasharray:6 5}}.graph-node{{stroke-width:1.5}}.dish-node{{fill:#e6f4ee;stroke:#1f7a5a}}.tag-node{{fill:#fff8eb;stroke:#c18b21}}.phase-node{{fill:#eaf1fb;stroke:#4778b3}}.abstract-node{{fill:#f1eefb;stroke:#7661ad}}.step-node{{fill:#eef8f3;stroke:#52906f}}.state-node{{fill:#f8fafc;stroke:#8b97a7}}.node-text{{fill:#16202a;font-size:14px;text-anchor:middle;font-weight:750;dominant-baseline:middle;pointer-events:none}}
.tag{{display:inline-flex;margin:0 7px 7px 0;padding:5px 8px;border:1px solid #c7d0dc;border-radius:999px;background:#f8fafc;font-size:12px}}.phase,.abstract{{border-top:1px solid #dde3ea;margin-top:14px;padding-top:10px}}
.steps{{display:grid;gap:10px;padding-left:22px}}.steps li{{padding:10px;border:1px solid #dde3ea;border-radius:8px;background:#fbfcfe}}.step-title{{font-weight:700;margin-bottom:6px}}
.kv{{display:grid;grid-template-columns:46px minmax(0,1fr);gap:8px;font-size:13px;color:#4b5563}}.state{{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:7px;font-size:13px;color:#4b5563}}
details{{margin-top:18px}}summary{{cursor:pointer;color:#1f7a5a;font-weight:700}}pre{{overflow:auto;background:#101820;color:#edf3f8;padding:12px;border-radius:8px;font-size:12px;line-height:1.45}}
@media(max-width:820px){{html,body{{overflow:auto}}header{{height:auto}}main{{height:auto;display:block}}nav{{border-right:0;border-bottom:1px solid #dde3ea}}.content{{padding:14px}}.dish-head{{display:block}}.state{{grid-template-columns:1fr}}}}
</style>
</head>
<body>
<header><h1>{esc(title)}</h1><div class="meta">导出时间：{esc(generated_at)} · 菜谱数量：{len(dishes)}</div></header>
<main><nav>{nav or '<span class="muted">无菜谱</span>'}</nav><section class="content">{body}</section></main>
<script id="knowledge-data" type="application/json">{data_json}</script>
<script>
const buttons = Array.from(document.querySelectorAll("nav button[data-target]"));
const panels = Array.from(document.querySelectorAll("[data-panel]"));
function activate(targetId) {{
  panels.forEach(panel => panel.classList.toggle("active", panel.id === targetId));
  buttons.forEach(button => button.classList.toggle("active", button.dataset.target === targetId));
  const active = document.getElementById(targetId);
  const content = document.querySelector(".content");
  const dish = active?.closest(".dish");
  if (content && dish) content.scrollTo({{ top: Math.max(0, dish.offsetTop - content.offsetTop), behavior: "auto" }});
  active?.querySelectorAll(".graph-wrap").forEach(wrap => {{ wrap.scrollTop = 0; wrap.scrollLeft = 0; }});
}}
if (buttons.length) activate(buttons[0].dataset.target);
buttons.forEach(button => button.addEventListener("click", () => activate(button.dataset.target)));
</script>
</body>
</html>"""


def _write_knowledge_export(dishes: list[dict], title: str, basename: str) -> dict:
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{_safe_filename(basename)}_{stamp}.html"
    path = EXPORT_DIR / filename
    path.write_text(_render_export_html(dishes, title), "utf-8")
    return {
        "name": filename,
        "path": str(path),
        "url": f"/knowledge/exports/{filename}",
        "size": path.stat().st_size,
    }


# ── 页面 ──────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index():
    return (ROOT / "static" / "index.html").read_text("utf-8")


# ── WebSocket：智能体交互 ────────────────────────────────────

@app.websocket("/ws")
async def ws_agent(ws: WebSocket):
    await ws.accept()
    session_id = str(uuid.uuid4())[:8]
    agent = _get_or_create_session(session_id)

    async def send_text(text: str):
        try:
            await ws.send_json({"type": "text", "content": text})
        except Exception:
            pass

    async def send_chunk(text: str):
        try:
            await ws.send_json({"type": "chunk", "content": text})
        except Exception:
            pass

    async def send_tool(name: str, result: dict):
        try:
            await ws.send_json({"type": "tool", "name": name, "result": result})
        except Exception:
            pass

    async def send_tool_start(name: str, input_data: dict | None = None):
        try:
            safe_input = dict(input_data or {})
            if "password" in safe_input:
                safe_input["password"] = "******"
            await ws.send_json({"type": "tool_start", "name": name, "input": safe_input})
        except Exception:
            pass

    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
                if msg.get("type") in {"neo4j_switch_submit", "form_submit"}:
                    data = msg.get("data", {})
                    action = msg.get("action", "collect_user_input")
                    if action == "switch_neo4j_database":
                        await send_tool_start("switch_neo4j_database", data)
                        result = switch_neo4j_connection(
                            data.get("uri", ""),
                            data.get("user", ""),
                            data.get("password", ""),
                            data.get("database", ""),
                            float(data.get("timeout", 5) or 5),
                        )
                        await send_tool("switch_neo4j_database", result)
                        await ws.send_json({
                            "type": "text",
                            "content": "图数据库已切换，后续图谱工具会使用新的数据库。" if result.get("ok") else "图数据库切换失败，请检查连接信息后重试。"
                        })
                    elif action == "delete_dish":
                        agent.run_or_init()
                        await send_tool_start("delete_dish", data)
                        raw_result = await agent.registry.dispatch("delete_dish", data)
                        try:
                            result = json.loads(raw_result)
                        except Exception:
                            result = {"content": raw_result}
                        await send_tool("delete_dish", result)
                        status = result.get("status") if isinstance(result, dict) else ""
                        if status == "ok":
                            await ws.send_json({"type": "text", "content": "已删除这道菜谱及其关联图谱。"})
                        elif status == "cancelled":
                            await ws.send_json({"type": "text", "content": "已取消删除，没有修改图数据库。"})
                        else:
                            await ws.send_json({"type": "text", "content": "删除没有完成，请查看工具卡结果。"})
                    else:
                        await send_tool("form_submit", {"ok": True, "action": action, "values": data})
                        form_message = (
                            f"用户提交了交互式表单。\n"
                            f"action: {action}\n"
                            f"values: {json.dumps(data, ensure_ascii=False)}\n"
                            "请基于这些信息继续完成用户任务。"
                        )
                        await agent.run(form_message, on_text=send_chunk, on_tool=send_tool, on_tool_start=send_tool_start)
                    await ws.send_json({"type": "done", "session_id": session_id})
                    continue
                user_msg = msg.get("content", msg.get("message", ""))
            except json.JSONDecodeError:
                user_msg = raw

            if not user_msg.strip():
                continue

            await ws.send_json({"type": "start", "session_id": session_id})

            try:
                result = await agent.run(user_msg, on_text=send_chunk, on_tool=send_tool, on_tool_start=send_tool_start)
            except Exception as e:
                await ws.send_json({"type": "error", "content": str(e)})
                continue

            await ws.send_json({"type": "done", "session_id": session_id})

    except WebSocketDisconnect:
        pass
    except Exception as e:
        import traceback
        traceback.print_exc()


# ── REST API ──────────────────────────────────────────────────

@app.get("/api/stats")
async def api_stats():
    store = get_store()
    try:
        return store.stats()
    finally:
        store.close()


@app.get("/api/dishes")
async def api_list_dishes():
    store = get_store()
    try:
        return store.list_dishes()
    finally:
        store.close()


@app.get("/api/dishes/{dish_id}")
async def api_get_dish(dish_id: str):
    """获取单个菜品的完整图谱数据"""
    store = get_store()
    try:
        import traceback
        print(f"[API] 请求菜品图谱: {dish_id}")
        result = store.get_dish_graph(dish_id)
        print(f"[API] 返回数据: 节点数={len(result.get('nodes', []))}, 边数={len(result.get('edges', []))}")
        return result
    except Exception as e:
        print(f"[API错误] 获取菜品图谱失败: {e}")
        traceback.print_exc()
        raise HTTPException(500, f"获取菜品图谱失败: {str(e)}")
    finally:
        store.close()


@app.get("/api/dishes/{dish_id}/chain")
async def api_step_chain(dish_id: str):
    store = get_store()
    try:
        return store.get_step_chain(dish_id)
    finally:
        store.close()


@app.get("/api/search")
async def api_search(q: str = ""):
    if not q:
        raise HTTPException(400, "缺少 q 参数")
    store = get_store()
    try:
        return store.search_dishes(q)
    finally:
        store.close()


@app.get("/api/similar")
async def api_similar(keyword: str = "", limit: int = 20):
    if not keyword:
        raise HTTPException(400, "缺少 keyword 参数")
    store = get_store()
    try:
        return store.find_similar_steps(keyword, limit)
    finally:
        store.close()


@app.get("/api/trace")
async def api_trace(dish_id: str = "", ingredient: str = ""):
    if not dish_id or not ingredient:
        raise HTTPException(400, "缺少 dish_id 或 ingredient")
    store = get_store()
    try:
        return store.trace_ingredient(dish_id, ingredient)
    finally:
        store.close()


@app.post("/api/compare")
async def api_compare(body: dict):
    id1 = body.get("dish_id_1", "")
    id2 = body.get("dish_id_2", "")
    if not id1 or not id2:
        raise HTTPException(400, "缺少 dish_id_1 或 dish_id_2")
    store = get_store()
    try:
        return store.compare_dishes(id1, id2)
    finally:
        store.close()


@app.get("/api/recipes")
async def api_list_recipes():
    if not WORKSPACE.exists():
        return []
    return [
        {"name": f.name, "size": f.stat().st_size, "type": f.suffix}
        for f in sorted(WORKSPACE.iterdir()) if f.is_file()
    ]


@app.get("/api/recipes/{filename}")
async def api_read_recipe(filename: str):
    path = WORKSPACE / filename
    if not path.exists():
        raise HTTPException(404, f"文件 {filename} 不存在")
    if ".." in filename or "/" in filename:
        raise HTTPException(400, "非法文件名")
    text = path.read_text("utf-8")
    if path.suffix == ".json":
        try:
            return {"format": "json", "data": json.loads(text)}
        except json.JSONDecodeError:
            return {"format": "json", "raw": text}
    return {"format": "text", "content": text}


@app.get("/api/knowledge/exports")
async def api_list_knowledge_exports():
    if not EXPORT_DIR.exists():
        return []
    return [
        {
            "name": f.name,
            "size": f.stat().st_size,
            "url": f"/knowledge/exports/{f.name}",
            "updated_at": datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
        }
        for f in sorted(EXPORT_DIR.glob("*.html"), key=lambda item: item.stat().st_mtime, reverse=True)
    ]


@app.get("/api/knowledge/dishes")
async def api_list_knowledge_dishes():
    store = get_store()
    try:
        return _list_knowledge_dishes(store)
    finally:
        store.close()


@app.post("/api/knowledge/export")
async def api_export_knowledge(body: dict):
    dish_id = body.get("dish_id", "")
    store = get_store()
    try:
        if dish_id:
            dishes = _collect_many_dish_exports(store, [dish_id])
            dish = dishes[0]
            file_info = _write_knowledge_export([dish], f"菜谱知识库 - {dish['name']}", f"{dish_id}_{dish['name']}")
            return {"status": "ok", "mode": "single", "exported": 1, "files": [file_info]}

        dishes = _collect_many_dish_exports(store)
        file_info = _write_knowledge_export(dishes, "菜谱知识库导出", "菜谱知识库_全部")
        return {"status": "ok", "mode": "all", "exported": len(dishes), "files": [file_info]}
    finally:
        store.close()


@app.get("/knowledge/exports/{filename}")
async def open_knowledge_export(filename: str):
    if "/" in filename or "\\" in filename or not filename.endswith(".html"):
        raise HTTPException(400, "非法文件名")
    path = EXPORT_DIR / filename
    if not path.exists():
        raise HTTPException(404, "导出文件不存在")
    return FileResponse(path, media_type="text/html; charset=utf-8")


@app.post("/api/recipes/upload")
async def api_upload_recipe(file: UploadFile = File(...)):
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    filename = file.filename or "unnamed.txt"
    if Path(filename).name != filename or Path(filename).suffix.lower() not in {".txt", ".md", ".json"}:
        raise HTTPException(400, "只支持安全文件名的 TXT、MD 或 JSON 菜谱")
    dest = WORKSPACE / filename
    content = await file.read()
    dest.write_bytes(content)
    try:
        result = await asyncio.to_thread(stage_uploaded_recipe, filename, content)
        return {"filename": filename, "size": len(content), **result}
    except (ValueError, json.JSONDecodeError, UnicodeDecodeError) as e:
        raise HTTPException(400, f"上传菜谱输入无效: {e}") from e
    except Exception as e:
        raise HTTPException(500, f"上传菜谱入队失败: {e}") from e


# ── Auto_Recipe 自动结构化流水线 ─────────────────────────────

@app.get("/api/auto-recipe/overview")
async def api_auto_recipe_overview():
    try:
        return await asyncio.to_thread(get_auto_recipe_overview)
    except Exception as e:
        raise HTTPException(500, f"读取 Auto_Recipe 状态失败: {e}") from e


@app.get("/api/auto-recipe/outputs/{filename}")
async def api_auto_recipe_output(filename: str):
    try:
        return await asyncio.to_thread(get_auto_recipe_output, filename)
    except FileNotFoundError as e:
        raise HTTPException(404, f"结构化结果不存在: {filename}") from e
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@app.post("/api/auto-recipe/run")
async def api_auto_recipe_run(body: dict):
    try:
        return await asyncio.to_thread(run_pipeline_request, body)
    except FileNotFoundError as e:
        raise HTTPException(404, f"输入文件不存在: {e}") from e
    except (ValueError, json.JSONDecodeError) as e:
        raise HTTPException(400, f"输入无效: {e}") from e
    except Exception as e:
        raise HTTPException(500, f"自动菜谱流水线执行失败: {e}") from e


@app.get("/api/auto-recipe/reviews/{dish_id}")
async def api_auto_recipe_review(dish_id: str):
    try:
        return await asyncio.to_thread(get_auto_recipe_review, dish_id)
    except FileNotFoundError as e:
        raise HTTPException(404, f"审核任务不存在: {dish_id}") from e
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@app.post("/api/auto-recipe/reviews/{dish_id}/save")
async def api_auto_recipe_review_save(dish_id: str, body: dict):
    try:
        return await asyncio.to_thread(
            update_auto_recipe_review,
            dish_id,
            body.get("structured"),
            str(body.get("note", "")),
        )
    except FileNotFoundError as e:
        raise HTTPException(404, f"审核任务不存在: {dish_id}") from e
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@app.post("/api/auto-recipe/reviews/{dish_id}/approve")
async def api_auto_recipe_review_approve(dish_id: str, body: dict):
    try:
        return await asyncio.to_thread(
            approve_auto_recipe_review,
            dish_id,
            body.get("structured"),
            str(body.get("note", "")),
        )
    except FileNotFoundError as e:
        raise HTTPException(404, f"审核任务不存在: {dish_id}") from e
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@app.post("/api/auto-recipe/resume-review")
async def api_auto_recipe_resume_review(body: dict):
    try:
        return await asyncio.to_thread(resume_auto_recipe_review, str(body.get("dish_id", "")))
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    except Exception as e:
        raise HTTPException(500, f"恢复审核任务失败: {e}") from e


@app.post("/api/auto-recipe/robot-preview")
async def api_auto_recipe_robot_preview(body: dict):
    try:
        return await asyncio.to_thread(build_robot_preview, str(body.get("filename", "")))
    except FileNotFoundError as e:
        raise HTTPException(404, f"结构化结果不存在: {e}") from e
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    except Exception as e:
        raise HTTPException(500, f"生成机械臂候选序列失败: {e}") from e


@app.post("/api/auto-recipe/device-preview")
async def api_auto_recipe_device_preview(body: dict):
    device_type = str(body.get("device_type", "robot"))
    if device_type not in {"robot", "steam_roast"}:
        raise HTTPException(400, "Invalid device_type")
    try:
        return await asyncio.to_thread(build_device_preview, str(body.get("filename", "")), device_type)
    except FileNotFoundError as e:
        raise HTTPException(404, f"结构化结果不存在: {e}") from e
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    except Exception as e:
        raise HTTPException(500, f"生成设备候选工艺失败: {e}") from e


@app.post("/api/auto-recipe/import-graph")
async def api_auto_recipe_import_graph(body: dict):
    try:
        filename = str(body.get("filename", ""))
        graph = await asyncio.to_thread(import_output_to_graph, filename)
        # Render from the just-imported Neo4j graph so the SVG matches the database.
        store = get_store()
        try:
            dish = _collect_dish_export(store, graph["dish_id"])
        finally:
            store.close()
        svg_section = _render_layered_graph_svg(dish)
        svg_start = svg_section.find("<svg")
        svg_end = svg_section.rfind("</svg>")
        svg = svg_section[svg_start:svg_end + len("</svg>")] if svg_start >= 0 and svg_end >= 0 else svg_section
        process = await asyncio.to_thread(write_process_artifact, filename)
        svg_file = await asyncio.to_thread(write_svg_artifact, filename, svg)
        graph["artifacts"] = {
            "graph_json": filename,
            "svg": svg_file["filename"],
            "process": process["filename"],
            "urls": {
                "graph_json": f"/api/auto-recipe/outputs/{filename}",
                "svg": f"/api/auto-recipe/artifacts/{svg_file['filename']}",
                "process": f"/api/auto-recipe/artifacts/{process['filename']}",
            },
        }
        return graph
    except FileNotFoundError as e:
        raise HTTPException(404, f"结构化结果不存在: {e}") from e
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    except Exception as e:
        raise HTTPException(500, f"导入 Neo4j 失败: {e}") from e


@app.get("/api/auto-recipe/artifacts/{filename}")
async def api_auto_recipe_artifact(filename: str):
    if Path(filename).name != filename or Path(filename).suffix.lower() not in {".svg", ".md"}:
        raise HTTPException(400, "非法工艺产物文件名")
    path = (AUTO_RECIPE_ROOT / "data" / "output" / filename).resolve()
    if path.parent != (AUTO_RECIPE_ROOT / "data" / "output").resolve() or not path.is_file():
        raise HTTPException(404, "工艺产物不存在")
    media_type = "image/svg+xml" if path.suffix.lower() == ".svg" else "text/markdown; charset=utf-8"
    return FileResponse(path, media_type=media_type)


@app.post("/api/query")
async def api_query(body: dict):
    cypher = body.get("cypher", "")
    if not cypher:
        raise HTTPException(400, "缺少 cypher")
    store = get_store()
    try:
        return store.query_cypher(cypher, body.get("params"))
    finally:
        store.close()


@app.post("/api/neo4j/check")
async def api_neo4j_check(body: dict):
    uri = body.get("uri", "")
    user = body.get("user", "")
    password = body.get("password", "")
    database = body.get("database", "")
    timeout = float(body.get("timeout", 5) or 5)
    return check_neo4j_connection(uri, user, password, database, timeout)


@app.post("/api/neo4j/switch")
async def api_neo4j_switch(body: dict):
    uri = body.get("uri", "")
    user = body.get("user", "")
    password = body.get("password", "")
    database = body.get("database", "")
    timeout = float(body.get("timeout", 5) or 5)
    return switch_neo4j_connection(uri, user, password, database, timeout)


@app.get("/api/config")
async def api_config():
    cfg = load_config()
    safe = cfg.copy()
    safe["neo4j"] = {key: value for key, value in safe.get("neo4j", {}).items() if key != "password"}
    for ch in safe.get("llm", {}).get("channels", {}).values():
        ch["api_key"] = "********" if ch.get("api_key") else ""
    return safe


@app.get("/api/neo4j/status")
async def api_neo4j_status():
    import re as _re
    cfg = load_config()
    neo = cfg.get("neo4j", {})
    uri = neo.get("uri", "")
    user = neo.get("user", "")
    database = neo.get("database", "")
    browser_url = ""
    if uri:
        m = _re.match(r"(?:bolt|neo4j\S*)://([^:]+):(\d+)", uri)
        if m:
            browser_url = f"http://{m.group(1)}:{int(m.group(2)) - 213}"
    return {"uri": uri, "user": user, "password": "", "database": database or "neo4j", "browser_url": browser_url}


@app.get("/api/graph/layered")
async def api_graph_layered_all():
    """返回全部菜品各自的分层知识图谱 SVG 列表（每道菜一张独立图，按名称排序），用于"分层总览图"标签页默认视图。"""
    store = get_store()
    try:
        dishes = _collect_many_dish_exports(store)
        return {
            "dishes": [
                {"dish_id": dish["dish_id"], "name": dish["name"], "svg": _standalone_layered_svg(dish)}
                for dish in dishes
            ]
        }
    finally:
        store.close()


@app.get("/api/graph/layered/{dish_id}")
async def api_graph_layered(dish_id: str):
    """返回单个菜品的分层知识图谱 SVG（L0-L4，自上而下铺开）。"""
    store = get_store()
    try:
        dish = _collect_dish_export(store, dish_id)
        return {"dish_id": dish_id, "name": dish["name"], "svg": _standalone_layered_svg(dish)}
    finally:
        store.close()


@app.get("/api/graph/dishes")
async def api_graph_dishes(dish_id: str = ""):
    """返回菜品节点及其标签（L0+L1层），用于图可视化的初始显示。
    不传 dish_id 时返回全部菜品总览；传了则只返回该菜品自己（单菜谱视图的起点，仍可继续点击钻取）。"""
    store = get_store()
    try:
        if dish_id:
            dishes = store.run("""
                MATCH (d:菜品 {id: $id})
                RETURN d.id AS id, d.name AS name
            """, {"id": dish_id})
            if not dishes:
                raise HTTPException(404, f"菜品 {dish_id} 不存在")
        else:
            dishes = store.run("""
                MATCH (d:菜品)
                RETURN d.id AS id, d.name AS name
                ORDER BY name
                LIMIT 100
            """)
        nodes = [
            {
                "data": {
                    "id": dish["id"],
                    "label": dish["name"],
                    "type": "dish",
                    "layer": "L0"
                }
            }
            for dish in dishes
        ]
        edges = []
        seen_tags = set()
        if dish_id:
            tags = store.run("""
                MATCH (d:菜品 {id: $id})-[:标签]->(t:标签)
                RETURN d.id AS dish_id, t.id AS id, t.value AS name, t.dimension AS dimension
            """, {"id": dish_id})
        else:
            tags = store.run("""
                MATCH (d:菜品)-[:标签]->(t:标签)
                RETURN d.id AS dish_id, t.id AS id, t.value AS name, t.dimension AS dimension
            """)
        for tag in tags:
            if tag["id"] not in seen_tags:
                nodes.append({
                    "data": {
                        "id": tag["id"],
                        "label": f"{tag['dimension']}: {tag['name']}",
                        "type": "tag",
                        "layer": "L1"
                    }
                })
                seen_tags.add(tag["id"])
            edges.append({
                "data": {"source": tag["dish_id"], "target": tag["id"], "relation": "标签"}
            })
        return {"nodes": nodes, "edges": edges}
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(500, f"获取菜品列表失败: {str(e)}")
    finally:
        store.close()


@app.get("/api/graph/expand/{node_id}")
async def api_graph_expand(node_id: str):
    """展开某个节点，返回其下一层子图（节点和边）"""
    store = get_store()
    try:
        import traceback as tb
        # 判断节点类型
        node_info = store.run("""
            MATCH (n {id: $id})
            RETURN labels(n) AS labels
        """, {"id": node_id})

        if not node_info:
            raise HTTPException(404, f"节点 {node_id} 不存在")

        node_labels = node_info[0]["labels"]
        nodes = []
        edges = []

        # L0 菜品 → 展开阶段(L2)，保持交互图的完整分层结构
        if "菜品" in node_labels:
            phases = store.run("""
                MATCH (d:菜品 {id: $id})-[:拥有流程]->(:制作流程)-[:包含]->(stg:阶段)
                RETURN DISTINCT stg.id AS id, stg.name AS name, stg.ord AS ord
                ORDER BY stg.ord
            """, {"id": node_id})
            for phase in phases:
                nodes.append({
                    "data": {
                        "id": phase["id"],
                        "label": phase["name"],
                        "type": "phase",
                        "layer": "L2",
                        "ord": phase.get("ord", 0)
                    }
                })
                edges.append({
                    "data": {
                        "source": node_id,
                        "target": phase["id"],
                        "label": "包含"
                    }
                })
            return {"nodes": nodes, "edges": edges}

        # L2 阶段 → 展开抽象步骤(L3)
        elif "阶段" in node_labels:
            abstracts = store.run("""
                MATCH (s:阶段 {id: $id})-[:拥有抽象步骤]->(:抽象步骤流程)-[:包含]->(tr:抽象步骤)
                RETURN tr.id AS id, tr.name AS name
            """, {"id": node_id})
            for abstract in abstracts:
                nodes.append({
                    "data": {
                        "id": abstract["id"],
                        "label": abstract["name"],
                        "type": "abstract",
                        "layer": "L3"
                    }
                })
                edges.append({
                    "data": {
                        "source": node_id,
                        "target": abstract["id"],
                        "label": "包含"
                    }
                })

        # L3 抽象步骤 → 展开具体步骤(L4)
        elif "抽象步骤" in node_labels:
            steps = store.run("""
                MATCH (tr:抽象步骤 {id: $id})-[:包含]->(st:步骤)
                RETURN st.id AS id, st.name AS name, st.actions AS actions
                ORDER BY st.id
            """, {"id": node_id})
            for step in steps:
                actions_str = ", ".join(step.get("actions", [])) if step.get("actions") else ""
                nodes.append({
                    "data": {
                        "id": step["id"],
                        "label": step["name"],
                        "type": "step",
                        "layer": "L4",
                        "actions": actions_str
                    }
                })
                edges.append({
                    "data": {
                        "source": node_id,
                        "target": step["id"],
                        "label": "包含"
                    }
                })

        # L4 步骤 → 展开状态（输入/输出）
        elif "步骤" in node_labels:
            states = store.run("""
                MATCH (st:步骤 {id: $id})-[r]->(s:状态)
                WHERE type(r) IN ['输入', '输出']
                RETURN s.id AS id, s.name AS name, type(r) AS rel_type, s.category AS category
            """, {"id": node_id})
            for state in states:
                nodes.append({
                    "data": {
                        "id": state["id"],
                        "label": state["name"],
                        "type": "state",
                        "layer": "状态",
                        "category": state.get("category", "")
                    }
                })
                edges.append({
                    "data": {
                        "source": node_id,
                        "target": state["id"],
                        "label": state["rel_type"]
                    }
                })

        return {"nodes": nodes, "edges": edges}
    except Exception as e:
        tb.print_exc()
        raise HTTPException(500, f"展开节点失败: {str(e)}")
    finally:
        store.close()


@app.get("/api/health")
async def api_health():
    store = get_store()
    try:
        stats = store.stats()
        return {"status": "ok", "neo4j": stats}
    except Exception as e:
        return {"status": "degraded", "error": str(e)}
    finally:
        store.close()


@app.get("/api/health/live")
async def api_health_live():
    """轻量存活探针，不连接 Neo4j，用于本地启动器确认 HTTP 服务已就绪。"""
    return {"status": "ok"}


@app.get("/api/health/dependencies")
async def api_health_dependencies():
    """快速检查外部依赖，避免启动器用全量图统计阻塞服务就绪判断。"""
    cfg = load_config()
    neo = cfg.get("neo4j", {})
    result = await asyncio.to_thread(
        check_neo4j_connection,
        neo.get("uri", ""),
        neo.get("user", ""),
        neo.get("password", ""),
        neo.get("database", ""),
        1.2,
    )
    if not result.get("ok"):
        return {"status": "degraded", "dependency": "neo4j"}
    return {"status": "ok", "neo4j": "connected"}


# ── 启动 ──────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    import os
    import socket
    import sys

    cfg = load_config()
    srv = cfg.get("server", {})
    host = srv.get("host", "0.0.0.0")
    port = int(os.environ.get("PORT", srv.get("port", 8003)))
    local_host = "127.0.0.1" if host in {"0.0.0.0", "::"} else host
    local_url = f"http://{local_host}:{port}"

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((host, port))
    except OSError:
        print(f"\n端口 {port} 已被占用，后端没有启动。", flush=True)
        print("请先停止占用该端口的旧进程，或临时换端口启动：", flush=True)
        print(f"  PowerShell: $env:PORT=8004; python server.py", flush=True)
        print("查看占用进程：", flush=True)
        print(f"  Get-NetTCPConnection -LocalPort {port} -State Listen | Select-Object OwningProcess", flush=True)
        sys.exit(1)

    print("\n烹饪超图系统后端已准备启动", flush=True)
    print(f"本机访问: {local_url}", flush=True)
    print(f"接口文档: {local_url}/docs", flush=True)
    print("按 Ctrl+C 停止服务\n", flush=True)

    uvicorn.run(
        "server:app",
        host=host,
        port=port,
        reload=False,
        log_level="info",
    )
