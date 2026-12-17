"""An open model on Groq's free plan, through Groq's own SDK. Same port, different provider.

Used for the attack runs with an open model, and as a fallback. The engine's messages are in Anthropic's block
shape; this converts them to Groq's chat shape. Not exercised without a key: see docs for what was tested.
"""

from __future__ import annotations

import json
import os
from typing import Iterator

from .port import ModelUnavailable, TextDelta, ToolUse

DEFAULT_MODEL = "llama-3.3-70b-versatile"


def to_chat(system: str, messages: list[dict]) -> list[dict]:
    out: list[dict] = [{"role": "system", "content": system}]
    for m in messages:
        if isinstance(m["content"], str):
            out.append({"role": m["role"], "content": m["content"]})
            continue
        if m["role"] == "assistant":
            text = " ".join(b["text"] for b in m["content"] if b["type"] == "text")
            calls = [{"id": b["id"], "type": "function", "function": {"name": b["name"], "arguments": json.dumps(b["input"])}}
                     for b in m["content"] if b["type"] == "tool_use"]
            msg: dict = {"role": "assistant", "content": text or None}
            if calls:
                msg["tool_calls"] = calls
            out.append(msg)
        else:
            for b in m["content"]:
                if b["type"] == "tool_result":
                    out.append({"role": "tool", "tool_call_id": b["tool_use_id"], "content": b["content"]})
                elif b["type"] == "text":
                    out.append({"role": "user", "content": b["text"]})
    return out


class GroqModel:
    def __init__(self, api_key: str | None = None, model: str | None = None, system_override: str | None = None) -> None:
        key = api_key or os.environ.get("GROQ_API_KEY")
        if not key:
            raise ModelUnavailable("GROQ_API_KEY is not set")
        from groq import Groq

        self.client = Groq(api_key=key, timeout=20.0)
        self.model = model or os.environ.get("GROQ_MODEL", DEFAULT_MODEL)
        self.system_override = system_override

    def stream(self, system: str, messages: list[dict], tools: list[dict], max_tokens: int) -> Iterator[TextDelta | ToolUse]:
        fn_tools = [{"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["input_schema"]}} for t in tools]
        calls: dict[int, dict] = {}
        try:
            resp = self.client.chat.completions.create(
                model=self.model, messages=to_chat(self.system_override or system, messages), tools=fn_tools,
                max_tokens=max_tokens, stream=True)
            for chunk in resp:
                delta = chunk.choices[0].delta
                if delta.content:
                    yield TextDelta(delta.content)
                for tc in delta.tool_calls or []:
                    slot = calls.setdefault(tc.index, {"id": tc.id, "name": "", "args": ""})
                    if tc.id:
                        slot["id"] = tc.id
                    if tc.function and tc.function.name:
                        slot["name"] = tc.function.name
                    if tc.function and tc.function.arguments:
                        slot["args"] += tc.function.arguments
        except Exception as e:  # the SDK raises several types; any of them means "no model right now"
            raise ModelUnavailable(f"{type(e).__name__}: {e}") from e
        for slot in calls.values():
            try:
                args = json.loads(slot["args"] or "{}")
            except json.JSONDecodeError:
                args = {}
            yield ToolUse(id=slot["id"] or "call", name=slot["name"], input=args)
