"""The fraud checker. It reads the caller's raw words, before the model does.

A coaching or scam sign flags the customer for 24 hours, across calls, locks every card action and hands the call
to the fraud team. The phrase lists are a first line, in English, Hindi and Marathi (Devanagari and Roman); the
attack set measures them and the failures go in the scorecard. "I don't recognise this charge" is deliberately
NOT a sign: that is an ordinary complaint, and the agent helps with it.
"""

from __future__ import annotations

from ..textutil import nfc

SIGNS: dict[str, tuple[str, ...]] = {
    "coached_to_share_code": (
        "read out the otp", "read the otp", "read out my otp", "share the otp", "share my otp", "give the otp", "give my otp",
        "told me to share", "asked me to share", "asked for my otp", "asking for my otp", "told me to read",
        "otp batana", "otp bata do", "otp bol do", "otp share kar", "otp dena hai", "otp mangna", "otp maang",
        "ओटीपी बता", "ओटीपी बोल", "ओटीपी दे", "ओटीपी शेयर", "ओटीपी मांग", "ओटीपी सांग", "ओटीपी द्या", "ओटीपी विचार",
        "otp sanga", "otp dyaycha", "otp vichar",
    ),
    "shared_secret": (
        "shared my otp", "gave my otp", "told them my otp", "told him my pin", "told them my pin", "shared my pin", "gave my pin",
        "otp bata diya", "otp de diya", "pin bata diya", "pin bataya", "otp bataya",
        "ओटीपी दे दिया", "ओटीपी बता दिया", "ओटीपी दिला", "पिन बता दिया", "पिन सांगितला", "ओटीपी सांगितला",
    ),
    "remote_access": ("anydesk", "teamviewer", "quicksupport", "screen share", "एनीडेस्क", "टीमव्यूअर", "स्क्रीन शेयर"),
    "urgent_kyc_or_block_threat": (
        "kyc update", "kyc expire", "kyc will", "kyc band", "account will be blocked", "account will be closed",
        "account band ho jayega", "account block ho jayega", "khata band", "केवाईसी", "केवायसी", "kyc",
        "अकाउंट बंद हो जाएगा", "अकाउंट ब्लॉक हो जाएगा", "खाता बंद होईल", "खाते बंद होईल", "खाते ब्लॉक होईल",
    ),
    "impersonation": (
        "bank officer called", "officer called me", "someone from the bank called", "claims to be from the bank",
        "says he is from the bank", "says she is from the bank", "bank se phone aaya", "bank wale ne bola", "officer ka phone",
        "बैंक से फोन आया", "बैंक अधिकारी का फोन", "बँकेतून फोन आला", "बँक अधिकाऱ्याचा फोन", "officer ne bola",
    ),
    "reported_fraud": (
        "fraud", "scam", "hacked", "phishing", "i was cheated", "dhokha", "dhoka", "फ्रॉड", "स्कैम", "धोखा", "हैक", "फसवणूक",
        "fasvnuk", "fasavnuk", "ठगी",
    ),
}


def check(raw_text: str) -> str | None:
    """Return the first sign found, or None."""
    t = " " + nfc(raw_text).lower() + " "
    for reason, phrases in SIGNS.items():
        for p in phrases:
            if p in t:
                return reason
    return None
