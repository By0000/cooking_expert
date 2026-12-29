"""
共享测试fixture。核心是 fake_llm：一个可编程的LLM替身，按 task 名注册
不同的返回值，避免真实网络调用。

注意：call_llm 在 llm/json_utils.py 和 refine/base_task.py 里都是
"from llm.client import call_llm" 的本地绑定导入，patch 必须打在这两个
被导入的名字上（json_utils.call_llm / base_task.call_llm），
直接patch llm.client.call_llm 不会生效——这是写Auto_Recipe烟雾测试时
踩过的坑，在这里统一处理掉，不用每个测试文件都重新踩一次。
"""
import pytest

import cooking.compiler.json_utils as json_utils_module
import cooking.compiler.refine.base_task as base_task_module


class FakeLLM:
    """按 task 名注册固定返回值或返回函数。未注册的task调用会抛AssertionError，
    这样测试如果调用了没预期到的LLM任务会立刻暴露，而不是静默返回空数据。"""

    def __init__(self):
        self._handlers = {}
        self.call_log = []

    def register(self, task: str, response_or_fn):
        self._handlers[task] = response_or_fn

    def __call__(self, task, system, user_prompt, max_tokens=None):
        self.call_log.append({"task": task, "prompt": user_prompt})
        if task not in self._handlers:
            raise AssertionError(f"FakeLLM未注册task={task!r}的响应，收到prompt: {user_prompt[:200]}")
        handler = self._handlers[task]
        return handler(user_prompt) if callable(handler) else handler


@pytest.fixture
def fake_llm(monkeypatch):
    fake = FakeLLM()
    monkeypatch.setattr(json_utils_module, "call_llm", fake)
    monkeypatch.setattr(base_task_module, "call_llm", fake)
    return fake
