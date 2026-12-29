"""
阶段3 精细化任务抽象基类。对齐黄江勇项目 tasks/base_task.py 的接口设计
（create_prompt + extract_prediction + predict），方便未来直接把该项目
已验证过的 prompt 语料迁移过来，或者反向把本项目的任务迁移回去。
"""
from abc import ABC, abstractmethod

from cooking.compiler.prompt_loader import load_prompt
from cooking.llm.gateway import call_llm

REFINE_SYSTEM = load_prompt("refine.system.md")


class RefineTask(ABC):
    """精细化任务：把一条模糊的步骤文本改写为更具体的表达。"""

    task_name: str = "base"

    @abstractmethod
    def create_prompt(self, recipe: dict, step: str) -> str:
        ...

    def extract_prediction(self, response: str) -> str:
        return response.strip()

    def predict(self, recipe: dict, step: str) -> str:
        prompt = self.create_prompt(recipe, step)
        try:
            response = call_llm("refine", REFINE_SYSTEM, prompt)
            return self.extract_prediction(response)
        except Exception:
            # 单个步骤精细化失败不阻断整条流水线，保留原步骤文本
            return step
