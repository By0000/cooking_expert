from __future__ import annotations

from typing import Any

import httpx


class AnthropicProvider:
    def __init__(self, *, base_url: str, api_key: str, timeout: float = 60.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    def complete(self, *, model: str, messages: list[dict[str, str]], max_tokens: int | None = None) -> str:
        system = "\n".join(message["content"] for message in messages if message["role"] == "system")
        body: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens or 8192,
            "system": system,
            "messages": [message for message in messages if message["role"] != "system"],
        }
        response = httpx.post(
            f"{self.base_url}/v1/messages",
            headers={"x-api-key": self.api_key, "anthropic-version": "2023-06-01"},
            json=body,
            timeout=self.timeout,
        )
        response.raise_for_status()
        blocks = response.json().get("content", [])
        return "\n".join(block["text"] for block in blocks if block.get("type") == "text")

    def complete_tools(self, *, model: str, messages: list[dict], tools: list[dict]) -> dict:
        import json

        converted = []
        for message in messages:
            if message["role"] == "system":
                continue
            if message["role"] == "tool":
                block = {"type": "tool_result", "tool_use_id": message["tool_call_id"], "content": message["content"]}
                if converted and converted[-1]["role"] == "user" and isinstance(converted[-1]["content"], list):
                    converted[-1]["content"].append(block)
                else:
                    converted.append({"role": "user", "content": [block]})
            elif message.get("tool_calls"):
                blocks = ([{"type": "text", "text": message["content"]}] if message.get("content") else [])
                blocks.extend({"type": "tool_use", "id": call["id"], "name": call["function"]["name"],
                               "input": json.loads(call["function"]["arguments"])} for call in message["tool_calls"])
                converted.append({"role": "assistant", "content": blocks})
            else:
                converted.append({"role": message["role"], "content": message["content"] or ""})
        response = httpx.post(
            f"{self.base_url}/v1/messages",
            headers={"x-api-key": self.api_key, "anthropic-version": "2023-06-01"},
            json={"model": model, "max_tokens": 4096, "system": "\n".join(m["content"] for m in messages if m["role"] == "system"),
                  "messages": converted, "tools": [{"name": t["function"]["name"], "description": t["function"]["description"],
                                                     "input_schema": t["function"]["parameters"]} for t in tools]},
            timeout=self.timeout,
        )
        response.raise_for_status()
        blocks = response.json().get("content", [])
        calls = [{"id": b["id"], "type": "function", "function": {"name": b["name"], "arguments": json.dumps(b["input"], ensure_ascii=False)}}
                 for b in blocks if b.get("type") == "tool_use"]
        return {"role": "assistant", "content": "\n".join(b["text"] for b in blocks if b.get("type") == "text"),
                **({"tool_calls": calls} if calls else {})}
