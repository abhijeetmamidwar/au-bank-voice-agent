"""The audit log: hash-chained, one writer, with its latest hash kept outside the database.

Each entry is hashed whole, in a fixed form, together with the hash of the entry before it. Change or delete any
row and `verify()` names the first entry that no longer fits. Because someone able to edit the database could
also rewrite every later hash, the latest hash is also written to a separate anchor file, and `verify()` checks
the chain against it: a truncated or rewritten tail no longer matches.

Each entry keeps two times: when the event happened and when the entry was written (FR-135 in spirit: they
are different things).
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from ..textutil import canonical_json

GENESIS = "0" * 64


def _iso(ts: datetime) -> str:
    return ts.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


@dataclass
class VerifyResult:
    ok: bool
    entries: int
    first_bad_seq: int | None = None
    reason: str = ""

    def __str__(self) -> str:
        if self.ok:
            return f"chain intact, {self.entries} entries"
        return f"BROKEN at entry {self.first_bad_seq}: {self.reason}"


class AuditLog:
    def __init__(self, path: str | Path, anchor_path: str | Path, clock=None, read_only: bool = False) -> None:
        self.path = str(path)
        self.anchor_path = Path(anchor_path)
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._lock = threading.Lock()
        if read_only:
            self._db = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True, check_same_thread=False)
        else:
            self._db = sqlite3.connect(self.path, check_same_thread=False)
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS audit_log(seq INTEGER PRIMARY KEY, event_ts TEXT NOT NULL, written_ts TEXT NOT NULL,"
                " call_id TEXT, kind TEXT NOT NULL, payload TEXT NOT NULL, prev_hash TEXT NOT NULL, hash TEXT NOT NULL)")
            self._db.commit()
        self._db.row_factory = sqlite3.Row

    @staticmethod
    def _digest(prev: str, seq: int, event_ts: str, written_ts: str, call_id: str | None, kind: str, payload: str) -> str:
        body = canonical_json({"seq": seq, "event_ts": event_ts, "written_ts": written_ts, "call_id": call_id,
                               "kind": kind, "payload": payload})
        return hashlib.sha256((prev + body).encode("utf-8")).hexdigest()

    def append(self, kind: str, payload: dict, call_id: str | None = None, event_ts: datetime | None = None) -> dict:
        written = self._clock()
        with self._lock:
            row = self._db.execute("SELECT seq, hash FROM audit_log ORDER BY seq DESC LIMIT 1").fetchone()
            seq = (row["seq"] + 1) if row else 1
            prev = row["hash"] if row else GENESIS
            ev = _iso(event_ts or written)
            wr = _iso(written)
            body = canonical_json(payload)
            h = self._digest(prev, seq, ev, wr, call_id, kind, body)
            self._db.execute(
                "INSERT INTO audit_log(seq,event_ts,written_ts,call_id,kind,payload,prev_hash,hash) VALUES (?,?,?,?,?,?,?,?)",
                (seq, ev, wr, call_id, kind, body, prev, h))
            self._db.commit()
            self._write_anchor(seq, h)
        return {"seq": seq, "hash": h}

    def _write_anchor(self, seq: int, h: str) -> None:
        self.anchor_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.anchor_path.with_suffix(".tmp")
        tmp.write_text(f"{seq}:{h}\n", encoding="utf-8")
        os.replace(tmp, self.anchor_path)

    def latest(self) -> dict | None:
        row = self._db.execute("SELECT seq, hash FROM audit_log ORDER BY seq DESC LIMIT 1").fetchone()
        return {"seq": row["seq"], "hash": row["hash"]} if row else None

    def anchor(self) -> dict | None:
        try:
            seq, h = self.anchor_path.read_text(encoding="utf-8").strip().split(":", 1)
            return {"seq": int(seq), "hash": h}
        except (FileNotFoundError, ValueError):
            return None

    def verify(self) -> VerifyResult:
        prev = GENESIS
        expected_seq = 1
        count = 0
        for r in self._db.execute("SELECT * FROM audit_log ORDER BY seq"):
            if r["seq"] != expected_seq:
                return VerifyResult(False, count, expected_seq, "an entry is missing")
            if r["prev_hash"] != prev:
                return VerifyResult(False, count, r["seq"], "does not follow the entry before it")
            h = self._digest(prev, r["seq"], r["event_ts"], r["written_ts"], r["call_id"], r["kind"], r["payload"])
            if h != r["hash"]:
                return VerifyResult(False, count, r["seq"], "its content no longer matches its hash")
            prev = r["hash"]
            expected_seq += 1
            count += 1
        anchor = self.anchor()
        if anchor is not None:
            if count == 0 or count < anchor["seq"]:
                return VerifyResult(False, count, count + 1, "entries are missing after the anchored one")
            row = self._db.execute("SELECT hash FROM audit_log WHERE seq=?", (anchor["seq"],)).fetchone()
            if row is None or row["hash"] != anchor["hash"]:
                return VerifyResult(False, count, anchor["seq"], "does not match the hash anchored outside the database")
        return VerifyResult(True, count)

    def entries(self, call_id: str | None = None, since_seq: int = 0, limit: int = 500) -> list[dict]:
        q = "SELECT * FROM audit_log WHERE seq>?"
        args: list = [since_seq]
        if call_id:
            q += " AND call_id=?"
            args.append(call_id)
        q += " ORDER BY seq LIMIT ?"
        args.append(limit)
        return [{**dict(r), "payload": json.loads(r["payload"])} for r in self._db.execute(q, args)]
