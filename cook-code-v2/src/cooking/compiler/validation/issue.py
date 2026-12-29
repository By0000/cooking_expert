"""统一的校验问题结构，贯穿阶段5校验与阶段6人工审核队列。"""
from dataclasses import dataclass, field


@dataclass
class Issue:
    stage: str            # 产生问题的阶段标识，如 "schema" / "state_chain" / "depends_on" / "phase_coverage"
    severity: str          # "error"（必须人工处理）| "warning"（可自动放行但建议关注）
    message: str
    context: dict = field(default_factory=dict)   # 定位信息，如 {"abstract_id":..., "step_id":...}

    def to_dict(self) -> dict:
        return {"stage": self.stage, "severity": self.severity, "message": self.message, "context": self.context}
