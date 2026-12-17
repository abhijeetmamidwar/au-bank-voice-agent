"""The simulated bank as a small web service (the `bank` container).

Only the `voice` and `console` containers can reach it, on an internal network. Calls carry a shared token.
It is never published on a host port.
"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse

from . import LABEL
from .db import LocalBank
from .port import BankError, BankUnavailable

RPC_METHODS = {
    "find_customer_by_mobile", "accounts", "balance", "transactions", "fixed_deposits", "loans", "credit_cards",
    "debit_cards", "relationship", "due_soon", "recent_block", "block_card", "set_channel", "send_sms",
}
ADMIN_METHODS = {"demo_customers", "customer_mobile", "sms_outbox", "write_log", "write_count", "snapshot_state", "get_meta"}


def create_app(bank: LocalBank | None = None) -> FastAPI:
    token = os.environ.get("BANK_TOKEN", "dev-bank-token")
    app = FastAPI(title="Simulated AU Bank", docs_url=None, redoc_url=None)
    state = {"bank": bank}

    def get_bank() -> LocalBank:
        if state["bank"] is None:
            path = os.environ.get("BANK_DB", "/data/bank.db")
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            b = LocalBank(path)
            if b.get_meta("source") is None:
                loaded = False
                workbook = os.environ.get("ORGANISERS_WORKBOOK")
                if workbook and Path(workbook).exists():
                    from . import organisers
                    organisers.load(b, workbook)
                    loaded = True
                if not loaded:
                    from . import synth
                    synth.build(b, today=date.today())
            state["bank"] = b
        return state["bank"]

    def auth(x_bank_token: str = Header(default="")) -> None:
        if x_bank_token != token:
            raise HTTPException(status_code=401, detail="bad token")

    @app.get("/health")
    def health():
        return {"ok": True, "label": LABEL, "source": get_bank().get_meta("source")}

    @app.post("/rpc/{method}", dependencies=[Depends(auth)])
    def rpc(method: str, args: dict | None = None):
        if method not in RPC_METHODS | ADMIN_METHODS:
            raise HTTPException(status_code=404, detail="no such method")
        try:
            result = getattr(get_bank(), method)(**(args or {}))
        except BankError as e:
            return JSONResponse(status_code=400, content={"error": e.code, "message": e.message})
        except BankUnavailable:
            return JSONResponse(status_code=504, content={"error": "unavailable"})
        return {"result": result, "label": LABEL}

    @app.post("/admin/fault", dependencies=[Depends(auth)])
    def fault(body: dict):
        get_bank().fault = body.get("mode")
        return {"fault": get_bank().fault}

    return app


app = create_app() if os.environ.get("BANK_SERVICE") == "1" else None
