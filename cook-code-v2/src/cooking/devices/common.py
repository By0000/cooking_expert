from __future__ import annotations

from collections.abc import Iterator
from typing import Any


def leaves(node: dict[str, Any], stage: str = "", abstract: str = "") -> Iterator[tuple[dict[str, Any], str, str]]:
    kind = node.get("kind")
    if kind == "stage": stage = str(node.get("name", ""))
    if kind == "abstract": abstract = str(node.get("name", ""))
    if kind == "leaf": yield node, stage, abstract
    for child in node.get("children", []): yield from leaves(child, stage, abstract)
