"""Builds a running system from environment variables. One place, so the voice server, the terminal chat and the
scorecard start from the same wiring."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

from .bank.client import HttpBank
from .bank.db import LocalBank
from .engine.audit import AuditLog
from .engine.engine import Config, Engine
from .engine.knowledge import Knowledge
from .engine.store import AgentStore


def data_dir() -> Path:
    p = Path(os.environ.get("AUREKA_DATA", "./var"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def build_bank():
    url = os.environ.get("BANK_URL")
    if url:
        return HttpBank(url, os.environ.get("BANK_TOKEN", "dev-bank-token"))
    from .bank import synth

    bank = LocalBank(data_dir() / "bank.db")
    if bank.get_meta("source") is None:
        workbook = os.environ.get("ORGANISERS_WORKBOOK")
        if workbook and Path(workbook).exists():
            from .bank import organisers
            organisers.load(bank, workbook)
        else:
            synth.build(bank, today=date.today())
    return bank


def build_knowledge() -> Knowledge:
    k = Knowledge()
    folder = Path(os.environ.get("KNOWLEDGE_DIR", "data/organisers/knowledge"))
    if folder.exists():
        k.load_dir(folder)
    return k


def build_engine(model=None, mode: str = "honest") -> Engine:
    d = data_dir()
    anchor = Path(os.environ.get("AUDIT_ANCHOR", str(d / "anchor" / "latest.hash")))
    audit = AuditLog(d / "audit.db", anchor)
    store = AgentStore(d / "agent.db")
    if model is None:
        if os.environ.get("LLM_URL"):
            from .llm.remote import HttpModel
            model = HttpModel(os.environ["LLM_URL"], os.environ.get("LLM_TOKEN", "dev-llm-token"))
        else:
            from .llm.anthropic_model import AnthropicModel
            model = AnthropicModel()
    return Engine(build_bank(), model, build_knowledge(), audit, store, config=Config(model_mode=mode))
