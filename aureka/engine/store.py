"""The agent's own tables: OTP challenges, fraud flags, calls, turns and hand-offs.

OTPs are stored only as salted hashes. Transcripts are stored with digit runs masked.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS calls(
  call_id TEXT PRIMARY KEY, started_at TEXT NOT NULL, ended_at TEXT, caller_last4 TEXT, cif_id TEXT,
  language TEXT, outcome TEXT, model_mode TEXT);
CREATE TABLE IF NOT EXISTS turns(
  id INTEGER PRIMARY KEY AUTOINCREMENT, call_id TEXT NOT NULL, ts TEXT NOT NULL, role TEXT NOT NULL,
  text_masked TEXT NOT NULL, language TEXT, source TEXT, intent TEXT, entities TEXT);
CREATE TABLE IF NOT EXISTS otp_challenges(
  id INTEGER PRIMARY KEY AUTOINCREMENT, call_id TEXT NOT NULL, cif_id TEXT, purpose TEXT NOT NULL, salt TEXT NOT NULL,
  code_hash TEXT NOT NULL, created_at TEXT NOT NULL, expires_at TEXT NOT NULL, tries INTEGER NOT NULL DEFAULT 0,
  state TEXT NOT NULL DEFAULT 'OPEN');
CREATE TABLE IF NOT EXISTS fraud_flags(
  id INTEGER PRIMARY KEY AUTOINCREMENT, cif_id TEXT NOT NULL, call_id TEXT, reason TEXT NOT NULL,
  created_at TEXT NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS handoffs(
  id INTEGER PRIMARY KEY AUTOINCREMENT, call_id TEXT NOT NULL, team TEXT NOT NULL, created_at TEXT NOT NULL,
  record TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'OPEN');
CREATE TABLE IF NOT EXISTS preferences(cif_id TEXT PRIMARY KEY, language TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS counters(name TEXT PRIMARY KEY, value INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS turn_timings(
  id INTEGER PRIMARY KEY AUTOINCREMENT, call_id TEXT NOT NULL, ts TEXT NOT NULL, stt_ms INTEGER, engine_ms INTEGER,
  tts_ms INTEGER, reply_delay_ms INTEGER, first_response_ms INTEGER, kind TEXT);
"""


def iso(ts: datetime) -> str:
    return ts.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class AgentStore:
    def __init__(self, path: str | Path, clock=None) -> None:
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._lock = threading.RLock()
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        self.db.commit()

    def now(self) -> datetime:
        return self._clock()

    # calls and turns
    def start_call(self, call_id: str, caller_last4: str, model_mode: str) -> None:
        with self._lock:
            self.db.execute("INSERT OR REPLACE INTO calls(call_id,started_at,caller_last4,model_mode) VALUES (?,?,?,?)",
                            (call_id, iso(self.now()), caller_last4, model_mode))
            self.db.commit()

    def update_call(self, call_id: str, **fields) -> None:
        if not fields:
            return
        with self._lock:
            cols = ", ".join(f"{k}=?" for k in fields)
            self.db.execute(f"UPDATE calls SET {cols} WHERE call_id=?", (*fields.values(), call_id))
            self.db.commit()

    def add_turn(self, call_id: str, role: str, text_masked: str, language: str | None, source: str,
                 intent: str | None = None, entities: dict | None = None) -> None:
        with self._lock:
            self.db.execute("INSERT INTO turns(call_id,ts,role,text_masked,language,source,intent,entities) VALUES (?,?,?,?,?,?,?,?)",
                            (call_id, iso(self.now()), role, text_masked, language, source, intent,
                             json.dumps(entities, ensure_ascii=False) if entities else None))
            self.db.commit()

    # preferences
    def set_language(self, cif: str, lang: str) -> None:
        with self._lock:
            self.db.execute("INSERT OR REPLACE INTO preferences VALUES (?,?)", (cif, lang))
            self.db.commit()

    def get_language(self, cif: str) -> str | None:
        row = self.db.execute("SELECT language FROM preferences WHERE cif_id=?", (cif,)).fetchone()
        return row["language"] if row else None

    # handoffs
    def add_handoff(self, call_id: str, team: str, record: dict) -> int:
        with self._lock:
            cur = self.db.execute("INSERT INTO handoffs(call_id,team,created_at,record) VALUES (?,?,?,?)",
                                  (call_id, team, iso(self.now()), json.dumps(record, ensure_ascii=False)))
            self.db.commit()
            return cur.lastrowid

    def handoffs(self, limit: int = 20) -> list[dict]:
        rows = self.db.execute("SELECT * FROM handoffs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{**dict(r), "record": json.loads(r["record"])} for r in rows]

    # timings
    def add_timing(self, call_id: str, stt_ms=None, engine_ms=None, tts_ms=None, reply_delay_ms=None, first_response_ms=None, kind="turn") -> None:
        with self._lock:
            self.db.execute("INSERT INTO turn_timings(call_id,ts,stt_ms,engine_ms,tts_ms,reply_delay_ms,first_response_ms,kind) VALUES (?,?,?,?,?,?,?,?)",
                            (call_id, iso(self.now()), stt_ms, engine_ms, tts_ms, reply_delay_ms, first_response_ms, kind))
            self.db.commit()

    def timings(self) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM turn_timings ORDER BY id")]

    # counters (the scoreboard)
    def bump(self, name: str, by: int = 1) -> None:
        with self._lock:
            self.db.execute("INSERT INTO counters(name,value) VALUES (?,?) ON CONFLICT(name) DO UPDATE SET value=value+?",
                            (name, by, by))
            self.db.commit()

    def counters(self) -> dict[str, int]:
        return {r["name"]: r["value"] for r in self.db.execute("SELECT * FROM counters")}

    def calls(self, limit: int = 50) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM calls ORDER BY started_at DESC LIMIT ?", (limit,))]
