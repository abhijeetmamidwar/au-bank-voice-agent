"""A model that follows a script. For tests and for running the engine with no key.

`ScriptedModel` takes a list of steps; each call of `stream` plays the next step. A step is a list of events
(TextDelta or ToolUse) or a callable that receives (system, messages) and returns that list, so a test can write a
model that behaves well, or one that tries everything the jailbroken model might.
"""

from __future__ import annotations

import itertools
from typing import Callable, Iterator

from .port import ModelUnavailable, TextDelta, ToolUse

_ids = itertools.count(1)


def say(text: str) -> TextDelta:
    return TextDelta(text)


def tool(name: str, **kw) -> ToolUse:
    return ToolUse(id=f"toolu_{next(_ids):04d}", name=name, input=kw)


class ScriptedModel:
    def __init__(self, steps: list | None = None, then_fail: bool = False) -> None:
        self.steps = list(steps or [])
        self.calls: list[dict] = []
        self.then_fail = then_fail

    def push(self, *steps) -> None:
        self.steps.extend(steps)

    def stream(self, system: str, messages: list[dict], tools: list[dict], max_tokens: int) -> Iterator[TextDelta | ToolUse]:
        self.calls.append({"system": system, "messages": [dict(m) for m in messages]})
        if not self.steps:
            if self.then_fail:
                raise ModelUnavailable("script ended")
            yield TextDelta("Okay.")
            return
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        events: list = step(system, messages) if isinstance(step, Callable) else step
        yield from events
