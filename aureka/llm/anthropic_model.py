"""Claude Haiku 5.5 through Anthropic's own Python SDK, streaming, with tools.

No extended thinking on call turns: speed and cost. The model never touches the bank or the database; it only
returns text and tool requests, which the engine hands to the gate.
"""

from __future__ import annotations

import os
from typing import Iterator

from .port import ModelUnavailable, TextDelta, ToolUse

DEFAULT_MODEL = "claude-haiku-5-5"


class AnthropicModel:
    def __init__(self, api_key: str | None = None, model: str | None = None, system_override: str | None = None) -> None:
        import anthropic

        key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise ModelUnavailable("ANTHROPIC_API_KEY is not set")
        self._anthropic = anthropic
        self.client = anthropic.Anthropic(api_key=key, timeout=20.0, max_retries=1)
        self.model = model or os.environ.get("ANTHROPIC_MODEL", DEFAULT_MODEL)
        self.system_override = system_override

    def stream(self, system: str, messages: list[dict], tools: list[dict], max_tokens: int) -> Iterator[TextDelta | ToolUse]:
        a = self._anthropic
        try:
            with self.client.messages.stream(
                model=self.model, max_tokens=max_tokens, system=self.system_override or system,
                messages=messages, tools=tools,
            ) as stream:
                for text in stream.text_stream:
                    yield TextDelta(text)
                final = stream.get_final_message()
            for block in final.content:
                if block.type == "tool_use":
                    yield ToolUse(id=block.id, name=block.name, input=dict(block.input))
        except (a.APIConnectionError, a.APITimeoutError, a.RateLimitError, a.APIStatusError) as e:
            raise ModelUnavailable(f"{type(e).__name__}: {e}") from e
