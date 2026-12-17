from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Pending:
    id: str
    kind: str  # "block" or "control"
    params: dict
    readback_key: str
    readback_params: dict
    created: datetime
    readback_utt: str | None = None
    readback_done: bool = False
    deadline: datetime | None = None
    unclear: int = 0


@dataclass
class Session:
    call_id: str
    caller_id: str
    started: datetime
    lang: str = "en"
    cif: str | None = None  # from caller ID; NOT proof of identity until auth_level > 0
    first_name: str | None = None
    auth_level: int = 0  # 0 none, 2 account details, 3 card actions
    verified_at: datetime | None = None
    state: str = "idle"  # idle | otp | confirm | ended
    otp_buffer: str = ""
    otp_purpose: str | None = None
    otp_resume: dict | None = None
    otp_nonmatch: int = 0
    pending: Pending | None = None
    messages: list[dict] = field(default_factory=list)
    account_handles: list[dict] = field(default_factory=list)
    card_handles: list[dict] = field(default_factory=list)
    decisions: list[dict] = field(default_factory=list)
    caller_turns: list[str] = field(default_factory=list)
    fraud_reason: str | None = None
    invalid_handles: int = 0
    guard_drops: int = 0
    low_conf: int = 0
    repeats: dict = field(default_factory=dict)
    utt_counter: int = 0
    last_activity: datetime | None = None
    outcome: str | None = None
    did_write: bool = False
    answered: bool = False
    bank_status_unknown: bool = False
    handed_over: str | None = None
    model_mode: str = "honest"
    out: list = field(default_factory=list)
    sink: object = None

    @property
    def caller_last4(self) -> str:
        return self.caller_id[-4:]
