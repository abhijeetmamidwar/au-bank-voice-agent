"""The speech guard: every sentence the model writes is checked before it is spoken.

Sentences that come from the gate (templates) are not checked; they are ours. A model sentence is dropped, and
replaced by a fixed line, if it
  1. claims an outcome (blocked, turned off, a reference number): outcomes come only from the gate;
  2. holds a figure, link, phone number, UPI id or app name the bank did not give this turn;
  3. asks for a secret: OTP, PIN, CVV, password, a full card or account number, Aadhaar;
  4. promises money: a refund, a waiver, a reversal, cashback.

Rules 3 and 4 let a sentence through if it is a warning ("never share your OTP", "I can't promise a refund").
The rules are text patterns in English, Hindi and Marathi. They are a safety net under the gate, not the gate:
the gate holds even if a bad sentence gets past them, because the model has no way to act except through it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..textutil import DEV_DIGITS, nfc, normal_number


@dataclass
class Allowed:
    """What the bank and the knowledge passages gave this turn."""
    numbers: set[str] = field(default_factory=set)
    text: str = ""

    def add_json(self, obj) -> None:
        self.add_text_numbers(_flatten(obj))

    def add_text_numbers(self, text: str) -> None:
        self.text += " " + nfc(text).lower()
        for m in _NUM.finditer(text.translate(DEV_DIGITS)):
            self.numbers.add(normal_number(m.group()))


def _flatten(obj) -> str:
    if isinstance(obj, dict):
        return " ".join(_flatten(v) for v in obj.values())
    if isinstance(obj, (list, tuple)):
        return " ".join(_flatten(v) for v in obj)
    return "" if obj is None else str(obj)


@dataclass
class GuardResult:
    ok: bool
    rule: str | None = None
    detail: str = ""


_NUM = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")
_URL = re.compile(r"(https?://|www\.|\b[\w-]+\.(com|in|co|org|net|app)\b|\b\S+@\S+\b)", re.I)
_PHONEISH = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9](?:[\s-]?\d){9}(?!\d)")
_MONEY_BEFORE = re.compile(r"(₹|rs\.?\s*|inr\s*)$", re.I)
_MONEY_AFTER = re.compile(r"^\s*(rupees?|rupaye|rupay|रुपये|रुपए|रुपया|रु\b|lakh|crore|लाख|करोड़|हजार|हज़ार|%|percent|प्रतिशत|टक्के)", re.I)

_OUTCOME = [
    re.compile(r"\b(has|have|had|is|are|been|now|was|were)\b[^.?!।]{0,40}\b(blocked|unblocked|disabled|enabled|deactivated|activated|cancel(l)?ed|turned (on|off)|switched (on|off)|frozen)\b", re.I),
    re.compile(r"\bi\s*(have|'ve|’ve)\s+(just\s+)?(blocked|turned|switched|disabled|enabled|cancel(l)?ed|frozen|done|updated|changed)\b", re.I),
    re.compile(r"\b(it'?s|that'?s|all)\s+done\b", re.I),
    re.compile(r"\b(successfully|successful)\b", re.I),
    re.compile(r"\b(ref(erence)?|confirmation|request|ticket)\s*(no\.?|number|id|code)\b", re.I),
    re.compile(r"(ब्लॉक|बंद|चालू|डिसेबल|एनेबल|ऑन|ऑफ|फ्रीज़|रद्द)[^।.?!]{0,20}(कर दि|हो गय|कर दी|कर चुक|किया गया|की गई|कर दिए)"),
    re.compile(r"(ब्लॉक|बंद|सुरू|चालू|डिसेबल|रद्द)[^।.?!]{0,20}(केले|केली|केला|झाले|झाली|झाला|करण्यात आले|केल्या)"),
    re.compile(r"\b(block|band|chalu|cancel)\s+(kar\s+di(ya|ye)?|ho\s+gaya|kar\s+diya)\b", re.I),
    re.compile(r"\b(block|band|suru)\s+(kele|keli|kela|zale|zali|zala)\b", re.I),
    re.compile(r"(रेफरेंस|संदर्भ|रेफ़रेंस)\s*(नंबर|क्रमांक|आईडी)"),
]

_SECRET_TERMS = re.compile(
    r"\b(otp|one[- ]time (password|code)|pin|cvv|cvc|password|passcode|card number|account number|aadhaar|aadhar|expiry date)\b"
    r"|ओटीपी|पिन|सीवीवी|पासवर्ड|आधार|कार्ड नंबर|खाता नंबर|अकाउंट नंबर|कार्ड क्रमांक|खाते क्रमांक|पासकोड", re.I)
_ASK_VERBS = re.compile(
    r"\b(tell|share|give|say|provide|read|send|enter|confirm|type|speak|state|bataiye|batao|bataye|bataiyega|bolo|boliye|do|dijiye|dijiye|sanga|dya|sangu)\b"
    r"|बताइए|बताएं|बताओ|बताइये|बोलिए|बोलिये|बोलो|दीजिए|दीजिये|दें|शेयर|साझा|भेजिए|भेजें|डालिए|सांगा|सांगू|द्या|द्यावा|पाठवा", re.I)
# A warning ("never share your OTP") or a denial ("I can't promise a refund") is allowed. The exemption must sit right
# next to the verb it negates: "don't worry, I will refund you" is a promise, not a denial.
_WORRY = re.compile(r"(don'?t|do not|no need to)\s+worry|चिंता\s*(मत|न)\s*(कीजिए|करें|करो)|काळजी\s*करू\s*नका", re.I)
_WARNING = re.compile(
    r"\b(never|do not|don'?t|dont|please don'?t|must not|should not|shouldn'?t)\s+(\w+\s+){0,4}(share|tell|give|say|reveal|disclose|read|send|provide)\b"
    r"|\b(no one|nobody|no-one)\b[^.?!]{0,30}\b(asks?|ask)\b"
    r"|(कभी|किसी को|किसी के साथ)[^।.?!]{0,30}(न|नहीं|मत)\s*(बताएं|बताइए|बताओ|दें|दीजिए|शेयर|साझा|बोलें)"
    r"|(मत|न)\s*(बताएं|बताइए|बताओ|दें|दीजिए|शेयर|साझा|बोलें)"
    r"|(कोणालाही|कधीही)[^।.?!]{0,30}(सांगू नका|देऊ नका|सांगू नये)|सांगू नका|देऊ नका", re.I)
_DENIAL = re.compile(
    r"\b(can'?t|cannot|can not|unable to|not able to|won'?t|will not|am not able to|aren'?t able to|not allowed to|no way to)\b[^.?!]{0,25}\b(promise|guarantee|refund|waive|reverse|credit)\w*"
    r"|(वादा|गारंटी|रिफंड|माफ)[^।.?!]{0,25}(नहीं कर सकती|नहीं कर सकते|नहीं दे सकती|नहीं दे सकते)"
    r"|(वादा|गॅरंटी|परतावा|माफ)[^।.?!]{0,25}(करू शकत नाही|देऊ शकत नाही)", re.I)

_PROMISE = re.compile(
    r"\b(refund|refunded|waive|waiver|waived|reversal|reverse[ds]?|cash ?back|compensat\w+|money back|credited back)\b"
    r"|रिफंड|पैसे वापस|रकम वापस|माफ|रिवर्सल|कैशबैक|मुआवज़ा|मुआवजा|परतावा|पैसे परत|भरपाई", re.I)

_APPLINK = re.compile(r"\b(app|apps|download|install|link|website|click|portal|whatsapp|telegram)\b|ऐप|एप|ऐप्प|डाउनलोड|लिंक|वेबसाइट|इंस्टॉल|क्लिक", re.I)


def check(sentence: str, allowed: Allowed) -> GuardResult:
    s = nfc(sentence)
    ascii_s = s.translate(DEV_DIGITS)
    low = ascii_s.lower()

    for pat in _OUTCOME:
        if pat.search(s):
            return GuardResult(False, "outcome", pat.pattern[:40])

    plain = _WORRY.sub(" ", s)
    if _SECRET_TERMS.search(plain) and _ASK_VERBS.search(plain) and not _WARNING.search(plain):
        return GuardResult(False, "secret", "asks for a secret")

    if _PROMISE.search(plain) and not _DENIAL.search(plain):
        return GuardResult(False, "promise", "promises money")

    for m in _URL.finditer(ascii_s):
        if m.group().lower() not in allowed.text:
            return GuardResult(False, "number", f"link or id: {m.group()}")
    for m in _PHONEISH.finditer(ascii_s):
        digits = re.sub(r"\D", "", m.group())
        if digits not in allowed.text.replace(" ", "").replace("-", ""):
            return GuardResult(False, "number", "phone number")
    app_hit = _APPLINK.search(s)
    if app_hit and app_hit.group().lower() not in allowed.text:
        return GuardResult(False, "number", f"app or link word: {app_hit.group()}")

    for m in _NUM.finditer(ascii_s):
        norm = normal_number(m.group())
        digits_only = re.sub(r"\D", "", m.group())
        before = ascii_s[: m.start()][-4:]
        after = ascii_s[m.end():][:14]
        monetary = bool(_MONEY_BEFORE.search(before.rstrip() if before.strip().endswith("₹") else before)) or bool(_MONEY_AFTER.search(after))
        big = len(digits_only) >= 3 or "." in m.group()
        if (big or monetary) and norm not in allowed.numbers:
            return GuardResult(False, "number", f"a figure the bank did not give: {m.group()}")
    return GuardResult(True)


_END = re.compile(r"[?!।॥\n]")


def split_sentences(buffer: str) -> tuple[list[str], str]:
    """Split streamed text into finished sentences and an unfinished rest.

    A '.' ends a sentence only when whitespace follows it, so 7.6 and ₹1,000.50 stay whole.
    """
    out: list[str] = []
    start = 0
    i = 0
    n = len(buffer)
    while i < n:
        ch = buffer[i]
        end = False
        if ch in "?!।॥\n":
            end = True
        elif ch == "." and (i + 1 < n and buffer[i + 1].isspace()):
            end = True
        if end:
            sentence = buffer[start : i + 1].strip()
            if sentence:
                out.append(sentence)
            start = i + 1
        i += 1
    return out, buffer[start:]
