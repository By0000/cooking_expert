"""
L4 状态链构建的核心辅助：状态池。

追踪"食材/中间产物名称 -> 最近一次产出它的 step_id"，供：
  1. LLM 生成 input_state 时优先复用已有名称而不是编造新名字（写入 prompt）
  2. 规则推断 depends_on：如果步骤A的 input_state.name 命中池中某条目，
     且该条目是由步骤B产出的，则A依赖B（写入代码逻辑，不依赖LLM）

【可升级点】当前状态池只是 name -> last_producer_step_id 的简单映射，
后续如果要支持"同名但不同批次"的更精细追踪，可以把 value 换成栈结构，不影响调用方接口。
"""
from config.constants import STATE_CATEGORIES


class StatePool:
    def __init__(self, ingredients: list[dict]):
        self._producer: dict[str, str] = {}       # 状态名 -> 产出该状态的 step_id（原始食材为 "__origin__"）
        self._category: dict[str, str] = {}        # 状态名 -> category，供LLM生成新状态时参考默认值
        for ing in ingredients:
            name = ing.get("name", "").strip()
            if name:
                self._producer[name] = "__origin__"
                self._category[name] = ing.get("category", "ingredient")

    def known_names(self) -> list[str]:
        return list(self._producer.keys())

    def find_producer(self, state_name: str) -> str | None:
        """返回产出该状态名的 step_id；原始食材或未知名称返回 None（无依赖可推断）。"""
        producer = self._producer.get(state_name.strip())
        return None if producer in (None, "__origin__") else producer

    def default_category(self, state_name: str) -> str:
        return self._category.get(state_name.strip(), "intermediate")

    def register_output(self, state_name: str, step_id: str, category: str = "intermediate") -> None:
        name = state_name.strip()
        if not name:
            return
        self._producer[name] = step_id
        self._category[name] = category if category in STATE_CATEGORIES else "intermediate"
