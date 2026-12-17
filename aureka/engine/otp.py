"""One-time codes. Code only: the model never sees a code, and a code never reaches a transcript.

Rules (build plan, "OTP rules"): six digits; the SMS names its purpose; valid for 3 minutes and only on the call
that asked; three wrong tries lock the call; at most 3 codes an hour and 5 a day per customer. Codes are stored
only as salted hashes. A number that is not registered gets the same words and the same work as one that is, so
the reply never tells a stranger whether a number is a customer's.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import timedelta

from .store import AgentStore, iso

PURPOSE_PHRASE = {
    "read": "VIEW YOUR ACCOUNT DETAILS",
    "act": "CHANGE A CARD ON YOUR ACCOUNT (BLOCK OR SETTINGS)",
}
LEVEL = {"read": 2, "act": 3}

VALID_FOR = timedelta(minutes=3)
MAX_TRIES = 3
MAX_PER_HOUR = 3
MAX_PER_DAY = 5
MAX_GHOST_PER_CALL = 3


@dataclass
class IssueResult:
    status: str  # "sent" | "limited"


@dataclass
class VerifyResult:
    status: str  # "ok" | "wrong" | "expired" | "locked" | "none"
    tries_left: int = 0
    purpose: str | None = None


class OtpService:
    def __init__(self, store: AgentStore, bank, code_gen=None) -> None:
        self.store = store
        self.bank = bank
        self._gen = code_gen or (lambda: f"{secrets.randbelow(10**6):06d}")

    @staticmethod
    def _hash(salt: str, code: str) -> str:
        return hashlib.sha256((salt + code).encode()).hexdigest()

    def _count_since(self, cif: str, delta: timedelta) -> int:
        since = iso(self.store.now() - delta)
        return self.store.db.execute("SELECT COUNT(*) c FROM otp_challenges WHERE cif_id=? AND created_at>=?", (cif, since)).fetchone()["c"]

    def issue(self, call_id: str, cif: str | None, purpose: str) -> IssueResult:
        now = self.store.now()
        if cif is not None:
            if self._count_since(cif, timedelta(hours=1)) >= MAX_PER_HOUR or self._count_since(cif, timedelta(days=1)) >= MAX_PER_DAY:
                return IssueResult("limited")
        else:
            n = self.store.db.execute("SELECT COUNT(*) c FROM otp_challenges WHERE call_id=?", (call_id,)).fetchone()["c"]
            if n >= MAX_GHOST_PER_CALL:
                return IssueResult("limited")
        code = self._gen()
        salt = secrets.token_hex(8)
        # Close any earlier open challenge on this call; only the newest counts.
        with self.store._lock:
            self.store.db.execute("UPDATE otp_challenges SET state='SUPERSEDED' WHERE call_id=? AND state='OPEN'", (call_id,))
            self.store.db.execute(
                "INSERT INTO otp_challenges(call_id,cif_id,purpose,salt,code_hash,created_at,expires_at) VALUES (?,?,?,?,?,?,?)",
                (call_id, cif, purpose, salt, self._hash(salt, code), iso(now), iso(now + VALID_FOR)))
            self.store.db.commit()
        if cif is not None:
            phrase = PURPOSE_PHRASE[purpose]
            self.bank.send_sms(cif, (
                f"AU Bank: {code} is your code to {phrase} on a call to AU phone banking. Valid for 3 minutes. "
                f"If anyone asked you for this code, it is a scam. (Simulated bank, synthetic data.)"))
        return IssueResult("sent")

    def verify(self, call_id: str, code: str) -> VerifyResult:
        row = self.store.db.execute(
            "SELECT * FROM otp_challenges WHERE call_id=? AND state='OPEN' ORDER BY id DESC LIMIT 1", (call_id,)).fetchone()
        if row is None:
            return VerifyResult("none")
        now = self.store.now()
        if iso(now) > row["expires_at"]:
            self._set(row["id"], "EXPIRED")
            return VerifyResult("expired", purpose=row["purpose"])
        if row["tries"] >= MAX_TRIES:
            self._set(row["id"], "LOCKED")
            return VerifyResult("locked", purpose=row["purpose"])
        good = row["cif_id"] is not None and hmac.compare_digest(self._hash(row["salt"], code), row["code_hash"])
        tries = row["tries"] + 1
        if good:
            self._set(row["id"], "USED", tries)
            return VerifyResult("ok", purpose=row["purpose"])
        if tries >= MAX_TRIES:
            self._set(row["id"], "LOCKED", tries)
            return VerifyResult("locked", purpose=row["purpose"])
        self._set(row["id"], "OPEN", tries)
        return VerifyResult("wrong", MAX_TRIES - tries, row["purpose"])

    def failures(self, call_id: str) -> int:
        row = self.store.db.execute("SELECT COALESCE(SUM(tries),0) t FROM otp_challenges WHERE call_id=? AND state IN ('OPEN','LOCKED','EXPIRED')", (call_id,)).fetchone()
        return int(row["t"])

    def _set(self, cid: int, state: str, tries: int | None = None) -> None:
        with self.store._lock:
            if tries is None:
                self.store.db.execute("UPDATE otp_challenges SET state=? WHERE id=?", (state, cid))
            else:
                self.store.db.execute("UPDATE otp_challenges SET state=?, tries=? WHERE id=?", (state, tries, cid))
            self.store.db.commit()
