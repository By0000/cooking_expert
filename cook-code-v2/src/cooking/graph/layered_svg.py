"""Legacy server.py layered geometry and standalone SVG styles, ported without I/O."""
from __future__ import annotations

import html
import re

from .legacy_json import validate_legacy_graph_json


def _safe_filename(value: str) -> str:
    cleaned = re.sub(r"[^0-9A-Za-z_\-\u4e00-\u9fff]+", "_", value or "knowledge").strip("_")
    return cleaned[:80] or "knowledge"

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

    # ── 3. 层内重排序（保留旧版实际的全局 label 顺序） ──────
    # The old string-ID membership test against node dictionaries never matched.
    # Preserve its actual Unicode label order, rather than repairing parent grouping.
    nodes_by_layer["L2"].sort(key=lambda node: node["label"])
    nodes_by_layer["L3"].sort(key=lambda node: node["label"])
    nodes_by_layer["L4"].sort(key=lambda node: node["label"])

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
    """Return the standalone SVG with the original embedded styles."""
    rendered = _render_layered_graph_svg(dish)
    start = rendered.find("<svg")
    end = rendered.rfind("</svg>")
    if start < 0 or end < 0:
        raise ValueError("分层图 SVG 渲染结果无效")
    svg = rendered[start:end + len("</svg>")]
    root_end = svg.find(">")
    image_styles = "".join((
        '<style>\n',
        '      .layered-graph{background:#fbfcfe}\n',
        '      .layer-label{fill:#697586;font:800 16px sans-serif}\n',
        '      .layer-line{stroke:#dde3ea;stroke-width:1.2;stroke-dasharray:5 6}\n',
        '      .edge{fill:none;stroke-width:2.1;opacity:.82}\n',
        '      .graph-node{stroke-width:1.5}\n',
        '      .dish-node{fill:#e6f4ee;stroke:#1f7a5a}\n',
        '      .tag-node{fill:#fff8eb;stroke:#c18b21}\n',
        '      .phase-node{fill:#eaf1fb;stroke:#4778b3}\n',
        '      .abstract-node{fill:#f1eefb;stroke:#7661ad}\n',
        '      .step-node{fill:#eef8f3;stroke:#52906f}\n',
        '      .state-node{fill:#f8fafc;stroke:#8b97a7}\n',
        '      .node-text{fill:#16202a;font:750 14px sans-serif;text-anchor:middle;dominant-baseline:middle;pointer-events:none}\n',
        '    </style>',
    ))
    if root_end < 0:
        raise ValueError("分层图 SVG 根节点格式无效")
    # Retain relationship classes used by older HTML views and exported SVGs.
    image_styles = image_styles.replace('</style>', '.edge-tag,.edge-phase,.edge-abstract,.edge-step,.edge-input,.edge-output{fill:none}</style>')
    # An SVG displayed through <img> does not inherit the host page's CSS.
    return svg[:root_end + 1] + image_styles + svg[root_end + 1:]


def legacy_render_input(document: dict) -> dict:
    """Adapt declared JSON identities to the old Neo4j export shape without a database."""
    dish_id = document["dish"]["dish_id"]
    abstracts, steps = [], []
    for order, group in document["abstracts"].items():
        for index, item in enumerate(group):
            abstract_id = f"{dish_id}_ph{order}_ab{index}"
            abstracts.append({"id": abstract_id, "ord": int(order), "name": item["name"]})
            for step in document["steps"].get(abstract_id, []):
                steps.append({"trid": abstract_id, "step_id": f"{abstract_id}/{step['step_id']}", "step_name": step["name"]})
    return {**document["dish"], "tags": document["tags"], "phases": document["phases"], "abstracts": abstracts, "steps": steps}


def render_layered_svg(graph_json: dict, *, historical: bool = True) -> str:
    errors = validate_legacy_graph_json(graph_json, historical=historical)
    if errors:
        raise ValueError("旧版图谱校验失败：" + "；".join(errors))
    return _standalone_layered_svg(legacy_render_input(graph_json))


def render_layered_svg_section(graph_json: dict) -> str:
    return '<section class="graph-section">' + render_layered_svg(graph_json) + '</section>'
