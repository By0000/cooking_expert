"""Device-independent adapter boundary for V2-5 execution artifacts."""

from .service import DeviceBuildDecision, build_execution, check_execution

__all__ = ["DeviceBuildDecision", "build_execution", "check_execution"]
