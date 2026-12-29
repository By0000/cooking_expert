from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass(frozen=True)
class Ingredient:
    name: str
    amount: int | float | None
    unit: str
    category: Literal["ingredient", "seasoning"]


@dataclass(frozen=True)
class Tag:
    dimension: str
    value: str


@dataclass(frozen=True)
class Phase:
    name: str
    ord: int
    description: str = ""


@dataclass(frozen=True)
class AbstractRef:
    name: str


@dataclass(frozen=True)
class StateRef:
    name: str
    category: str
    source: str
    produced_in: str


@dataclass(frozen=True)
class Step:
    step_id: str
    name: str
    actions: list[str] = field(default_factory=list)
    times: list[str] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)
    input_state: StateRef = field(default_factory=lambda: StateRef("", "", "", ""))
    output_state: StateRef = field(default_factory=lambda: StateRef("", "", "", ""))


@dataclass(frozen=True)
class StepRef:
    abstract_id: str
    phase_ord: int
    step_id: str
    seq: int


@dataclass(frozen=True)
class Edge:
    from_: str
    to: str
    kind: Literal["depends_on"] = "depends_on"


@dataclass(frozen=True)
class ProvenanceLLM:
    task: str
    provider: str
    model: str
    prompt_version: str


@dataclass(frozen=True)
class ProvenanceStage:
    stage: str
    at: str
    input_hash: str
    output_hash: str
    llm: ProvenanceLLM | None = None


@dataclass(frozen=True)
class Provenance:
    compiler_version: str
    stages: list[ProvenanceStage]
    source_hash: str


@dataclass(frozen=True)
class DiagnosticLocation:
    phase_ord: int | None = None
    abstract_id: str | None = None
    step_id: str | None = None


@dataclass(frozen=True)
class Diagnostic:
    code: str
    severity: Literal["error", "warning", "info"]
    message: str
    location: DiagnosticLocation = field(default_factory=DiagnosticLocation)


def model_dict(value: Any) -> Any:
    """Convert nested CDM dataclasses to JSON-compatible dict/list values."""
    from dataclasses import fields, is_dataclass

    if is_dataclass(value) and not isinstance(value, type):
        result = {}
        for item in fields(value):
            field_value = getattr(value, item.name)
            if isinstance(value, (DiagnosticLocation, ProvenanceStage)) and field_value is None:
                continue
            key = "from" if isinstance(value, Edge) and item.name == "from_" else item.name
            result[key] = model_dict(field_value)
        return result
    if isinstance(value, dict):
        return {key: model_dict(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [model_dict(item) for item in value]
    return value
