import ast
import html
import re
import xml.etree.ElementTree as ET

import pytest

from cooking.graph.layered_svg import render_layered_svg, legacy_render_input, _standalone_layered_svg
from legacy_graph_helpers import SERVER, SVG_ROOT, contract_sample, historical

NS = {"s": "http://www.w3.org/2000/svg"}


def old_renderer():
    # Parse only three pure functions. Never import or start the old application.
    source = SERVER.read_text(encoding="utf-8")
    tree = ast.parse(source)
    selected = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in {"_safe_filename", "_render_layered_graph_svg", "_standalone_layered_svg"}]
    scope = {"html": html, "re": re}
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(SERVER), "exec"), scope)
    return scope


def test_layout_geometry_classes_palette_and_edges():
    document = contract_sample()
    svg = render_layered_svg(document)
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg") and root.attrib["class"] == "layered-graph"
    assert root.attrib["preserveAspectRatio"] == "xMinYMin meet"
    assert root[0].tag.endswith("style")
    assert root.attrib["viewBox"].split()[2] == "2260"
    layers = root.findall("s:text[@class='layer-label']", NS)
    assert [node.text for node in layers] == ["L0 菜品", "L1 标签", "L2 阶段", "L3 抽象步骤", "L4 具体步骤"]
    counts = [1, len(document["tags"]), 3, sum(map(len, document["abstracts"].values())), sum(map(len, document["steps"].values()))]
    assert sum(counts) == 27
    rectangles = root.findall(".//s:rect", NS)
    assert len(rectangles) == sum(counts)
    cursor = 90
    for i, (count, layer) in enumerate(zip(counts, layers)):
        assert float(layer.attrib["y"]) == cursor + 24
        group = rectangles[sum(counts[:i]):sum(counts[:i + 1])]
        for j, rect in enumerate(group):
            assert rect.attrib["width"] == "240" and rect.attrib["height"] == "58" and rect.attrib["rx"] == "8"
            assert float(rect.attrib["x"]) == 280 + (j % 5) * 340
            assert float(rect.attrib["y"]) == cursor + (j // 5) * 130
        cursor += max(1, (count + 4) // 5) * 130 + 200
    assert float(root.attrib["height"]) == cursor - 200 + 90
    edges = root.findall("s:path[@class='edge']", NS)
    assert len(edges) == sum(counts) - 1
    assert all(edge.attrib["marker-end"].startswith("url(#arrow-") and " C" in edge.attrib["d"] for edge in edges)
    assert len(root.findall(".//s:marker", NS)) == 10
    assert {edge.attrib["stroke"] for edge in edges} <= {"#c18b21", "#4778b3", "#7661ad", "#52906f", "#b45f6a", "#2f8f9d", "#8b6f47", "#6f8f3a", "#9a63a9", "#cc6f2d"}
    palette = ["#c18b21", "#4778b3", "#7661ad", "#52906f", "#b45f6a", "#2f8f9d", "#8b6f47", "#6f8f3a", "#9a63a9", "#cc6f2d"]
    expected = [palette[i % 10] for i in range(len(document['tags']))] + palette[:3]
    abstract_colors = {}
    for order, group in document['abstracts'].items():
        for i, abstract in enumerate(group):
            color = palette[int(order) - 1]
            abstract_colors[f"{document['dish']['dish_id']}_ph{order}_ab{i}"] = color
            expected.append(color)
    expected.extend(abstract_colors[key] for key, group in document['steps'].items() for step in group)
    assert [edge.attrib['stroke'] for edge in edges] == expected


def test_port_matches_unmodified_old_renderer_with_identical_input():
    old = old_renderer()
    adapted = legacy_render_input(contract_sample())
    expected = old["_standalone_layered_svg"](adapted)
    actual = _standalone_layered_svg(adapted)
    # Additional compatibility class rules do not change geometry or existing styles.
    extra = '.edge-tag,.edge-phase,.edge-abstract,.edge-step,.edge-input,.edge-output{fill:none}'
    assert actual.replace(extra, "") == expected


def test_l3_l4_are_globally_sorted_by_unicode_labels():
    root = ET.fromstring(render_layered_svg(contract_sample()))
    for kind in ('abstract', 'step'):
        titles = [group.find('s:title', NS).text for group in root.findall('s:g', NS)
                  if group.find(f"s:rect[@class='graph-node {kind}-node']", NS) is not None]
        assert titles and titles == sorted(titles)


def test_historical_differences_are_readable_but_structural_errors_remain_errors():
    document = historical()
    assert render_layered_svg(document).startswith('<svg')
    with pytest.raises(ValueError): render_layered_svg(document, historical=False)
    invalid = contract_sample(); invalid['steps'] = {}
    with pytest.raises(ValueError): render_layered_svg(invalid)


def test_xml_escaping_and_28_character_shortening():
    document = contract_sample()
    document["dish"]["name"] = '<script>&"' + '长' * 40
    svg = render_layered_svg(document)
    assert '<script>' not in svg and '&lt;script&gt;' in svg
    root = ET.fromstring(svg)
    assert len(root.find(".//s:text[@class='node-text']", NS).text) == 28


@pytest.mark.parametrize("path", sorted(SVG_ROOT.glob("dish_*_graph.svg")), ids=lambda path: path.name)
def test_old_snapshots_follow_same_geometry_rules_not_same_node_count(path):
    text = path.read_text(encoding="utf-8-sig")
    svg = text[text.index('<svg'):text.rindex('</svg>') + 6]
    root = ET.fromstring(svg)
    assert root.attrib["class"] == "layered-graph"
    assert len(root.findall("s:text[@class='layer-label']", NS)) == 5
    assert len(root.findall("s:line[@class='layer-line']", NS)) == 5
    for rect in root.findall(".//s:rect", NS):
        assert rect.attrib["width"] == "240" and rect.attrib["height"] == "58"
        assert (float(rect.attrib["x"]) - 280) % 340 == 0
        assert rect.attrib["rx"] == "8"
    assert '#c18b21' in svg and 'marker-end' in svg
    if path.stem == 'dish_宫保鸡丁_graph':
        labels = [group.find('s:title', NS).text for group in root.findall('s:g', NS)
                  if group.find("s:rect[@class='graph-node abstract-node']", NS) is not None]
        assert labels == ['加入果仁', '快炒配菜', '撒入花生', '滑炒鸡丁', '热锅起油', '盛出装盘', '调味翻炒', '辅料切配', '鸡肉腌制']
        assert labels == sorted(labels)
