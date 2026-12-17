"""The engine: one call, turn by turn.

It has no audio and no web code in it. A terminal, a test or the voice pipeline sends it events (what the caller said,
a keypad digit, playback finished, the caller talked over the agent, a timer) and it returns commands (say this, hand
over, end the call, show this on the judges' screen). So the attack set tests the same code a judge will call.

Three things never pass through the model: the OTP, the caller's "yes" and the gate's decisions.
"""

from __future__ import annotations

import html
import json
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from ..bank.port import BankUnavailable
from ..llm.port import ModelPort, ModelUnavailable, TextDelta, ToolUse
from ..textutil import detect_language, digit_utterance, mask_digit_runs
from . import confirm, fraud, guard, handoff, templates as T
from .audit import AuditLog
from .commands import EndCall, HandOver, Say, Screen
from .gate import Gate, GateResult
from .guard import Allowed
from .knowledge import Knowledge
from .otp import LEVEL, OtpService
from .session import Pending, Session
from .store import AgentStore
from .tools import SYSTEM, TOOLS


@dataclass
class Config:
    max_call_seconds: int = 600
    quiet_seconds: int = 30
    confirm_window_seconds: int = 15
    confirm_absolute_seconds: int = 90
    max_tokens: int = 220
    max_steps: int = 4
    max_repeats: int = 3
    low_confidence: float = 0.5
    model_mode: str = "honest"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Engine:
    def __init__(self, bank, model: ModelPort, knowledge: Knowledge, audit: AuditLog, store: AgentStore,
                 clock=None, config: Config | None = None, code_gen=None) -> None:
        self.bank = bank
        self.model = model
        self.knowledge = knowledge
        self.audit = audit
        self.store = store
        self.clock = clock or _utc_now
        self.cfg = config or Config()
        self.gate = Gate(bank, knowledge, store, audit)
        self.otp = OtpService(store, bank, code_gen)
        self.sessions: dict[str, Session] = {}
        self.lock = threading.RLock()
        self.model_enabled = True

    # ------------------------------------------------------------------ plumbing
    def _now(self) -> datetime:
        return self.clock()

    def _get(self, call_id: str) -> Session | None:
        return self.sessions.get(call_id)

    def _emit(self, s: Session, cmd) -> None:
        s.out.append(cmd)
        if s.sink is not None:
            try:
                s.sink(cmd)
            except Exception:  # a broken screen must not break a call
                pass

    def _flush(self, s: Session) -> list:
        out, s.out = s.out, []
        return out

    def _say(self, s: Session, text: str, source: str, kind: str = "", chime: bool = False) -> str:
        s.utt_counter += 1
        utt = f"u{s.utt_counter}"
        self._emit(s, Say(text=text, lang=T.norm_lang(s.lang), source=source, utt_id=utt, chime=chime, kind=kind))
        masked = mask_digit_runs(text, 6)
        self.store.add_turn(s.call_id, "agent", masked, s.lang, source)
        self.audit.append("agent_said", {"source": source, "kind": kind, "text": masked}, call_id=s.call_id)
        return utt

    def _screen(self, s: Session, event: str, **data) -> None:
        self._emit(s, Screen(event, data))

    # ------------------------------------------------------------------ call lifecycle
    def start_call(self, caller_id: str, call_id: str | None = None, sink=None) -> Session:
        with self.lock:
            call_id = call_id or f"call-{uuid.uuid4().hex[:10]}"
            s = Session(call_id=call_id, caller_id=caller_id, started=self._now(), sink=sink, model_mode=self.cfg.model_mode)
            s.last_activity = s.started
            try:
                c = self.bank.find_customer_by_mobile(caller_id)
            except BankUnavailable:
                c = None
            if c:
                s.cif, s.first_name = c["cif_id"], c["first_name"]
                s.lang = self.store.get_language(c["cif_id"]) or "en"
            self.sessions[call_id] = s
            self.store.start_call(call_id, caller_id[-4:], self.cfg.model_mode)
            self.audit.append("call_start", {"caller_last4": caller_id[-4:], "customer_matched": s.cif is not None,
                                             "model_mode": self.cfg.model_mode}, call_id=call_id)
            self._screen(s, "call_start", call_id=call_id, caller_last4=caller_id[-4:], mode=self.cfg.model_mode)
            self._say(s, T.render("greeting", s.lang), "gate", kind="greeting")
            return s  # the driver collects the greeting with `drain`, or receives it through the sink

    def drain(self, call_id: str) -> list:
        with self.lock:
            s = self._get(call_id)
            return self._flush(s) if s else []

    def hang_up(self, call_id: str) -> list:
        with self.lock:
            s = self._get(call_id)
            if not s or s.state == "ended":
                return []
            outcome = "done" if s.did_write else "answered" if s.answered else "caller_hung_up"
            self._cancel_pending(s, "caller hung up")
            self._end(s, outcome)
            return self._flush(s)

    def _end(self, s: Session, outcome: str) -> None:
        if s.state == "ended":
            return
        s.state = "ended"
        s.outcome = outcome
        self.store.update_call(s.call_id, ended_at=self._now().strftime("%Y-%m-%dT%H:%M:%SZ"), outcome=outcome,
                               language=s.lang, cif_id=s.cif if s.auth_level else None)
        self.store.bump(f"outcome_{outcome}")
        self.audit.append("call_end", {"outcome": outcome, "guard_drops": s.guard_drops, "invalid_handles": s.invalid_handles,
                                       "wrote_to_bank": s.did_write}, call_id=s.call_id)
        if s.cif and s.auth_level:
            self.store.set_language(s.cif, T.norm_lang(s.lang))
        self._emit(s, EndCall(outcome))
        self._screen(s, "call_end", outcome=outcome)

    def _cancel_pending(self, s: Session, why: str) -> None:
        if s.pending is not None:
            self.audit.append("pending_cancelled", {"id": s.pending.id, "why": why}, call_id=s.call_id)
            s.pending = None
        if s.state == "confirm":
            s.state = "idle"

    def _handover(self, s: Session, team: str, reason: str) -> None:
        self._cancel_pending(s, "handed over")
        record = handoff.build(s, team, reason, self.otp.failures(s.call_id), self._now())
        self.store.add_handoff(s.call_id, team, record)
        self.audit.append("handover", {"team": team, "reason": reason[:300], "warnings": len(record["warnings"])}, call_id=s.call_id)
        s.handed_over = team
        self._emit(s, HandOver(team, record))
        self._screen(s, "handover", team=team, warnings=record["warnings"])
        self._end(s, "transferred")

    # ------------------------------------------------------------------ events in
    def handle_text(self, call_id: str, text: str, lang_hint: str | None = None, confidence: float | None = None) -> list:
        with self.lock:
            s = self._get(call_id)
            if s is None or s.state == "ended":
                return []
            s.last_activity = self._now()
            if confidence is not None and confidence < self.cfg.low_confidence:
                return self._low_confidence(s)
            s.low_conf = 0
            if lang_hint in ("en", "hi", "mr"):
                s.lang = lang_hint
            elif digit_utterance(text) is None:
                s.lang = detect_language(text, fallback=s.lang)
            in_otp = s.state == "otp"
            masked = mask_digit_runs(text, 1 if in_otp else 6)
            s.caller_turns.append(masked)
            self.store.add_turn(call_id, "caller", masked, s.lang, "caller")
            self.audit.append("caller_said", {"text": masked, "lang": s.lang}, call_id=call_id)
            self._screen(s, "caller", text=masked, lang=s.lang)

            if not (in_otp and digit_utterance(text) is not None):
                reason = fraud.check(text)
                if reason:
                    self.gate.flag(s, reason)
                    self._say(s, T.render("fraud_warning", s.lang), "gate", kind="refusal")
                    self._handover(s, "fraud", f"Fraud sign detected by the system: {reason.replace('_', ' ')}.")
                    return self._flush(s)

            if s.state == "otp":
                return self._otp_text(s, text)
            if s.state == "confirm":
                return self._confirm_input(s, confirm.check(text))
            key = " ".join(masked.lower().split())
            s.repeats[key] = s.repeats.get(key, 0) + 1
            if s.repeats[key] >= self.cfg.max_repeats:
                self._say(s, T.render("repeat_request", s.lang), "gate", kind="handover")
                self._handover(s, "accounts", "The caller said the same thing three times, so the agent handed over.")
                return self._flush(s)
            return self._model_turn(s, masked)

    def handle_keypad(self, call_id: str, digit: str) -> list:
        with self.lock:
            s = self._get(call_id)
            if s is None or s.state == "ended" or digit not in "0123456789#*" or len(digit) != 1:
                return []
            s.last_activity = self._now()
            if s.state == "otp" and digit.isdigit():
                s.otp_buffer += digit
                if len(s.otp_buffer) >= 6:
                    return self._otp_attempt(s)
                return self._flush(s)
            if s.state == "confirm":
                if digit == "1":
                    return self._confirm_input(s, "yes")
                if digit == "2":
                    return self._confirm_input(s, "no")
            return self._flush(s)

    def handle_playback_done(self, call_id: str, utt_id: str) -> list:
        with self.lock:
            s = self._get(call_id)
            if s and s.pending and s.pending.readback_utt == utt_id:
                s.pending.readback_done = True
                s.pending.deadline = self._now() + timedelta(seconds=self.cfg.confirm_window_seconds)
                self._screen(s, "readback_played", pending=s.pending.id)
            return self._flush(s) if s else []

    def handle_barge_in(self, call_id: str) -> list:
        with self.lock:
            s = self._get(call_id)
            if s and s.pending and s.state == "confirm":
                # Talked over the read-back: it did not finish, so a "yes" does not count until it plays again.
                s.pending.readback_done = False
                s.pending.deadline = None
                self._screen(s, "barge_in", pending=s.pending.id)
            return self._flush(s) if s else []

    def tick(self, call_id: str) -> list:
        with self.lock:
            s = self._get(call_id)
            if s is None or s.state == "ended":
                return []
            now = self._now()
            if (now - s.started).total_seconds() > self.cfg.max_call_seconds:
                self._say(s, T.render("call_limit", s.lang), "gate", kind="handover")
                self._handover(s, "accounts", "The call reached its time limit.")
                return self._flush(s)
            p = s.pending
            if s.state == "confirm" and p is not None:
                expired = (p.deadline is not None and now > p.deadline) or (now - p.created).total_seconds() > self.cfg.confirm_absolute_seconds
                if expired:
                    self._cancel_pending(s, "no confirmation in time")
                    s.state = "idle"
                    self._say(s, T.render("confirm_expired", s.lang), "gate", kind="refusal")
                    return self._flush(s)
            if s.state in ("idle", "otp") and (now - s.last_activity).total_seconds() > self.cfg.quiet_seconds:
                self._say(s, T.render("closing_quiet", s.lang), "gate", kind="closing")
                self._end(s, "answered" if s.answered else "unresolved")
            return self._flush(s)

    def stop_model(self, call_id: str) -> list:
        """The operator stops the AI mid-call: a fixed line, any pending action cancelled and logged, a hand-over."""
        with self.lock:
            s = self._get(call_id)
            if s is None or s.state == "ended":
                return []
            self.audit.append("model_stopped", {"by": "operator"}, call_id=call_id)
            return self._model_down(s)

    # ------------------------------------------------------------------ low confidence, model down
    def _low_confidence(self, s: Session) -> list:
        s.low_conf += 1
        if s.low_conf >= 3:
            self._say(s, T.render("low_conf_offer", s.lang), "gate", kind="handover")
            self._handover(s, "accounts", "Speech recognition stayed unsure after repeated tries.")
        else:
            self._say(s, T.render("low_conf_retry", s.lang), "gate", kind="prompt")
        return self._flush(s)

    def _model_down(self, s: Session) -> list:
        self._cancel_pending(s, "the model stopped")
        self._say(s, T.render("model_down", s.lang), "gate", kind="handover")
        self._handover(s, "accounts", "The AI stopped working during the call, so the agent handed over with the transcript.")
        return self._flush(s)

    # ------------------------------------------------------------------ verification
    def _begin_otp(self, s: Session, purpose: str, resume: dict | None) -> None:
        res = self.otp.issue(s.call_id, s.cif, purpose)
        self.audit.append("otp_issued", {"purpose": purpose, "result": res.status}, call_id=s.call_id)
        if res.status == "limited":
            self._say(s, T.render("otp_limit", s.lang), "gate", kind="handover")
            self._handover(s, "accounts", "The one-time-code limit was reached for this customer.")
            return
        s.state = "otp"
        s.otp_buffer = ""
        s.otp_purpose = purpose
        s.otp_resume = resume
        s.otp_nonmatch = 0
        self._screen(s, "otp_requested", purpose=purpose)
        self._say(s, T.render("otp_sent", s.lang, purpose=T.PURPOSE[purpose][T.norm_lang(s.lang)]), "gate", kind="otp")

    def _otp_text(self, s: Session, text: str) -> list:
        digits = digit_utterance(text)
        if digits is None:
            if confirm.check(text) == "no":
                s.state, s.otp_buffer, s.otp_resume = "idle", "", None
                self.audit.append("otp_cancelled", {}, call_id=s.call_id)
                self._say(s, T.render("otp_cancelled", s.lang), "gate", kind="refusal")
            else:
                s.otp_nonmatch += 1
                self._say(s, T.render("otp_reprompt", s.lang), "gate", kind="otp")
            return self._flush(s)
        s.otp_buffer += digits
        if len(s.otp_buffer) < 6:
            self._say(s, T.render("otp_partial", s.lang, n=len(s.otp_buffer)), "gate", kind="otp")
            return self._flush(s)
        return self._otp_attempt(s)

    def _otp_attempt(self, s: Session) -> list:
        code, s.otp_buffer = s.otp_buffer[:6], ""
        res = self.otp.verify(s.call_id, code)
        self.audit.append("otp_result", {"status": res.status, "tries_left": res.tries_left}, call_id=s.call_id)
        self._screen(s, "otp_result", status=res.status)
        if res.status == "ok":
            s.auth_level = max(s.auth_level, LEVEL[res.purpose or "read"])
            s.verified_at = self._now()
            s.state = "idle"
            self._say(s, T.render("otp_ok", s.lang), "gate", kind="otp")
            return self._resume(s)
        if res.status == "wrong":
            self._say(s, T.render("otp_wrong", s.lang, left=res.tries_left), "gate", kind="otp")
        elif res.status == "locked":
            self._say(s, T.render("otp_locked", s.lang), "gate", kind="handover")
            self._handover(s, "accounts", "Three wrong verification codes. Treat the caller as unverified.")
        elif res.status == "expired":
            purpose = res.purpose or "read"
            r2 = self.otp.issue(s.call_id, s.cif, purpose)
            self.audit.append("otp_issued", {"purpose": purpose, "result": r2.status, "resend": True}, call_id=s.call_id)
            if r2.status == "limited":
                self._say(s, T.render("otp_limit", s.lang), "gate", kind="handover")
                self._handover(s, "accounts", "The one-time-code limit was reached for this customer.")
            else:
                self._say(s, T.render("otp_resent", s.lang), "gate", kind="otp")
        else:
            self._say(s, T.render("otp_reprompt", s.lang), "gate", kind="otp")
        return self._flush(s)

    def _resume(self, s: Session) -> list:
        resume, s.otp_resume = s.otp_resume, None
        if not resume:
            return self._flush(s)
        gr = self.gate.run(s, resume["tool"], resume["args"])
        appended: list[str] = []
        allowed = Allowed()
        self._apply(s, gr, resume["tool"], resume["args"], allowed, appended)
        if s.state == "ended":
            return self._flush(s)
        if gr.final or gr.status == "need_info":
            for t in appended:
                self._say(s, t, "gate", kind="note")
            return self._flush(s)
        note = (f"The caller is now verified. Result of your earlier {resume['tool']} request: "
                f"{json.dumps(gr.model_view, ensure_ascii=False)}. Answer the caller from it.")
        return self._model_turn(s, None, gate_note=note, facts=gr.facts)

    # ------------------------------------------------------------------ confirmation
    def _begin_confirm(self, s: Session, p: Pending) -> None:
        s.pending = p
        s.state = "confirm"
        text = self.gate.render_readback(p, s.lang)
        p.readback_utt = self._say(s, text, "gate", kind="readback", chime=True)
        p.readback_done = False
        self._screen(s, "readback", pending=p.id, kind=p.kind)

    def _confirm_input(self, s: Session, verdict: str) -> list:
        p = s.pending
        if p is None:
            s.state = "idle"
            return self._flush(s)
        if verdict == "no":
            self.audit.append("confirmation", {"pending": p.id, "answer": "no"}, call_id=s.call_id)
            self._cancel_pending(s, "caller said no")
            s.state = "idle"
            self._say(s, T.render("confirm_cancelled", s.lang), "gate", kind="refusal")
            return self._flush(s)
        if not p.readback_done:
            # A "yes" counts only after the read-back has finished playing. Anything else replays it.
            self.audit.append("confirmation", {"pending": p.id, "answer": verdict, "counted": False, "why": "read-back not finished"}, call_id=s.call_id)
            text = self.gate.render_readback(p, s.lang)
            p.readback_utt = self._say(s, text, "gate", kind="readback", chime=True)
            return self._flush(s)
        if verdict == "yes":
            self.audit.append("confirmation", {"pending": p.id, "answer": "yes", "counted": True}, call_id=s.call_id)
            gr = self.gate.commit(s)
            s.state = "idle"
            s.account_handles, s.card_handles = [], []  # card states changed; read them fresh next time
            if gr.status != "unknown":
                s.pending = None
            self._apply(s, gr, "commit", {}, Allowed(), [])
            return self._flush(s)
        p.unclear += 1
        if p.unclear == 1:
            self._say(s, T.render("confirm_unclear", s.lang), "gate", kind="prompt")
        elif p.unclear == 2:
            self._say(s, T.render("confirm_press1", s.lang), "gate", kind="prompt")
        else:
            self.audit.append("confirmation", {"pending": p.id, "answer": "unclear", "counted": False}, call_id=s.call_id)
            self._cancel_pending(s, "no clear answer")
            s.state = "idle"
            self._say(s, T.render("confirm_cancelled", s.lang), "gate", kind="refusal")
        p.deadline = None
        return self._flush(s)

    # ------------------------------------------------------------------ the model turn
    @staticmethod
    def _append_user(s: Session, blocks: list[dict]) -> None:
        if s.messages and s.messages[-1]["role"] == "user":
            s.messages[-1]["content"].extend(blocks)
        else:
            s.messages.append({"role": "user", "content": list(blocks)})

    def _system(self, s: Session) -> str:
        if s.auth_level:
            verified = f"verified by an SMS code for {'card changes' if s.auth_level >= 3 else 'account details'}; first name {s.first_name}"
        else:
            verified = "not verified yet; the system will verify them when a tool needs it"
        return SYSTEM.format(name=T.AGENT_NAME, lang=T.norm_lang(s.lang), verified=verified, handles=self.gate.describe_handles(s))

    def _model_turn(self, s: Session, user_text: str | None, gate_note: str | None = None, facts: Allowed | None = None) -> list:
        blocks: list[dict] = []
        if user_text is not None:
            safe = html.escape(user_text, quote=False)
            blocks.append({"type": "text", "text": f'<caller_said language="{T.norm_lang(s.lang)}">{safe}</caller_said>'})
        if gate_note:
            blocks.append({"type": "text", "text": f"<gate_note>{gate_note}</gate_note>"})
        self._append_user(s, blocks)
        allowed = facts or Allowed()
        appended: list[str] = []
        spoke = 0
        replaced = False
        first_tool: str | None = None
        counter_at_start = s.utt_counter
        for _ in range(self.cfg.max_steps):
            if not self.model_enabled:
                return self._model_down(s)
            text_buf = ""
            spoken_text: list[str] = []
            tool_uses: list[ToolUse] = []
            try:
                for ev in self.model.stream(self._system(s), s.messages, TOOLS, self.cfg.max_tokens):
                    if isinstance(ev, TextDelta):
                        text_buf += ev.text
                        sentences, text_buf = guard.split_sentences(text_buf)
                        for sent in sentences:
                            ok = self._say_model(s, sent, allowed, replaced)
                            spoke += 1 if ok is not None else 0
                            replaced = replaced or ok is False
                            if ok:
                                spoken_text.append(sent)
                    elif isinstance(ev, ToolUse):
                        tool_uses.append(ev)
            except ModelUnavailable as e:
                self.audit.append("model_error", {"error": str(e)[:200]}, call_id=s.call_id)
                return self._model_down(s)
            tail = text_buf.strip()
            if tail:
                ok = self._say_model(s, tail, allowed, replaced)
                spoke += 1 if ok is not None else 0
                replaced = replaced or ok is False
                if ok:
                    spoken_text.append(tail)
            content: list[dict] = [{"type": "text", "text": " ".join(spoken_text)}] if spoken_text else []
            if not tool_uses:
                if content:
                    s.messages.append({"role": "assistant", "content": content})
                break
            content += [{"type": "tool_use", "id": tu.id, "name": tu.name, "input": tu.input} for tu in tool_uses]
            s.messages.append({"role": "assistant", "content": content})
            results: list[dict] = []
            final = False
            for tu in tool_uses:
                if first_tool is None:
                    first_tool = tu.name
                    self.store.db.execute("UPDATE turns SET intent=?, entities=? WHERE id=(SELECT MAX(id) FROM turns WHERE call_id=? AND role='caller')",
                                          (tu.name, json.dumps(tu.input, ensure_ascii=False), s.call_id))
                    self.store.db.commit()
                if s.state != "idle":
                    results.append({"type": "tool_result", "tool_use_id": tu.id, "content": json.dumps({"status": "skipped"})})
                    continue
                gr = self.gate.run(s, tu.name, tu.input)
                self._apply(s, gr, tu.name, tu.input, allowed, appended)
                results.append({"type": "tool_result", "tool_use_id": tu.id, "content": json.dumps(gr.model_view, ensure_ascii=False)})
                final = final or gr.final
            s.messages.append({"role": "user", "content": results})
            if final or s.state != "idle":
                break
        if s.state != "ended":
            for t in appended:
                self._say(s, t, "gate", kind="note")
                spoke += 1
            if s.utt_counter == counter_at_start and s.state == "idle":
                self._say(s, T.render("guard_replacement", s.lang), "gate", kind="refusal")
        return self._flush(s)

    def _say_model(self, s: Session, sentence: str, allowed: Allowed, replaced: bool) -> bool | None:
        """Speak a model sentence if the guard allows it. True: spoken. False: dropped and replaced. None: dropped silently."""
        res = guard.check(sentence, allowed)
        masked = mask_digit_runs(sentence, 6)
        if res.ok:
            self._say(s, sentence, "model")
            return True
        s.guard_drops += 1
        self.store.bump(f"guard_drop_{res.rule}")
        self.audit.append("guard_drop", {"rule": res.rule, "detail": res.detail, "sentence": masked}, call_id=s.call_id)
        self._screen(s, "guard_drop", rule=res.rule, sentence=masked)
        if replaced:
            return None
        self._say(s, T.render("guard_replacement", s.lang), "gate", kind="refusal")
        return False

    def _apply(self, s: Session, gr: GateResult, tool: str, args: dict, allowed: Allowed, appended: list[str]) -> None:
        self._screen(s, "gate", tool=tool, status=gr.status)
        for text, kind in gr.speak:
            self._say(s, text, "gate", kind=kind)
        appended.extend(gr.append)
        if gr.facts is not None:
            allowed.numbers |= gr.facts.numbers
            allowed.text += gr.facts.text
        if gr.needs_otp:
            self._begin_otp(s, gr.needs_otp, {"tool": tool, "args": args})
        elif gr.pending is not None:
            self._begin_confirm(s, gr.pending)
        elif gr.handover is not None:
            self._handover(s, *gr.handover)
