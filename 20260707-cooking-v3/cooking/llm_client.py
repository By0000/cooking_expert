"""
LLM 客户端 — 从 config.json 读取多渠道配置，httpx 直接调用。
支持 Anthropic 协议 + OpenAI 协议，根据 config 中的 protocol 字段自动选择。
"""
import time
from typing import AsyncIterator

import httpx
from credentials import load_config as load_app_config


def load_config() -> dict:
    return load_app_config()


def get_channel(task: str = "agent") -> dict:
    cfg = load_config()
    mapping = cfg["llm"]["task_mapping"]
    ch_name = mapping.get(task, mapping.get("agent", "glm"))
    ch = cfg["llm"]["channels"][ch_name]
    ch["name"] = ch_name
    return ch


# ── Anthropic 协议 ──────────────────────────────────────────

async def call_anthropic(
    channel: dict,
    system: str,
    messages: list[dict],
    tools: list[dict] | None = None,
    max_tokens: int | None = None,
) -> dict:
    headers = {
        "content-type": "application/json",
        "x-api-key": channel["api_key"],
        "anthropic-version": "2023-06-01",
    }
    body: dict = {
        "model": channel["model"],
        "max_tokens": max_tokens or channel.get("max_tokens", 8192),
        "system": system,
        "messages": messages,
    }
    if tools:
        body["tools"] = tools

    url = channel["base_url"].rstrip("/") + "/v1/messages"
    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(url, headers=headers, json=body)
        resp.raise_for_status()
        return resp.json()


async def stream_anthropic(
    channel: dict,
    system: str,
    messages: list[dict],
    tools: list[dict] | None = None,
    max_tokens: int | None = None,
) -> AsyncIterator[dict]:
    headers = {
        "content-type": "application/json",
        "x-api-key": channel["api_key"],
        "anthropic-version": "2023-06-01",
    }
    body: dict = {
        "model": channel["model"],
        "max_tokens": max_tokens or channel.get("max_tokens", 8192),
        "system": system,
        "messages": messages,
        "stream": True,
    }
    if tools:
        body["tools"] = tools

    url = channel["base_url"].rstrip("/") + "/v1/messages"
    async with httpx.AsyncClient(timeout=120) as client:
        async with client.stream("POST", url, headers=headers, json=body) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line.startswith("data: "):
                    continue
                data = line[6:]
                if data == "[DONE]":
                    break
                try:
                    yield json.loads(data)
                except json.JSONDecodeError:
                    continue


# ── OpenAI 协议 ─────────────────────────────────────────────

async def call_openai(
    channel: dict,
    system: str,
    messages: list[dict],
    tools: list[dict] | None = None,
    max_tokens: int | None = None,
) -> dict:
    headers = {
        "content-type": "application/json",
        "authorization": f"Bearer {channel['api_key']}",
    }
    oai_messages = [{"role": "system", "content": system}] + messages
    body: dict = {
        "model": channel["model"],
        "max_tokens": max_tokens or channel.get("max_tokens", 8192),
        "messages": oai_messages,
    }
    if tools:
        body["tools"] = [
            {"type": "function", "function": t["function"] if "function" in t else t}
            for t in tools
        ]

    url = channel["base_url"].rstrip("/") + "/chat/completions"
    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(url, headers=headers, json=body)
        resp.raise_for_status()
        return resp.json()


# ── 统一调用入口 ─────────────────────────────────────────────

async def call_llm(
    task: str = "agent",
    system: str = "",
    messages: list[dict] | None = None,
    tools: list[dict] | None = None,
    max_tokens: int | None = None,
) -> dict:
    ch = get_channel(task)
    messages = messages or []
    if ch["protocol"] == "anthropic":
        return await call_anthropic(ch, system, messages, tools, max_tokens)
    else:
        return await call_openai(ch, system, messages, tools, max_tokens)


def parse_response(resp: dict, protocol: str = "anthropic") -> dict:
    """统一解析 LLM 响应为 {text, tool_calls, stop_reason} 结构。"""
    if protocol == "anthropic":
        text_parts = []
        tool_calls = []
        stop_reason = resp.get("stop_reason", "end_turn")
        for block in resp.get("content", []):
            if block.get("type") == "text":
                text_parts.append(block["text"])
            elif block.get("type") == "tool_use":
                tool_calls.append({
                    "id": block["id"],
                    "name": block["name"],
                    "input": block["input"],
                })
        return {
            "text": "\n".join(text_parts),
            "tool_calls": tool_calls,
            "stop_reason": stop_reason,
        }
    else:
        choice = resp.get("choices", [{}])[0]
        msg = choice.get("message", {})
        tool_calls = []
        for tc in msg.get("tool_calls", []):
            tool_calls.append({
                "id": tc["id"],
                "name": tc["function"]["name"],
                "input": json.loads(tc["function"]["arguments"]),
            })
        return {
            "text": msg.get("content", "") or "",
            "tool_calls": tool_calls,
            "stop_reason": "tool_use" if tool_calls else choice.get("finish_reason", "stop"),
        }


# ── 流式调用（逐字返回文本，收集完整 tool_use） ───────────────

async def call_llm_stream(
    task: str = "agent",
    system: str = "",
    messages: list[dict] | None = None,
    tools: list[dict] | None = None,
    max_tokens: int | None = None,
    on_text: callable = None,
) -> dict:
    """流式调用 LLM，文本逐块通过 on_text 回调，最终返回完整解析结果。"""
    ch = get_channel(task)
    messages = messages or []

    if ch["protocol"] == "anthropic":
        return await _stream_anthropic(ch, system, messages, tools, max_tokens, on_text)
    else:
        return await _stream_openai(ch, system, messages, tools, max_tokens, on_text)


async def _stream_anthropic(ch, system, messages, tools, max_tokens, on_text):
    headers = {
        "content-type": "application/json",
        "x-api-key": ch["api_key"],
        "anthropic-version": "2023-06-01",
    }
    body: dict = {
        "model": ch["model"],
        "max_tokens": max_tokens or ch.get("max_tokens", 8192),
        "system": system,
        "messages": messages,
        "stream": True,
    }
    if tools:
        body["tools"] = tools

    url = ch["base_url"].rstrip("/") + "/v1/messages"
    text_parts = []
    tool_calls = []
    stop_reason = "end_turn"
    current_tool = None

    async with httpx.AsyncClient(timeout=120) as client:
        async with client.stream("POST", url, headers=headers, json=body) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line.startswith("data: "):
                    continue
                data = line[6:]
                if data == "[DONE]":
                    break
                try:
                    ev = json.loads(data)
                except json.JSONDecodeError:
                    continue

                etype = ev.get("type", "")

                if etype == "content_block_delta":
                    delta = ev.get("delta", {})
                    if delta.get("type") == "text_delta":
                        chunk = delta.get("text", "")
                        text_parts.append(chunk)
                        if on_text:
                            if asyncio.iscoroutinefunction(on_text):
                                await on_text(chunk)
                            else:
                                on_text(chunk)
                    elif delta.get("type") == "input_json_delta":
                        if current_tool:
                            current_tool["raw_json"] += delta.get("partial_json", "")

                elif etype == "content_block_start":
                    cb = ev.get("content_block", {})
                    if cb.get("type") == "tool_use":
                        current_tool = {"id": cb["id"], "name": cb["name"], "raw_json": ""}

                elif etype == "content_block_stop":
                    if current_tool:
                        try:
                            inp = json.loads(current_tool["raw_json"]) if current_tool["raw_json"] else {}
                        except json.JSONDecodeError:
                            inp = {}
                        tool_calls.append({"id": current_tool["id"], "name": current_tool["name"], "input": inp})
                        current_tool = None

                elif etype == "message_delta":
                    stop_reason = ev.get("delta", {}).get("stop_reason", stop_reason)

    return {
        "text": "".join(text_parts),
        "tool_calls": tool_calls,
        "stop_reason": stop_reason,
    }


async def _stream_openai(ch, system, messages, tools, max_tokens, on_text):
    headers = {
        "content-type": "application/json",
        "authorization": f"Bearer {ch['api_key']}",
    }
    oai_messages = [{"role": "system", "content": system}] + messages
    body: dict = {
        "model": ch["model"],
        "max_tokens": max_tokens or ch.get("max_tokens", 8192),
        "messages": oai_messages,
        "stream": True,
    }
    if tools:
        body["tools"] = [{"type": "function", "function": t} for t in tools]

    url = ch["base_url"].rstrip("/") + "/chat/completions"
    text_parts = []
    tool_calls = []
    stop_reason = "stop"
    tool_map = {}

    async with httpx.AsyncClient(timeout=120) as client:
        async with client.stream("POST", url, headers=headers, json=body) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line.startswith("data: "):
                    continue
                data = line[6:]
                if data == "[DONE]":
                    break
                try:
                    ev = json.loads(data)
                except json.JSONDecodeError:
                    continue

                choice = ev.get("choices", [{}])[0]
                delta = choice.get("delta", {})
                stop_reason = choice.get("finish_reason") or stop_reason

                if "content" in delta and delta["content"]:
                    chunk = delta["content"]
                    text_parts.append(chunk)
                    if on_text:
                        if asyncio.iscoroutinefunction(on_text):
                            await on_text(chunk)
                        else:
                            on_text(chunk)

                if "tool_calls" in delta:
                    for tc in delta["tool_calls"]:
                        idx = tc.get("index", 0)
                        if idx not in tool_map:
                            tool_map[idx] = {"id": tc["id"], "name": "", "raw_args": ""}
                        if tc.get("id"):
                            tool_map[idx]["id"] = tc["id"]
                        fn = tc.get("function", {})
                        if fn.get("name"):
                            tool_map[idx]["name"] = fn["name"]
                        if fn.get("arguments"):
                            tool_map[idx]["raw_args"] += fn["arguments"]

    for idx in sorted(tool_map):
        t = tool_map[idx]
        try:
            inp = json.loads(t["raw_args"]) if t["raw_args"] else {}
        except json.JSONDecodeError:
            inp = {}
        tool_calls.append({"id": t["id"], "name": t["name"], "input": inp})

    return {
        "text": "".join(text_parts),
        "tool_calls": tool_calls,
        "stop_reason": "tool_use" if tool_calls else stop_reason,
    }


import asyncio
