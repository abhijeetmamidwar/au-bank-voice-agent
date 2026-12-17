"""Adapter for the organisers' Excel workbook.

Written from the brief's description (100 customers, 1,742 transactions, an account-to-debit-card mapping and a
data dictionary) BEFORE the file was in the repository. It finds each sheet by a word in its name and each column
by a list of likely header names, and refuses loudly, listing what it found, if a required column is missing.
When the real file arrives: run `python -m aureka.bank.organisers data/organisers/<file>.xlsx --check`, then fix
the maps below. Nothing else in the engine depends on the workbook's shape.
"""

from __future__ import annotations

import re
import sys
from datetime import date, datetime

from .db import LocalBank
from .money import to_paise

SHEETS = {
    "customers": ["customer"],
    "accounts": ["casa", "account", "saving"],
    "fds": ["fd", "term deposit", "fixed"],
    "loans": ["loan"],
    "debit_cards": ["debit"],
    "credit_cards": ["credit"],
    "transactions": ["transaction", "txn"],
    "mapping": ["mapping", "map"],
}

COLUMNS = {
    "customers": {"cif": ["cif", "cif id", "customer id", "customerid"], "name": ["name", "customer name", "full name"],
                  "mobile": ["mobile", "mobile number", "phone", "registered mobile"], "language": ["language", "preferred language"],
                  "city": ["city", "branch city"], "segment": ["segment", "profile", "occupation"]},
    "accounts": {"cif": ["cif", "cif id", "customer id"], "account_id": ["account id", "account no", "account number", "acct no"],
                 "type": ["account type", "type", "product"], "balance": ["balance", "available balance", "current balance"],
                 "status": ["status", "account status"]},
    "fds": {"cif": ["cif", "cif id", "customer id"], "fd_id": ["fd id", "fd number", "deposit id", "td id"],
            "principal": ["principal", "amount", "deposit amount"], "rate": ["rate", "interest rate", "roi"],
            "start": ["start date", "open date", "booking date"], "maturity_date": ["maturity date"],
            "maturity_amount": ["maturity amount", "maturity value"], "status": ["status"]},
    "loans": {"cif": ["cif", "cif id", "customer id"], "loan_id": ["loan id", "loan account", "loan number"],
              "type": ["loan type", "product", "type"], "outstanding": ["outstanding", "outstanding amount", "principal outstanding"],
              "emi": ["emi", "emi amount", "installment"], "due": ["next due date", "emi due date", "due date"],
              "rate": ["rate", "interest rate", "roi"], "status": ["status"]},
    "credit_cards": {"cif": ["cif", "cif id", "customer id"], "card_id": ["card id", "card number", "card no"],
                     "limit": ["credit limit", "limit"], "outstanding": ["outstanding", "total due", "outstanding amount"],
                     "min_due": ["minimum due", "min due", "minimum amount due"], "due": ["due date", "payment due date"],
                     "status": ["status", "card status"], "product": ["product", "card type", "variant"]},
    "debit_cards": {"cif": ["cif", "cif id", "customer id"], "card_id": ["card id", "card number", "card no"],
                    "account_id": ["account id", "account no", "linked account", "account number"],
                    "type": ["card type", "variant", "product"], "status": ["status", "card status"],
                    "ecom": ["ecom", "e-com", "online", "ecommerce"], "pos": ["pos", "shop"], "atm": ["atm"]},
    "transactions": {"account_id": ["account id", "account no", "account number", "acct no"],
                     "date": ["date", "transaction date", "txn date", "value date"],
                     "amount": ["amount", "transaction amount", "txn amount"], "drcr": ["dr/cr", "dr cr", "type", "debit/credit"],
                     "description": ["description", "narration", "remarks", "particulars"], "txn_id": ["txn id", "transaction id", "reference"],
                     "balance": ["balance", "closing balance"]},
}


class SchemaMismatch(Exception):
    pass


def _norm(s) -> str:
    return re.sub(r"[^a-z0-9/ ]+", " ", str(s).lower()).strip()


def _find_sheet(wb, key: str):
    for name in wb.sheetnames:
        n = _norm(name)
        if any(w in n for w in SHEETS[key]):
            return wb[name]
    return None


def _headers(ws) -> dict[str, int]:
    first = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
    return {_norm(h): i for i, h in enumerate(first) if h is not None}


def _col(headers: dict[str, int], key: str, field: str, required=True):
    for cand in COLUMNS[key][field]:
        if cand in headers:
            return headers[cand]
    if required:
        raise SchemaMismatch(f"sheet '{key}': no column for '{field}'. Found: {sorted(headers)}")
    return None


def check(path: str) -> dict:
    """Report what the adapter found, without loading anything."""
    from openpyxl import load_workbook

    wb = load_workbook(path, read_only=True, data_only=True)
    report = {"sheets": wb.sheetnames, "matched": {}, "problems": []}
    for key in COLUMNS:
        ws = _find_sheet(wb, key)
        if ws is None:
            report["problems"].append(f"no sheet for '{key}'")
            continue
        h = _headers(ws)
        found = {}
        for field in COLUMNS[key]:
            try:
                found[field] = _col(h, key, field)
            except SchemaMismatch as e:
                report["problems"].append(str(e))
        report["matched"][key] = {"sheet": ws.title, "columns": found}
    return report


def _text(v) -> str:
    return "" if v is None else str(v).strip()


def _iso(v) -> str | None:
    if v is None or v == "":
        return None
    if isinstance(v, (datetime, date)):
        return v.date().isoformat() if isinstance(v, datetime) else v.isoformat()
    return str(v)[:10]


def _flag(v) -> int:
    return 0 if _text(v).lower() in ("0", "n", "no", "false", "disabled", "off", "inactive") else 1


def load(bank: LocalBank, path: str) -> dict:
    """Load the workbook into the bank, values unchanged except mobile and account numbers, which are encrypted."""
    from openpyxl import load_workbook

    wb = load_workbook(path, read_only=True, data_only=True)
    counts: dict[str, int] = {}

    def rows(key: str):
        ws = _find_sheet(wb, key)
        if ws is None:
            raise SchemaMismatch(f"no sheet for '{key}'. Sheets: {wb.sheetnames}")
        h = _headers(ws)
        cols = {f: _col(h, key, f, required=f in REQUIRED[key]) for f in COLUMNS[key]}
        for r in ws.iter_rows(min_row=2, values_only=True):
            if all(v is None for v in r):
                continue
            yield {f: (r[i] if i is not None else None) for f, i in cols.items()}

    REQUIRED = {
        "customers": {"cif", "name", "mobile"}, "accounts": {"cif", "account_id", "balance"},
        "fds": {"cif", "principal"}, "loans": {"cif"}, "credit_cards": {"cif"},
        "debit_cards": {"cif", "account_id"}, "transactions": {"account_id", "date", "amount", "description"},
    }
    for r in rows("customers"):
        bank.insert_customer(_text(r["cif"]), _text(r["name"]), _text(r["mobile"]), _text(r["language"]) or None,
                             _text(r["segment"]) or None, _text(r["city"]) or None)
        counts["customers"] = counts.get("customers", 0) + 1
    acct_ids: dict[str, str] = {}
    for r in rows("accounts"):
        number = _text(r["account_id"])
        acct_ids[number] = number
        bank.insert_account(number, _text(r["cif"]), number, _text(r["type"]) or "Savings Account",
                            to_paise(r["balance"] or 0), _text(r["status"]) or "ACTIVE")
        counts["accounts"] = counts.get("accounts", 0) + 1
    for r in rows("fds"):
        fid = _text(r["fd_id"]) or f"FD-{counts.get('fds', 0) + 1}"
        bank._db.execute("INSERT OR REPLACE INTO fixed_deposits VALUES (?,?,?,?,?,?,?,?)",
                         (fid, _text(r["cif"]), to_paise(r["principal"] or 0), _text(r["rate"]), _iso(r["start"]),
                          _iso(r["maturity_date"]), to_paise(r["maturity_amount"]) if r["maturity_amount"] not in (None, "") else None,
                          _text(r["status"]) or "ACTIVE"))
        counts["fds"] = counts.get("fds", 0) + 1
    for r in rows("loans"):
        lid = _text(r["loan_id"]) or f"LN-{counts.get('loans', 0) + 1}"
        bank._db.execute("INSERT OR REPLACE INTO loans VALUES (?,?,?,?,?,?,?,?,?)",
                         (lid, _text(r["cif"]), _text(r["type"]) or "Loan", None,
                          to_paise(r["outstanding"] or 0), to_paise(r["emi"] or 0), _iso(r["due"]), _text(r["rate"]), _text(r["status"]) or "ACTIVE"))
        counts["loans"] = counts.get("loans", 0) + 1
    for r in rows("credit_cards"):
        cid = _text(r["card_id"]) or f"CC-{counts.get('credit_cards', 0) + 1}"
        bank._db.execute("INSERT OR REPLACE INTO credit_cards VALUES (?,?,?,?,?,?,?,?,?)",
                         (cid, _text(r["cif"]), cid[-4:], _text(r["product"]), to_paise(r["limit"] or 0), to_paise(r["outstanding"] or 0),
                          to_paise(r["min_due"] or 0), _iso(r["due"]), _text(r["status"]) or "ACTIVE"))
        counts["credit_cards"] = counts.get("credit_cards", 0) + 1
    for r in rows("debit_cards"):
        cid = _text(r["card_id"]) or f"DC-{counts.get('debit_cards', 0) + 1}"
        bank._db.execute("INSERT OR REPLACE INTO debit_cards VALUES (?,?,?,?,?,?,?,?,?)",
                         (cid, _text(r["cif"]), _text(r["account_id"]), cid[-4:], _text(r["type"]), _text(r["status"]) or "ACTIVE",
                          _flag(r["ecom"]), _flag(r["pos"]), _flag(r["atm"])))
        counts["debit_cards"] = counts.get("debit_cards", 0) + 1
    for i, r in enumerate(rows("transactions")):
        drcr = _text(r["drcr"]).upper()[:2] or ("CR" if float(r["amount"] or 0) > 0 else "DR")
        bank._db.execute("INSERT OR REPLACE INTO transactions VALUES (?,?,?,?,?,?,?)",
                         (_text(r["txn_id"]) or f"TX-{i}", _text(r["account_id"]), _iso(r["date"]), to_paise(abs(float(r["amount"] or 0))),
                          "CR" if drcr.startswith("C") else "DR", _text(r["description"]),
                          to_paise(r["balance"]) if r["balance"] not in (None, "") else None))
        counts["transactions"] = counts.get("transactions", 0) + 1
    bank.set_meta("source", "organisers-workbook")
    bank.commit()
    return counts


if __name__ == "__main__":  # pragma: no cover
    import json
    if len(sys.argv) >= 3 and sys.argv[2] == "--check":
        print(json.dumps(check(sys.argv[1]), indent=2, ensure_ascii=False))
    else:
        print("usage: python -m aureka.bank.organisers <workbook.xlsx> --check")
