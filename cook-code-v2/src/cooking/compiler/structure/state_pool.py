'Recipe state tracking helpers.'
from __future__ import annotations

from dataclasses import dataclass

from cooking.compiler.constants import STATE_CATEGORIES


@dataclass(frozen=True)
class ProducerRef:
    """Identity of a state producer; bare local step IDs are not globally unique."""

    abstract_id: str | None
    step_id: str
    step_index: int | None = None


class StatePool:
    def __init__(self, ingredients: list[dict]):
        self._producer: dict[str, ProducerRef] = {}
        self._category: dict[str, str] = {}
        for ing in ingredients:
            name = ing.get("name", "").strip()
            if name:
                self._producer[name] = ProducerRef(None, "__origin__")
                self._category[name] = ing.get("category", "ingredient")

    def known_names(self) -> list[str]:
        return list(self._producer.keys())

    def producer_ref(self, state_name: str) -> ProducerRef | None:
        return self._producer.get(state_name.strip())

    def find_producer(
        self,
        state_name: str,
        *,
        abstract_id: str | None = None,
        step_index: int | None = None,
    ) -> str | None:
        """Return a producer only when it is valid for the current abstract."""
        producer = self.producer_ref(state_name)
        if producer is None or producer.step_id == "__origin__":
            return None
        if abstract_id is not None and producer.abstract_id != abstract_id:
            return None
        if step_index is not None and producer.step_index is not None and producer.step_index >= step_index:
            return None
        return producer.step_id

    def default_category(self, state_name: str) -> str:
        return self._category.get(state_name.strip(), "intermediate")

    def register_output(
        self,
        state_name: str,
        step_id: str,
        category: str = "intermediate",
        *,
        abstract_id: str | None = None,
        step_index: int | None = None,
    ) -> None:
        name = state_name.strip()
        if not name:
            return
        self._producer[name] = ProducerRef(abstract_id, step_id, step_index)
        self._category[name] = category if category in STATE_CATEGORIES else "intermediate"
