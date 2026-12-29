from __future__ import annotations

import re


def root_id(recipe_id: str) -> str:
    return f"F_{recipe_id}"


def stage_id(recipe_id: str, phase_ord: int) -> str:
    return f"F_{recipe_id}_P{phase_ord}"


def abstract_id(recipe_id: str, phase_ord: int, abstract_index: int) -> str:
    return f"F_{recipe_id}_P{phase_ord}_A{abstract_index}"


def leaf_id(recipe_id: str, phase_ord: int, abstract_index: int, step_id: str) -> str:
    return f"{abstract_id(recipe_id, phase_ord, abstract_index)}_S{step_id}"


def expected_leaf_source_key(recipe_id: str, phase_ord: int, abstract_index: int, step_id: str) -> str:
    return f"{recipe_id}_ph{phase_ord}_ab{abstract_index}/{step_id}"


_LEAF_KEY = re.compile(r"^(?P<group>dish_.+_ph[1-9][0-9]*_ab[0-9]+)/(?P<step>s[0-9]+)$")


def parse_leaf_source_key(value: str) -> tuple[str, str] | None:
    match = _LEAF_KEY.fullmatch(value)
    if not match:
        return None
    return match.group("group"), match.group("step")
