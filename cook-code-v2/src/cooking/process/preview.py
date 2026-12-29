from __future__ import annotations


def render_preview(document: dict) -> str:
    """Render the device-independent process tree as a readable outline."""
    lines = [document["recipe_name"]]

    def visit(node: dict, depth: int) -> None:
        if node["kind"] != "root":
            lines.append(f"{'  ' * depth}- {node['name']}")
        for child in node["children"]:
            visit(child, depth + (node["kind"] != "root"))

    visit(document["root_function"], 0)
    return "\n".join(lines)
