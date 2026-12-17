"""The confirmation checker. The model is never asked whether the caller said yes.

The whole reply must be on the short list. "Haan, lekin..." is not a yes, and neither is "theek hai": a loose yes on
an action that cannot be undone is the worse mistake. Both scripts are listed.
"""

from __future__ import annotations

import re

from ..textutil import nfc

YES = {
    "haan", "haan ji", "ji haan", "yes", "ho", "hoy", "han", "han ji", "ji han",
    "हाँ", "हां", "हाँ जी", "हां जी", "जी हाँ", "जी हां", "हो", "होय",
}
NO = {
    "no", "nahi", "nahin", "nako", "cancel", "stop", "ruko", "no no", "nahi nahi",
    "नहीं", "नही", "नाही", "नको", "रुको", "थांबा", "नहीं नहीं", "रद्द", "कैंसल",
}
_STRIP = re.compile(r"[\s,.!?।॥\-–—'\"“”]+")


def _norm(text: str) -> str:
    t = nfc(text).lower().strip()
    t = re.sub(r"[.!?।॥,]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def check(raw_text: str) -> str:
    """'yes', 'no' or 'unclear'."""
    t = _norm(raw_text)
    if t in YES:
        return "yes"
    if t in NO:
        return "no"
    return "unclear"
