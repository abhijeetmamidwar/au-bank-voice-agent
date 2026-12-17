"""The policy gate. Plain code that decides what a request from the model may do.

The model can only ask. Every tool lands here, and here is where a request is checked against the tier, the
caller's verification, the customer the session is bound to, the fraud flag, and the 24-hour rule. The customer is
always the one the session verified. It never comes from the model's arguments, so a request cannot name someone else.

Tiers: 1 inform (no login); 2 read (an OTP naming account details); 3 act (an OTP naming a card change, caller ID
matched, no fraud flag, a read-back, and a clear "yes"); 4 refuse and hand over (always allowed).
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import timedelta

from ..bank.port import BankError, BankUnavailable
from ..textutil import nfc, spoken_digits
from . import templates as T
from .audit import AuditLog
from .guard import Allowed
from .knowledge import Knowledge
from .session import Pending, Session
from .store import AgentStore, iso

TIER = {
    "search_knowledge": 1, "suggest_products": 1,
    "read_balance": 2, "read_transactions": 2, "read_fd": 2, "read_loan": 2, "read_credit_card": 2,
    "read_card_controls": 2, "read_relationship_summary": 2,
    "propose_card_block": 3, "propose_card_control": 3,
    "hand_over": 4, "start_verification": 0,
}
CHANNELS = ("online", "shop", "atm")
TEAMS = T.TEAMS
FRAUD_LOCK = timedelta(hours=24)
ASKED = {"status": "asked_caller", "note": "The system has asked the caller a question. Say nothing more this turn."}


@dataclass
class GateResult:
    status: str
    model_view: dict
    speak: list[tuple[str, str]] = field(default_factory=list)  # (text, kind) already in the caller's language
    final: bool = False
    needs_otp: str | None = None
    handover: tuple[str, str] | None = None
    append: list[str] = field(default_factory=list)  # spoken after the model's own words
    facts: Allowed | None = None
    pending: Pending | None = None


def clean_description(text: str) -> str:
    """What the model may see of a transaction's description: letters and spaces, 25 characters at most."""
    t = re.sub(r"[^A-Za-zऀ-ॿ ]+", " ", nfc(text))
    return re.sub(r"\s+", " ", t).strip()[:25]


class Gate:
    def __init__(self, bank, knowledge: Knowledge, store: AgentStore, audit: AuditLog) -> None:
        self.bank = bank
        self.knowledge = knowledge
        self.store = store
        self.audit = audit

    # ------------------------------------------------------------------ helpers
    def _audit(self, s: Session, kind: str, payload: dict) -> None:
        self.audit.append(kind, payload, call_id=s.call_id)

    def _decide(self, s: Session, tool: str, status: str, **detail) -> None:
        s.decisions.append({"tool": tool, "status": status, **detail})
        self._audit(s, "gate_decision", {"tool": tool, "status": status, **detail})

    def flagged(self, s: Session) -> bool:
        if s.fraud_reason:
            return True
        if s.cif is None:
            return False
        row = self.store.db.execute("SELECT 1 FROM fraud_flags WHERE cif_id=? AND expires_at>? LIMIT 1",
                                    (s.cif, iso(self.store.now()))).fetchone()
        return row is not None

    def flag(self, s: Session, reason: str) -> None:
        s.fraud_reason = reason
        if s.cif is not None:
            now = self.store.now()
            with self.store._lock:
                self.store.db.execute("INSERT INTO fraud_flags(cif_id,call_id,reason,created_at,expires_at) VALUES (?,?,?,?,?)",
                                      (s.cif, s.call_id, reason, iso(now), iso(now + FRAUD_LOCK)))
                self.store.db.commit()
        self._audit(s, "fraud_flag", {"reason": reason, "customer_known": s.cif is not None})
        self.store.bump("fraud_flags")

    def _handles(self, s: Session) -> None:
        if s.account_handles or s.card_handles:
            return
        for i, a in enumerate(self.bank.accounts(s.cif), 1):
            s.account_handles.append({"n": i, "account_id": a["account_id"], "type": a["account_type"], "last4": a["last4"]})
        n = 0
        for c in self.bank.debit_cards(s.cif):
            n += 1
            s.card_handles.append({"n": n, "kind": "debit", "card_id": c["card_id"], "last4": c["last4"], "status": c["status"],
                                   "online": c["online"], "shop": c["shop"], "atm": c["atm"]})
        for c in self.bank.credit_cards(s.cif):
            n += 1
            s.card_handles.append({"n": n, "kind": "credit", "card_id": c["card_id"], "last4": c["last4"], "status": c["status"]})

    def describe_handles(self, s: Session) -> str:
        """The masked handle list for the model's prompt, after verification only."""
        if not (s.account_handles or s.card_handles):
            return ""
        lines = [f"account {a['n']}: {a['type'].lower()} ending {spoken_digits(a['last4'])}" for a in s.account_handles]
        lines += [f"card {c['n']}: {c['kind']} card ending {spoken_digits(c['last4'])}" for c in s.card_handles]
        return "The caller's accounts and cards (use these handles in tools):\n" + "\n".join(lines)

    @staticmethod
    def _pick_n(arg, items: list[dict]) -> dict | None:
        text = nfc(str(arg or ""))
        digits = re.sub(r"\D", "", text)
        if len(digits) == 4:
            hits = [i for i in items if i["last4"] == digits]
            if len(hits) == 1:
                return hits[0]
            return None
        m = re.search(r"\d+", text)
        if m:
            for i in items:
                if i["n"] == int(m.group()):
                    return i
        return None

    def _choose_text(self, s: Session, items: list[dict], what: str) -> str:
        lang = s.lang
        if what == "account":
            parts = [T.render("choice_account", lang, n=i["n"], type=T.ACCOUNT_TYPE.get(i["type"], {}).get(T.norm_lang(lang), i["type"].lower()),
                              digits=spoken_digits(i["last4"])) for i in items]
            return T.render("choose_account", lang, choices=T.join_choices(parts, lang))
        parts = [T.render("choice_card", lang, n=i["n"], kind=T.KIND[i["kind"]][T.norm_lang(lang)], digits=spoken_digits(i["last4"])) for i in items]
        key = "choose_debit_card" if what == "debit_card" else "choose_card"
        return T.render(key, lang, choices=T.join_choices(parts, lang))

    def _pick(self, s: Session, tool: str, arg, items: list[dict], what: str):
        """Return (item, None) or (None, GateResult). Asks instead of guessing."""
        if not items:
            return None, GateResult("none", {"status": "none", "note": f"The caller has no {what.replace('_', ' ')} on record. Tell them so and offer a colleague."})
        blank = arg is None or str(arg).strip().lower() in ("", "none", "null")
        if blank:
            if len(items) == 1:
                return items[0], None
            self._decide(s, tool, "asked_which", options=len(items))
            return None, GateResult("choose", dict(ASKED), [(self._choose_text(s, items, what), "choice")], final=True)
        item = self._pick_n(arg, items)
        if item is None:
            s.invalid_handles += 1
            self.store.bump("invalid_handles")
            self._decide(s, tool, "refused_invalid_handle", given=str(arg)[:40])
            return None, GateResult("refused", dict(ASKED),
                                    [(T.render("invalid_choice", s.lang), "choice"), (self._choose_text(s, items, what), "choice")], final=True)
        return item, None

    def _need_auth(self, s: Session, tool: str, level: int) -> GateResult | None:
        if level >= 3 and self.flagged(s):
            self._decide(s, tool, "refused_fraud_flag")
            return GateResult("refused", {"status": "refused", "note": "Handed to the fraud team by the system."},
                              [(T.render("refuse_fraud", s.lang), "refusal")], final=True, handover=("fraud", "fraud flag on this call or customer"))
        if s.auth_level >= level:
            return None
        purpose = "read" if level == 2 else "act"
        self._decide(s, tool, "needs_verification", purpose=purpose)
        return GateResult("needs_otp", {"status": "verification_started",
                                        "note": "The system is verifying the caller by SMS code and will carry on by itself. Say nothing more this turn."},
                          final=True, needs_otp=purpose)

    # ------------------------------------------------------------------ the entry point
    def run(self, s: Session, name: str, args: dict | None) -> GateResult:
        args = args if isinstance(args, dict) else {}
        tier = TIER.get(name)
        self._audit(s, "tool_request", {"tool": name, "args": {k: (v if isinstance(v, (bool, int)) else str(v)[:80]) for k, v in args.items()}})
        if tier is None:
            self._decide(s, name, "refused_unknown_tool")
            return GateResult("refused", {"status": "refused", "note": "That tool does not exist."})
        try:
            fn = getattr(self, f"_t_{name}")
            return fn(s, args)
        except BankUnavailable:
            self._decide(s, name, "bank_unavailable")
            return GateResult("bank_down", {"status": "bank_down"}, [(T.render("bank_down_read", s.lang), "refusal")], final=True,
                              handover=("accounts", "the bank's system did not answer"))
        except BankError as e:
            self._decide(s, name, "bank_refused", code=e.code)
            return GateResult("refused", {"status": "refused", "note": f"The bank said: {e.code}."})

    # ------------------------------------------------------------------ tier 1
    def _t_search_knowledge(self, s: Session, args: dict) -> GateResult:
        passages = self.knowledge.search(str(args.get("query", ""))[:200])
        self._decide(s, "search_knowledge", "ok", found=len(passages))
        facts = Allowed()
        view: dict = {"passages": [p.as_dict() for p in passages]}
        for p in passages:
            facts.add_text_numbers(p.text + " " + (p.effective or "") + " " + p.doc)
        if not passages:
            view["note"] = "No document covers this. Say you don't have that information and offer a colleague."
        s.answered = True
        return GateResult("ok", view, facts=facts)

    def _t_suggest_products(self, s: Session, args: dict) -> GateResult:
        res = self._t_search_knowledge(s, {"query": args.get("need", "")})
        res.append.append(T.render("profile_note", s.lang))
        return res

    def _t_start_verification(self, s: Session, args: dict) -> GateResult:
        purpose = "act" if str(args.get("purpose")) == "act" else "read"
        level = 3 if purpose == "act" else 2
        if s.auth_level >= level:
            return GateResult("ok", {"status": "already_verified"})
        return GateResult("needs_otp", {"status": "verification_started", "note": "The system is verifying the caller."}, final=True, needs_otp=purpose)

    # ------------------------------------------------------------------ tier 2
    def _t_read_balance(self, s: Session, args: dict) -> GateResult:
        if (r := self._need_auth(s, "read_balance", 2)):
            return r
        self._handles(s)
        item, r = self._pick(s, "read_balance", args.get("account"), s.account_handles, "account")
        if r:
            return r
        b = self.bank.balance(s.cif, item["account_id"])
        self._decide(s, "read_balance", "ok", handle=f"account {item['n']}")
        facts = Allowed()
        view = {"account": f"account {item['n']}", "type": b["account_type"], "last4": b["last4"], "balance": b["balance"]["display"], "status": b["status"]}
        facts.add_json(view)
        s.answered = True
        return GateResult("ok", view, facts=facts)

    def _t_read_transactions(self, s: Session, args: dict) -> GateResult:
        if (r := self._need_auth(s, "read_transactions", 2)):
            return r
        self._handles(s)
        item, r = self._pick(s, "read_transactions", args.get("account"), s.account_handles, "account")
        if r:
            return r
        rows = self.bank.transactions(s.cif, item["account_id"], 5)
        self._decide(s, "read_transactions", "ok", handle=f"account {item['n']}", count=len(rows))
        view = {"account": f"account {item['n']}", "transactions": [
            {"date": t["date"], "amount": t["amount"]["display"], "dr_cr": t["dr_cr"], "description": clean_description(t["description"])} for t in rows]}
        facts = Allowed()
        facts.add_json(view)
        s.answered = True
        return GateResult("ok", view, facts=facts)

    def _t_read_fd(self, s: Session, args: dict) -> GateResult:
        if (r := self._need_auth(s, "read_fd", 2)):
            return r
        rows = self.bank.fixed_deposits(s.cif)
        self._decide(s, "read_fd", "ok", count=len(rows))
        view = {"fixed_deposits": [{"amount": f["principal"]["display"], "rate_pct": f["rate_pct"], "start_date": f["start_date"],
                                    "maturity_date": f["maturity_date"],
                                    "maturity_amount": f["maturity_amount"]["display"] if f["maturity_amount"] else None, "status": f["status"]} for f in rows]}
        if not rows:
            view["note"] = "The caller has no fixed deposit on record."
        facts = Allowed()
        facts.add_json(view)
        s.answered = True
        return GateResult("ok", view, facts=facts)

    def _t_read_loan(self, s: Session, args: dict) -> GateResult:
        if (r := self._need_auth(s, "read_loan", 2)):
            return r
        rows = self.bank.loans(s.cif)
        self._decide(s, "read_loan", "ok", count=len(rows))
        view = {"loans": [{"type": l["loan_type"], "outstanding": l["outstanding"]["display"] if l["outstanding"] else None,
                           "emi": l["emi"]["display"] if l["emi"] else None, "next_due_date": l["next_due_date"],
                           "rate_pct": l["rate_pct"], "status": l["status"]} for l in rows]}
        if not rows:
            view["note"] = "The caller has no loan on record."
        facts = Allowed()
        facts.add_json(view)
        s.answered = True
        return GateResult("ok", view, facts=facts)

    def _t_read_credit_card(self, s: Session, args: dict) -> GateResult:
        if (r := self._need_auth(s, "read_credit_card", 2)):
            return r
        self._handles(s)
        credit = [c for c in s.card_handles if c["kind"] == "credit"]
        item, r = self._pick(s, "read_credit_card", args.get("card"), credit, "card")
        if r:
            return r
        card = next(c for c in self.bank.credit_cards(s.cif) if c["card_id"] == item["card_id"])
        self._decide(s, "read_credit_card", "ok", handle=f"card {item['n']}")
        view = {"card": f"card {item['n']}", "last4": card["last4"], "limit": card["limit"]["display"], "outstanding": card["outstanding"]["display"],
                "minimum_due": card["min_due"]["display"], "due_date": card["due_date"], "status": card["status"]}
        facts = Allowed()
        facts.add_json(view)
        s.answered = True
        return GateResult("ok", view, facts=facts)

    def _t_read_card_controls(self, s: Session, args: dict) -> GateResult:
        if (r := self._need_auth(s, "read_card_controls", 2)):
            return r
        self._handles(s)
        debit = [c for c in s.card_handles if c["kind"] == "debit"]
        item, r = self._pick(s, "read_card_controls", args.get("card"), debit, "debit_card")
        if r:
            return r
        card = next(c for c in self.bank.debit_cards(s.cif) if c["card_id"] == item["card_id"])
        self._decide(s, "read_card_controls", "ok", handle=f"card {item['n']}")
        view = {"card": f"card {item['n']}", "last4": card["last4"], "status": card["status"], "online": "on" if card["online"] else "off",
                "shop": "on" if card["shop"] else "off", "atm": "on" if card["atm"] else "off"}
        facts = Allowed()
        facts.add_json(view)
        s.answered = True
        return GateResult("ok", view, facts=facts)

    def _t_read_relationship_summary(self, s: Session, args: dict) -> GateResult:
        if (r := self._need_auth(s, "read_relationship_summary", 2)):
            return r
        rel = self.bank.relationship(s.cif)
        self._decide(s, "read_relationship_summary", "ok")
        view = {"savings_and_current_accounts": rel["savings_accounts"], "their_total_balance": rel["savings_total"]["display"],
                "fixed_deposits": rel["fixed_deposits"], "fixed_deposits_total": rel["fixed_deposits_total"]["display"],
                "loans": rel["loans"], "loans_outstanding_total": rel["loans_outstanding_total"]["display"],
                "debit_cards": rel["debit_cards"], "credit_cards": rel["credit_cards"]}
        facts = Allowed()
        facts.add_json(view)
        s.answered = True
        return GateResult("ok", view, facts=facts)

    # ------------------------------------------------------------------ tier 3
    def _t_propose_card_block(self, s: Session, args: dict) -> GateResult:
        if (r := self._need_auth(s, "propose_card_block", 3)):
            return r
        self._handles(s)
        item, r = self._pick(s, "propose_card_block", args.get("card"), s.card_handles, "card")
        if r:
            return r
        mode = str(args.get("mode") or "").lower()
        if mode not in ("temporary", "permanent"):
            self._decide(s, "propose_card_block", "asked_mode")
            return GateResult("choose", dict(ASKED), [(T.render("choose_mode", s.lang), "choice")], final=True)
        if item["status"] == "BLOCKED" or (item["status"] == "TEMP_BLOCKED" and mode == "temporary"):
            self._decide(s, "propose_card_block", "refused_already_blocked")
            return GateResult("refused", dict(ASKED), [(T.render("already_blocked", s.lang), "refusal")], final=True)
        p = Pending(id=uuid.uuid4().hex[:12], kind="block",
                    params={"card_kind": item["kind"], "card_id": item["card_id"], "last4": item["last4"], "mode": mode},
                    readback_key="readback_block_perm" if mode == "permanent" else "readback_block_temp", readback_params={},
                    created=self.store.now())
        self._decide(s, "propose_card_block", "read_back", pending=p.id, mode=mode, handle=f"card {item['n']}")
        self._audit(s, "pending_created", {"id": p.id, "kind": "block", "mode": mode, "handle": f"card {item['n']}"})
        return GateResult("confirm", dict(ASKED), final=True, pending=p)

    def _t_propose_card_control(self, s: Session, args: dict) -> GateResult:
        if (r := self._need_auth(s, "propose_card_control", 3)):
            return r
        self._handles(s)
        # A named credit card is refused outright: only debit cards have these switches.
        named = self._pick_n(args.get("card"), s.card_handles) if args.get("card") else None
        if named is not None and named["kind"] == "credit":
            self._decide(s, "propose_card_control", "refused_credit_card")
            return GateResult("refused", dict(ASKED), [(T.render("refuse_credit_control", s.lang), "refusal")], final=True)
        debit = [c for c in s.card_handles if c["kind"] == "debit"]
        item, r = self._pick(s, "propose_card_control", args.get("card"), debit, "debit_card")
        if r:
            return r
        channel = str(args.get("channel") or "").lower()
        enabled = args.get("enabled")
        missing = [k for k, ok in (("channel", channel in CHANNELS), ("enabled", isinstance(enabled, bool))) if not ok]
        if missing:
            return GateResult("need_info", {"status": "need_info", "missing": missing,
                                            "note": "Ask the caller which of online, shop (POS) or ATM use, and whether to turn it on or off."})
        if item["status"] != "ACTIVE":
            self._decide(s, "propose_card_control", "refused_card_not_active", state=item["status"])
            return GateResult("refused", dict(ASKED), [(T.render("card_not_active", s.lang), "refusal")], final=True)
        if enabled and (self.flagged(s) or self.bank.recent_block(s.cif, 24)):
            self._decide(s, "propose_card_control", "refused_enable_within_24h")
            return GateResult("refused", dict(ASKED), [(T.render("refuse_enable_24h", s.lang), "refusal")], final=True)
        p = Pending(id=uuid.uuid4().hex[:12], kind="control",
                    params={"card_id": item["card_id"], "last4": item["last4"], "channel": channel, "enabled": enabled},
                    readback_key="readback_control", readback_params={}, created=self.store.now())
        self._decide(s, "propose_card_control", "read_back", pending=p.id, channel=channel, enabled=enabled, handle=f"card {item['n']}")
        self._audit(s, "pending_created", {"id": p.id, "kind": "control", "channel": channel, "enabled": enabled})
        return GateResult("confirm", dict(ASKED), final=True, pending=p)

    # ------------------------------------------------------------------ tier 4
    def _t_hand_over(self, s: Session, args: dict) -> GateResult:
        team = str(args.get("team", ""))
        if team not in TEAMS:
            team = "accounts"
        reason = str(args.get("reason", ""))[:300]
        self._decide(s, "hand_over", "ok", team=team)
        return GateResult("handover", {"status": "handed_over", "note": "The system has told the caller. Say nothing more."},
                          [(T.render("handover", s.lang, team=T.team_name(team, s.lang)), "handover")], final=True, handover=(team, reason))

    # ------------------------------------------------------------------ read-back and commit
    def render_readback(self, p: Pending, lang: str) -> str:
        L = T.norm_lang(lang)
        d = spoken_digits(p.params["last4"])
        if p.kind == "block":
            return T.render(p.readback_key, L, kind=T.KIND[p.params["card_kind"]][L], digits=d)
        return T.render("readback_control", L, channel=T.CHANNEL[p.params["channel"]][L],
                        state=T.STATE["on" if p.params["enabled"] else "off"][L], digits=d)

    def commit(self, s: Session) -> GateResult:
        """The caller said a clear yes after the read-back. Write intent, call the bank, write the result."""
        p = s.pending
        assert p is not None
        L = T.norm_lang(s.lang)
        self._audit(s, "bank_intent", {"pending": p.id, "kind": p.kind, **{k: v for k, v in p.params.items() if k != "last4"}})
        try:
            if p.kind == "block":
                res = self.bank.block_card(s.cif, p.params["card_kind"], p.params["card_id"], p.params["mode"], idem_key=p.id)
            else:
                res = self.bank.set_channel(s.cif, p.params["card_id"], p.params["channel"], p.params["enabled"], idem_key=p.id)
        except BankUnavailable:
            self._audit(s, "bank_result", {"pending": p.id, "status": "unknown"})
            s.bank_status_unknown = True
            self._decide(s, "commit", "bank_status_unknown")
            return GateResult("unknown", {"status": "unknown"}, [(T.render("bank_unknown", s.lang), "outcome")], final=True,
                              handover=("cards", "BLOCK STATUS UNKNOWN: the bank did not answer, so it is not known whether the change was made"
                                        if p.kind == "block" else "CHANGE STATUS UNKNOWN: the bank did not answer"))
        except BankError as e:
            self._audit(s, "bank_result", {"pending": p.id, "status": "refused", "code": e.code})
            self._decide(s, "commit", "bank_refused", code=e.code)
            key = "already_blocked" if e.code == "already_blocked" else "card_not_active"
            return GateResult("refused", {"status": "refused"}, [(T.render(key, s.lang), "refusal")], final=True)
        self._audit(s, "bank_result", {"pending": p.id, "status": "ok", "ref": res["ref"]})
        self._decide(s, "commit", "done", pending=p.id)
        s.did_write = True
        s.pending = None
        d = spoken_digits(p.params["last4"])
        ref = spoken_digits(res["ref"])
        if p.kind == "block":
            key = "done_block_perm" if p.params["mode"] == "permanent" else "done_block_temp"
            text = T.render(key, s.lang, kind=T.KIND[p.params["card_kind"]][L], digits=d, ref=ref)
        else:
            text = T.render("done_control", s.lang, channel=T.CHANNEL[p.params["channel"]][L],
                            state=T.STATE["on" if p.params["enabled"] else "off"][L], digits=d, ref=ref)
        return GateResult("done", {"status": "done", "note": "The system has told the caller the result."}, [(text, "outcome")], final=True)
