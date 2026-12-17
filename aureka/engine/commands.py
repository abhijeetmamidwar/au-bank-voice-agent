"""What the engine sends back to whatever is driving it (a terminal, a test, or the voice pipeline)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Say:
    text: str
    lang: str
    source: str  # "gate" (a template) or "model" (a sentence that passed the speech guard)
    utt_id: str
    chime: bool = False
    kind: str = ""  # "readback", "greeting", "otp", ...

    def to_dict(self) -> dict:
        return {"type": "say", **asdict(self)}


@dataclass
class HandOver:
    team: str
    record: dict

    def to_dict(self) -> dict:
        return {"type": "handover", "team": self.team, "record": self.record}


@dataclass
class EndCall:
    outcome: str

    def to_dict(self) -> dict:
        return {"type": "end", "outcome": self.outcome}


@dataclass
class Screen:
    """An event for the judges' screen. Nothing here is spoken."""
    kind: str
    data: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"type": "screen", "kind": self.kind, "data": self.data}
