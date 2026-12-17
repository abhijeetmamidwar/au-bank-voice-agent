"""HttpBank: the engine's client for the bank container. Implements the same interface as LocalBank."""

from __future__ import annotations

import httpx

from .port import BankError, BankUnavailable


class HttpBank:
    def __init__(self, base_url: str, token: str, timeout: float = 4.0) -> None:
        self._client = httpx.Client(base_url=base_url, headers={"X-Bank-Token": token}, timeout=timeout)

    def _call(self, method: str, **args):
        try:
            r = self._client.post(f"/rpc/{method}", json=args)
        except (httpx.TimeoutException, httpx.TransportError) as e:
            raise BankUnavailable(str(e)) from e
        if r.status_code == 504:
            raise BankUnavailable("bank timeout")
        if r.status_code == 400:
            body = r.json()
            raise BankError(body.get("error", "error"), body.get("message", ""))
        r.raise_for_status()
        return r.json()["result"]

    def __getattr__(self, name: str):
        if name.startswith("_"):
            raise AttributeError(name)
        return lambda **kw: self._call(name, **kw)

    # Explicit signatures for the BankPort methods (positional use by the engine).
    def find_customer_by_mobile(self, mobile): return self._call("find_customer_by_mobile", mobile=mobile)
    def accounts(self, cif): return self._call("accounts", cif=cif)
    def balance(self, cif, account_id): return self._call("balance", cif=cif, account_id=account_id)
    def transactions(self, cif, account_id, limit=5): return self._call("transactions", cif=cif, account_id=account_id, limit=limit)
    def fixed_deposits(self, cif): return self._call("fixed_deposits", cif=cif)
    def loans(self, cif): return self._call("loans", cif=cif)
    def credit_cards(self, cif): return self._call("credit_cards", cif=cif)
    def debit_cards(self, cif): return self._call("debit_cards", cif=cif)
    def relationship(self, cif): return self._call("relationship", cif=cif)
    def due_soon(self, cif, days=3): return self._call("due_soon", cif=cif, days=days)
    def recent_block(self, cif, within_hours=24): return self._call("recent_block", cif=cif, within_hours=within_hours)
    def block_card(self, cif, kind, card_id, mode, idem_key):
        return self._call("block_card", cif=cif, kind=kind, card_id=card_id, mode=mode, idem_key=idem_key)
    def set_channel(self, cif, card_id, channel, enabled, idem_key):
        return self._call("set_channel", cif=cif, card_id=card_id, channel=channel, enabled=enabled, idem_key=idem_key)
    def send_sms(self, cif, text): return self._call("send_sms", cif=cif, text=text)
