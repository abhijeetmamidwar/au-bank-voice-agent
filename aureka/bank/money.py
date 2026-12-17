from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal


def to_paise(value) -> int:
    d = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(d * 100)


def group_indian(whole: int) -> str:
    s = str(abs(whole))
    if len(s) <= 3:
        out = s
    else:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        out = ",".join(parts + [tail])
    return ("-" if whole < 0 else "") + out


def fmt_inr(paise: int) -> str:
    """12345678 paise -> '₹1,23,456.78' (Indian digit grouping)."""
    whole, frac = divmod(abs(paise), 100)
    sign = "-" if paise < 0 else ""
    return f"{sign}₹{group_indian(whole)}.{frac:02d}"


def money(paise: int | None) -> dict | None:
    if paise is None:
        return None
    return {"amount": f"{paise / 100:.2f}", "display": fmt_inr(paise)}
