"""
LLM 客户端。协议实现直接对齐 v3 项目 llm_client.py（Anthropic + OpenAI 双协议，
httpx 直连），本文件只保留非流式调用——批处理流水线不需要逐字流式输出。

未来如果要把某个阶段升级成交互式 Agent（例如阶段6人工审核变成 Agent 自主决策），
可以直接复用这里的 call_llm，不需要改协议层。
"""
import json
from typing import Optional

import httpx

from config.settings import get_channel


def call_llm(task: str, system: str, user_prompt: str, max_tokens: Optional[int] = None) -> str:
    """同步调用 LLM，返回纯文本内容。task 对应 config.json 的 task_mapping key。"""
    channel = get_channel(task)
    messages = [{"role": "user", "content": user_prompt}]

    if channel["protocol"] == "anthropic":
        return _call_anthropic(channel, system, messages, max_tokens)
    return _call_openai(channel, system, messages, max_tokens)


def _call_anthropic(channel: dict, system: str, messages: list[dict], max_tokens: Optional[int]) -> str:
    headers = {
        "content-type": "application/json",
        "x-api-key": channel["api_key"],
        "anthropic-version": "2023-06-01",
    }
    body = {
        "model": channel["model"],
        "max_tokens": max_tokens or channel.get("max_tokens", 8192),
        "system": system,
        "messages": messages,
    }
    url = channel["base_url"].rstrip("/") + "/v1/messages"
    with httpx.Client(timeout=120) as client:
        resp = client.post(url, headers=headers, json=body)
        resp.raise_for_status()
        data = resp.json()
    text_parts = [b["text"] for b in data.get("content", []) if b.get("type") == "text"]
    return "\n".join(text_parts)


def _call_openai(channel: dict, system: str, messages: list[dict], max_tokens: Optional[int]) -> str:
    headers = {
        "content-type": "application/json",
        "authorization": f"Bearer {channel['api_key']}",
    }
    oai_messages = [{"role": "system", "content": system}] + messages
    body = {
        "model": channel["model"],
        "max_tokens": max_tokens or channel.get("max_tokens", 8192),
        "messages": oai_messages,
    }
    url = channel["base_url"].rstrip("/") + "/chat/completions"
    with httpx.Client(timeout=120) as client:
        resp = client.post(url, headers=headers, json=body)
        resp.raise_for_status()
        data = resp.json()
    return data.get("choices", [{}])[0].get("message", {}).get("content", "") or ""
