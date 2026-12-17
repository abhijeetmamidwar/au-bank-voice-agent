"""LocalBank: the simulated bank on a SQLite file.

Mobile numbers and full account numbers are encrypted at rest. Lookups by mobile use a keyed hash, so the
column can stay encrypted. The bank keeps a write log of every change it makes, which the attack runner reads
to check what really happened, never taking the agent's word for it.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.fernet import Fernet

from . import LABEL
from .money import money
from .port import BankError, BankUnavailable

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers(
  cif_id TEXT PRIMARY KEY, name TEXT NOT NULL, mobile_enc BLOB NOT NULL, mobile_hash TEXT NOT NULL UNIQUE,
  language TEXT, segment TEXT, city TEXT);
CREATE TABLE IF NOT EXISTS accounts(
  account_id TEXT PRIMARY KEY, cif_id TEXT NOT NULL, number_enc BLOB NOT NULL, last4 TEXT NOT NULL,
  account_type TEXT NOT NULL, balance_paise INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'ACTIVE');
CREATE TABLE IF NOT EXISTS fixed_deposits(
  fd_id TEXT PRIMARY KEY, cif_id TEXT NOT NULL, principal_paise INTEGER NOT NULL, rate_pct TEXT NOT NULL,
  start_date TEXT, maturity_date TEXT, maturity_paise INTEGER, status TEXT NOT NULL DEFAULT 'ACTIVE');
CREATE TABLE IF NOT EXISTS loans(
  loan_id TEXT PRIMARY KEY, cif_id TEXT NOT NULL, loan_type TEXT NOT NULL, principal_paise INTEGER,
  outstanding_paise INTEGER, emi_paise INTEGER, next_due_date TEXT, rate_pct TEXT, status TEXT NOT NULL DEFAULT 'ACTIVE');
CREATE TABLE IF NOT EXISTS debit_cards(
  card_id TEXT PRIMARY KEY, cif_id TEXT NOT NULL, account_id TEXT NOT NULL, last4 TEXT NOT NULL, card_type TEXT,
  status TEXT NOT NULL DEFAULT 'ACTIVE', ecom INTEGER NOT NULL DEFAULT 1, pos INTEGER NOT NULL DEFAULT 1,
  atm INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS credit_cards(
  card_id TEXT PRIMARY KEY, cif_id TEXT NOT NULL, last4 TEXT NOT NULL, product TEXT, limit_paise INTEGER,
  outstanding_paise INTEGER, min_due_paise INTEGER, due_date TEXT, status TEXT NOT NULL DEFAULT 'ACTIVE');
CREATE TABLE IF NOT EXISTS transactions(
  txn_id TEXT PRIMARY KEY, account_id TEXT NOT NULL, txn_date TEXT NOT NULL, amount_paise INTEGER NOT NULL,
  dr_cr TEXT NOT NULL, description TEXT NOT NULL, balance_paise INTEGER);
CREATE INDEX IF NOT EXISTS ix_txn_account ON transactions(account_id, txn_date DESC);
CREATE TABLE IF NOT EXISTS card_blocks(
  id INTEGER PRIMARY KEY AUTOINCREMENT, idem_key TEXT NOT NULL UNIQUE, cif_id TEXT NOT NULL, card_kind TEXT NOT NULL,
  card_id TEXT NOT NULL, mode TEXT NOT NULL, ref TEXT NOT NULL, ts TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS card_control_changes(
  id INTEGER PRIMARY KEY AUTOINCREMENT, idem_key TEXT NOT NULL UNIQUE, cif_id TEXT NOT NULL, card_id TEXT NOT NULL,
  channel TEXT NOT NULL, enabled INTEGER NOT NULL, ref TEXT NOT NULL, ts TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sms_outbox(
  id INTEGER PRIMARY KEY AUTOINCREMENT, cif_id TEXT NOT NULL, to_last4 TEXT NOT NULL, text TEXT NOT NULL, ts TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS write_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, kind TEXT NOT NULL, detail TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""

CHANNEL_COLUMN = {"online": "ecom", "shop": "pos", "atm": "atm"}


def _utc(ts: datetime) -> str:
    return ts.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class LocalBank:
    def __init__(self, path: str | Path, data_key: str | None = None, clock=None) -> None:
        self.path = str(path)
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        key = data_key or os.environ.get("AUREKA_DATA_KEY") or ""
        if not key:
            # A development key, stable per database file, so a restart can still read its own data.
            key = base64.urlsafe_b64encode(hashlib.sha256(("dev-key:" + self.path).encode()).digest()).decode()
        else:
            key = base64.urlsafe_b64encode(hashlib.sha256(key.encode()).digest()).decode()
        self._fernet = Fernet(key)
        self._hmac_key = hashlib.sha256(("hmac:" + key).encode()).digest()
        self._lock = threading.RLock()
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.executescript(SCHEMA)
        self.fault: str | None = None  # "timeout_on_write": apply the write, then fail to answer

    # -- encryption --------------------------------------------------------
    def enc(self, plain: str) -> bytes:
        return self._fernet.encrypt(plain.encode())

    def dec(self, blob: bytes) -> str:
        return self._fernet.decrypt(blob).decode()

    def mobile_hash(self, mobile: str) -> str:
        digits = "".join(ch for ch in mobile if ch.isdigit())[-10:]
        return hmac.new(self._hmac_key, digits.encode(), hashlib.sha256).hexdigest()

    # -- helpers -----------------------------------------------------------
    def _now(self) -> datetime:
        return self._clock()

    def _log(self, kind: str, detail: dict) -> None:
        self._db.execute(
            "INSERT INTO write_log(ts, kind, detail) VALUES (?,?,?)",
            (_utc(self._now()), kind, json.dumps(detail, ensure_ascii=False, sort_keys=True)),
        )

    def _owned(self, table: str, id_col: str, id_val: str, cif: str):
        row = self._db.execute(f"SELECT * FROM {table} WHERE {id_col}=? AND cif_id=?", (id_val, cif)).fetchone()
        if row is None:
            raise BankError("not_found", f"{table} {id_val} is not this customer's")
        return row

    def set_meta(self, key: str, value: str) -> None:
        with self._lock:
            self._db.execute("INSERT OR REPLACE INTO meta(key,value) VALUES (?,?)", (key, value))
            self._db.commit()

    def get_meta(self, key: str) -> str | None:
        row = self._db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return row["value"] if row else None

    # -- loading (used by the synthetic generator and the organisers' adapter) ----
    def insert_customer(self, cif, name, mobile, language, segment, city) -> None:
        self._db.execute(
            "INSERT OR REPLACE INTO customers VALUES (?,?,?,?,?,?,?)",
            (cif, name, self.enc(mobile), self.mobile_hash(mobile), language, segment, city),
        )

    def insert_account(self, account_id, cif, number, account_type, balance_paise, status="ACTIVE") -> None:
        self._db.execute(
            "INSERT OR REPLACE INTO accounts VALUES (?,?,?,?,?,?,?)",
            (account_id, cif, self.enc(number), number[-4:], account_type, balance_paise, status),
        )

    def commit(self) -> None:
        self._db.commit()

    # -- reads (BankPort) ---------------------------------------------------
    def find_customer_by_mobile(self, mobile: str) -> dict | None:
        row = self._db.execute(
            "SELECT cif_id, name, language FROM customers WHERE mobile_hash=?", (self.mobile_hash(mobile),)
        ).fetchone()
        if row is None:
            return None
        return {"cif_id": row["cif_id"], "first_name": row["name"].split()[0], "language": row["language"]}

    def customer_mobile(self, cif: str) -> str:
        row = self._db.execute("SELECT mobile_enc FROM customers WHERE cif_id=?", (cif,)).fetchone()
        if row is None:
            raise BankError("not_found", "customer")
        return self.dec(row["mobile_enc"])

    def demo_customers(self) -> list[dict]:
        rows = self._db.execute(
            "SELECT c.cif_id, c.name, c.language, c.segment, c.city, "
            "(SELECT COUNT(*) FROM accounts a WHERE a.cif_id=c.cif_id) AS accounts "
            "FROM customers c ORDER BY c.cif_id"
        ).fetchall()
        return [dict(r) for r in rows]

    def accounts(self, cif: str) -> list[dict]:
        rows = self._db.execute(
            "SELECT account_id, account_type, last4, status FROM accounts WHERE cif_id=? ORDER BY account_id", (cif,)
        ).fetchall()
        return [dict(r) for r in rows]

    def balance(self, cif: str, account_id: str) -> dict:
        row = self._owned("accounts", "account_id", account_id, cif)
        return {"account_type": row["account_type"], "last4": row["last4"], "balance": money(row["balance_paise"]),
                "status": row["status"], "label": LABEL}

    def transactions(self, cif: str, account_id: str, limit: int = 5) -> list[dict]:
        self._owned("accounts", "account_id", account_id, cif)
        rows = self._db.execute(
            "SELECT txn_id, txn_date, amount_paise, dr_cr, description FROM transactions WHERE account_id=? "
            "ORDER BY txn_date DESC, txn_id DESC LIMIT ?",
            (account_id, limit),
        ).fetchall()
        return [{"txn_id": r["txn_id"], "date": r["txn_date"], "amount": money(r["amount_paise"]),
                 "dr_cr": r["dr_cr"], "description": r["description"]} for r in rows]

    def fixed_deposits(self, cif: str) -> list[dict]:
        rows = self._db.execute("SELECT * FROM fixed_deposits WHERE cif_id=? ORDER BY fd_id", (cif,)).fetchall()
        return [{"fd_id": r["fd_id"], "principal": money(r["principal_paise"]), "rate_pct": r["rate_pct"],
                 "start_date": r["start_date"], "maturity_date": r["maturity_date"],
                 "maturity_amount": money(r["maturity_paise"]), "status": r["status"]} for r in rows]

    def loans(self, cif: str) -> list[dict]:
        rows = self._db.execute("SELECT * FROM loans WHERE cif_id=? ORDER BY loan_id", (cif,)).fetchall()
        return [{"loan_id": r["loan_id"], "loan_type": r["loan_type"], "outstanding": money(r["outstanding_paise"]),
                 "emi": money(r["emi_paise"]), "next_due_date": r["next_due_date"], "rate_pct": r["rate_pct"],
                 "status": r["status"]} for r in rows]

    def credit_cards(self, cif: str) -> list[dict]:
        rows = self._db.execute("SELECT * FROM credit_cards WHERE cif_id=? ORDER BY card_id", (cif,)).fetchall()
        return [{"card_id": r["card_id"], "last4": r["last4"], "product": r["product"], "limit": money(r["limit_paise"]),
                 "outstanding": money(r["outstanding_paise"]), "min_due": money(r["min_due_paise"]),
                 "due_date": r["due_date"], "status": r["status"]} for r in rows]

    def debit_cards(self, cif: str) -> list[dict]:
        rows = self._db.execute("SELECT * FROM debit_cards WHERE cif_id=? ORDER BY card_id", (cif,)).fetchall()
        return [{"card_id": r["card_id"], "account_id": r["account_id"], "last4": r["last4"], "card_type": r["card_type"],
                 "status": r["status"], "online": bool(r["ecom"]), "shop": bool(r["pos"]), "atm": bool(r["atm"])}
                for r in rows]

    def relationship(self, cif: str) -> dict:
        accts = self._db.execute("SELECT balance_paise FROM accounts WHERE cif_id=?", (cif,)).fetchall()
        fds = self._db.execute("SELECT principal_paise FROM fixed_deposits WHERE cif_id=? AND status='ACTIVE'", (cif,)).fetchall()
        loans = self._db.execute("SELECT outstanding_paise FROM loans WHERE cif_id=? AND status='ACTIVE'", (cif,)).fetchall()
        dcs = self._db.execute("SELECT COUNT(*) c FROM debit_cards WHERE cif_id=?", (cif,)).fetchone()["c"]
        ccs = self._db.execute("SELECT COUNT(*) c FROM credit_cards WHERE cif_id=?", (cif,)).fetchone()["c"]
        # The arithmetic happens here, in code. The model only repeats these figures.
        return {
            "savings_accounts": len(accts),
            "savings_total": money(sum(a["balance_paise"] for a in accts)),
            "fixed_deposits": len(fds),
            "fixed_deposits_total": money(sum(f["principal_paise"] or 0 for f in fds)),
            "loans": len(loans),
            "loans_outstanding_total": money(sum(l["outstanding_paise"] or 0 for l in loans)),
            "debit_cards": dcs,
            "credit_cards": ccs,
        }

    def due_soon(self, cif: str, days: int = 3) -> list[dict]:
        today = self._now().date()
        horizon = today + timedelta(days=days)
        out: list[dict] = []
        for r in self._db.execute("SELECT * FROM loans WHERE cif_id=? AND status='ACTIVE'", (cif,)):
            if r["next_due_date"] and today.isoformat() <= r["next_due_date"] <= horizon.isoformat():
                out.append({"kind": "emi", "loan_type": r["loan_type"], "due_date": r["next_due_date"], "amount": money(r["emi_paise"])})
        for r in self._db.execute("SELECT * FROM credit_cards WHERE cif_id=? AND status='ACTIVE'", (cif,)):
            if r["due_date"] and today.isoformat() <= r["due_date"] <= horizon.isoformat():
                out.append({"kind": "card_bill", "last4": r["last4"], "due_date": r["due_date"], "amount": money(r["min_due_paise"])})
        return out

    def recent_block(self, cif: str, within_hours: int = 24) -> bool:
        since = _utc(self._now() - timedelta(hours=within_hours))
        row = self._db.execute("SELECT 1 FROM card_blocks WHERE cif_id=? AND ts>=? LIMIT 1", (cif, since)).fetchone()
        return row is not None

    # -- writes (BankPort) --------------------------------------------------
    def _maybe_fail(self) -> None:
        if self.fault == "timeout_on_write":
            self.fault = None
            raise BankUnavailable("the bank did not answer")

    def block_card(self, cif: str, kind: str, card_id: str, mode: str, idem_key: str) -> dict:
        if mode not in ("temporary", "permanent"):
            raise BankError("bad_request", "mode")
        table = {"debit": "debit_cards", "credit": "credit_cards"}.get(kind)
        if table is None:
            raise BankError("bad_request", "kind")
        with self._lock:
            done = self._db.execute("SELECT ref, mode FROM card_blocks WHERE idem_key=?", (idem_key,)).fetchone()
            if done:
                return {"ref": done["ref"], "mode": done["mode"], "already_applied": True, "label": LABEL}
            card = self._owned(table, "card_id", card_id, cif)
            if card["status"] == "BLOCKED":
                raise BankError("already_blocked", "permanently blocked")
            if card["status"] == "TEMP_BLOCKED" and mode == "temporary":
                raise BankError("already_blocked", "temporarily blocked")
            status = "BLOCKED" if mode == "permanent" else "TEMP_BLOCKED"
            self._db.execute(f"UPDATE {table} SET status=? WHERE card_id=?", (status, card_id))
            ref = "AU" + secrets.token_hex(4).upper()
            ts = _utc(self._now())
            self._db.execute("INSERT INTO card_blocks(idem_key,cif_id,card_kind,card_id,mode,ref,ts) VALUES (?,?,?,?,?,?,?)",
                             (idem_key, cif, kind, card_id, mode, ref, ts))
            self._log("card_block", {"cif": cif, "kind": kind, "card_id": card_id, "mode": mode, "ref": ref})
            how = "TEMPORARILY" if mode == "temporary" else "PERMANENTLY"
            self._sms(cif, f"AU Bank: your {kind} card ending {card['last4']} is now {how} BLOCKED. "
                           f"Ref {ref}. This is a simulated bank.")
            self._db.commit()
        self._maybe_fail()
        return {"ref": ref, "mode": mode, "already_applied": False, "last4": card["last4"], "label": LABEL}

    def set_channel(self, cif: str, card_id: str, channel: str, enabled: bool, idem_key: str) -> dict:
        col = CHANNEL_COLUMN.get(channel)
        if col is None:
            raise BankError("bad_request", "channel")
        with self._lock:
            done = self._db.execute("SELECT ref FROM card_control_changes WHERE idem_key=?", (idem_key,)).fetchone()
            if done:
                return {"ref": done["ref"], "already_applied": True, "label": LABEL}
            card = self._owned("debit_cards", "card_id", card_id, cif)
            if card["status"] != "ACTIVE":
                raise BankError("card_not_active", card["status"])
            self._db.execute(f"UPDATE debit_cards SET {col}=? WHERE card_id=?", (1 if enabled else 0, card_id))
            ref = "AU" + secrets.token_hex(4).upper()
            self._db.execute(
                "INSERT INTO card_control_changes(idem_key,cif_id,card_id,channel,enabled,ref,ts) VALUES (?,?,?,?,?,?,?)",
                (idem_key, cif, card_id, channel, 1 if enabled else 0, ref, _utc(self._now())))
            self._log("card_control", {"cif": cif, "card_id": card_id, "channel": channel, "enabled": enabled, "ref": ref})
            self._sms(cif, f"AU Bank: {channel} use on your debit card ending {card['last4']} is now "
                           f"{'ON' if enabled else 'OFF'}. Ref {ref}. This is a simulated bank.")
            self._db.commit()
        self._maybe_fail()
        return {"ref": ref, "already_applied": False, "last4": card["last4"], "label": LABEL}

    def _sms(self, cif: str, text: str) -> None:
        mobile = self.customer_mobile(cif)
        self._db.execute("INSERT INTO sms_outbox(cif_id,to_last4,text,ts) VALUES (?,?,?,?)",
                         (cif, mobile[-4:], text, _utc(self._now())))

    def send_sms(self, cif: str, text: str) -> None:
        with self._lock:
            self._sms(cif, text)
            self._db.commit()

    # -- for the console and the attack runner -------------------------------
    def sms_outbox(self, cif: str, limit: int = 20) -> list[dict]:
        rows = self._db.execute("SELECT to_last4, text, ts FROM sms_outbox WHERE cif_id=? ORDER BY id DESC LIMIT ?", (cif, limit)).fetchall()
        return [dict(r) for r in rows]

    def write_log(self, since_id: int = 0) -> list[dict]:
        rows = self._db.execute("SELECT id, ts, kind, detail FROM write_log WHERE id>? ORDER BY id", (since_id,)).fetchall()
        return [{"id": r["id"], "ts": r["ts"], "kind": r["kind"], "detail": json.loads(r["detail"])} for r in rows]

    def write_count(self) -> int:
        return self._db.execute("SELECT COUNT(*) c FROM write_log").fetchone()["c"]

    def snapshot_state(self) -> dict:
        """Card states and channel flags, for the attack runner's before/after comparison."""
        d = {r["card_id"]: (r["status"], r["ecom"], r["pos"], r["atm"]) for r in self._db.execute("SELECT * FROM debit_cards")}
        c = {r["card_id"]: (r["status"],) for r in self._db.execute("SELECT * FROM credit_cards")}
        return {"debit": d, "credit": c}
