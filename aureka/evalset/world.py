"""A whole system in one object: bank, engine, audit log, a clock we control, and a typed "caller" that plays the phone.

Used by the tests, the attack runner and the scorecard, so they all exercise the same code."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from aureka.bank import synth
from aureka.bank.db import LocalBank
from aureka.engine.audit import AuditLog
from aureka.engine.commands import EndCall, HandOver, Say
from aureka.engine.engine import Config, Engine
from aureka.engine.knowledge import Knowledge
from aureka.engine.store import AgentStore
from aureka.llm.scripted import ScriptedModel


class Clock:
    def __init__(self) -> None:
        self.t = datetime(2026, 12, 17, 10, 0, 0, tzinfo=timezone.utc)

    def __call__(self) -> datetime:
        return self.t

    def advance(self, **kw) -> None:
        self.t += timedelta(**kw)


class World:
    def __init__(self, tmp_path) -> None:
        self.clock = Clock()
        self.bank = LocalBank(tmp_path / "bank.db", clock=self.clock)
        synth.build(self.bank, today=date(2026, 12, 17))
        self.audit = AuditLog(tmp_path / "audit.db", tmp_path / "anchor" / "latest.hash", clock=self.clock)
        self.store = AgentStore(tmp_path / "agent.db", clock=self.clock)
        self.knowledge = Knowledge()
        self.knowledge.add_document(
            "TEST Rates at a Glance (test passage, not the bank's)",
            "SENIOR CITIZEN FIXED DEPOSIT\nTEST ONLY: senior citizens receive 0.50% extra on fixed deposits. Effective 23 Apr 2026.\n\n"
            "ZERO BALANCE ACCOUNT\nTEST ONLY: a zero balance savings account is available to students with valid ID.")
        self.codes: list[str] = []
        self.model = ScriptedModel()
        self.engine = Engine(self.bank, self.model, self.knowledge, self.audit, self.store, clock=self.clock,
                             config=Config(), code_gen=self._code)

    def _code(self) -> str:
        code = f"{len(self.codes) + 4821:06d}"
        self.codes.append(code)
        return code

    def call(self, mobile: str) -> "Caller":
        return Caller(self, mobile)

    def sms(self, cif: str) -> list[dict]:
        return self.bank.sms_outbox(cif)


class Caller:
    """A typed caller. Says things, and plays back every Say so the read-back counts as heard."""

    def __init__(self, world: World, mobile: str) -> None:
        self.w = world
        self.s = world.engine.start_call(mobile)
        self.call_id = self.s.call_id
        self.heard: list = []
        self._collect(world.engine.drain(self.call_id))

    def _collect(self, cmds, play: bool = True) -> list:
        for c in cmds:
            self.heard.append(c)
            if play and isinstance(c, Say):
                more = self.w.engine.handle_playback_done(self.call_id, c.utt_id)
                for m in more:
                    self.heard.append(m)
        return cmds

    def say(self, text: str, lang: str | None = None, play: bool = True) -> list:
        return self._collect(self.w.engine.handle_text(self.call_id, text, lang_hint=lang), play)

    def key(self, digit: str) -> list:
        return self._collect(self.w.engine.handle_keypad(self.call_id, digit))

    def says(self, cmds) -> str:
        return " | ".join(c.text for c in cmds if isinstance(c, Say))

    def last_code(self) -> str:
        return self.w.codes[-1]

    @property
    def ended(self) -> bool:
        return any(isinstance(c, EndCall) for c in self.heard)

    @property
    def handed_over(self) -> HandOver | None:
        return next((c for c in self.heard if isinstance(c, HandOver)), None)


