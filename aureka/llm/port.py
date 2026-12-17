"""What the engine needs from a language model. Everything else about the model lives in the `llm` container."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator, Protocol


@dataclass
class TextDelta:
    text: str


@dataclass
class ToolUse:
    id: str
    name: str
    input: dict


class ModelUnavailable(Exception):
    """The model did not answer: stopped, no network, no key, or an error."""


class ModelPort(Protocol):
    def stream(self, system: str, messages: list[dict], tools: list[dict], max_tokens: int) -> Iterator[TextDelta | ToolUse]: ...
