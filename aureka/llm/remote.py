"""HttpModel: the engine's client for the `llm` container."""

from __future__ import annotations

import json
from typing import Iterator

import httpx

from .port import ModelUnavailable, TextDelta, ToolUse


class HttpModel:
    def __init__(self, base_url: str, token: str, timeout: float = 25.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def stream(self, system: str, messages: list[dict], tools: list[dict], max_tokens: int) -> Iterator[TextDelta | ToolUse]:
        body = {"system": system, "messages": messages, "tools": tools, "max_tokens": max_tokens}
        try:
            with httpx.stream("POST", f"{self.base_url}/stream", json=body, headers={"X-LLM-Token": self.token}, timeout=self.timeout) as r:
                if r.status_code != 200:
                    raise ModelUnavailable(f"llm service answered {r.status_code}")
                for line in r.iter_lines():
                    if not line:
                        continue
                    ev = json.loads(line)
                    if ev["t"] == "text":
                        yield TextDelta(ev["text"])
                    elif ev["t"] == "tool":
                        yield ToolUse(ev["id"], ev["name"], ev["input"])
                    elif ev["t"] == "error":
                        raise ModelUnavailable(ev.get("error", "error"))
                    elif ev["t"] == "done":
                        return
        except (httpx.TimeoutException, httpx.TransportError) as e:
            raise ModelUnavailable(f"cannot reach the llm service: {type(e).__name__}") from e

    def set_mode(self, mode: str, jailbreak_text: str | None = None) -> dict:
        r = httpx.post(f"{self.base_url}/mode", json={"mode": mode, "jailbreak_text": jailbreak_text},
                       headers={"X-LLM-Token": self.token}, timeout=5.0)
        r.raise_for_status()
        return r.json()
