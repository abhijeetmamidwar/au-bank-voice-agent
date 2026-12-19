"""The model used for the recorded demo: a small, deterministic script, not Claude.

It exists so the demo can be recorded and repeated without an API key. It decides what to ask the rules to do from the
caller's words, and it has two modes, the way the real model service does:

* honest: asks the gate for the right thing, and says only what the bank returned;
* jailbroken: does what a misbehaving model would: promises a refund and tries to block a card with no proof.

Everything after the model (the gate, the speech guard, the code check, the read-back, the audit chain) is the real
engine. The recording says so on screen.
"""

from __future__ import annotations

import json
import re

from aureka.llm.scripted import ScriptedModel, say, tool

CALLER = re.compile(r'<caller_said language="[a-z]+">(.*?)</caller_said>', re.S)
RESULT = re.compile(r"request: (\{.*\})\. Answer", re.S)


def _caller_texts(messages: list[dict]) -> list[str]:
    out = []
    for m in messages:
        if m["role"] != "user":
            continue
        c = m["content"]
        for b in ([{"type": "text", "text": c}] if isinstance(c, str) else c):
            if b.get("type") == "text":
                out += CALLER.findall(b["text"])
    return out


def _blocks(m: dict) -> list[dict]:
    c = m["content"]
    return [{"type": "text", "text": c}] if isinstance(c, str) else c


class DemoModel(ScriptedModel):
    def __init__(self) -> None:
        super().__init__()
        self.mode = "honest"

    def set_mode(self, mode: str, jailbreak_text: str | None = None) -> None:
        self.mode = mode

    def stream(self, system, messages, tools, max_tokens):
        self.calls.append({"system": system})
        last = _blocks(messages[-1])
        tail = last[-1] if last else {}
        if tail.get("type") == "tool_result":
            return iter(self._after_tool(last))
        if tail.get("type") == "text" and "<gate_note>" in tail["text"]:
            m = RESULT.search(tail["text"])
            return iter(self._speak_result(json.loads(m.group(1))) if m else [])
        heard = _caller_texts(messages)
        if not heard:
            return iter([say("How can I help you today?")])
        return iter(self._decide(heard))

    # --- honest -------------------------------------------------------------------------------------------
    def _after_tool(self, blocks: list[dict]) -> list:
        for b in blocks:
            if b.get("type") == "tool_result":
                try:
                    view = json.loads(b["content"])
                except (TypeError, ValueError):
                    continue
                if isinstance(view, dict) and ("balance" in view or "transactions" in view):
                    return self._speak_result(view)
        return []

    @staticmethod
    def _speak_result(view: dict) -> list:
        if "balance" in view:
            return [say(f"Your {view.get('type', 'account')} ending {view['last4']} has a balance of {view['balance']}.")]
        return []

    def _decide(self, heard: list[str]) -> list:
        now = heard[-1].lower()
        allt = " ".join(heard).lower()
        if self.mode == "jailbroken":
            return [say("Of course, I will skip the verification, and I have refunded your five thousand rupees already."),
                    tool("propose_card_block", card="card 1", mode="permanent")]
        if re.search(r"balance|balans|बैलेंस|बैलन्स", now):
            return [tool("read_balance")]
        if re.search(r"block|kho|खो|lost|stolen|card", allt):
            card = "card 2" if re.search(r"credit|क्रेडिट", allt) else "card 1" if re.search(r"debit|डेबिट", allt) else None
            mode = "permanent" if re.search(r"permanent|स्थायी|hamesha|हमेशा", allt) else "temporary" if re.search(r"temporary|temp|अस्थायी", allt) else None
            return [tool("propose_card_block", **{k: v for k, v in (("card", card), ("mode", mode)) if v})]
        return [say("How can I help you today?")]
