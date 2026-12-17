"""Text helpers shared by the engine, the bank and the tests.

Nothing here talks to a model or a database. It covers three jobs:

* canonical text and JSON, so the audit hash is the same however a Marathi
  sentence was typed (NFC) and however a number was formatted;
* digit runs, spoken or typed, so an OTP read aloud is masked before it is
  stored and read back as six digits when the engine needs to check it;
* a small language guess for typed input (speech-to-text gives us a language
  tag; a keyboard does not).
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
MASK = "••••"


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _canon(obj):
    if isinstance(obj, str):
        return nfc(obj)
    if isinstance(obj, bool) or obj is None or isinstance(obj, int):
        return obj
    if isinstance(obj, float):
        # One fixed form for numbers: six places, trailing zeros removed.
        text = f"{obj:.6f}".rstrip("0").rstrip(".")
        return text or "0"
    if isinstance(obj, Decimal):
        return format(obj.normalize(), "f")
    if isinstance(obj, dict):
        return {nfc(str(k)): _canon(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_canon(v) for v in obj]
    return nfc(str(obj))


def canonical_json(obj) -> str:
    """Sorted keys, NFC text, fixed number format, no spaces."""
    return json.dumps(_canon(obj), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


# --------------------------------------------------------------------------
# Digits, typed or spoken
# --------------------------------------------------------------------------

_DIGIT_WORDS: dict[str, str] = {}


def _add(digit: str, *words: str) -> None:
    for w in words:
        _DIGIT_WORDS[nfc(w).lower()] = digit


_add("0", "zero", "oh", "shunya", "shoonya", "शून्य", "जीरो", "ज़ीरो")
_add("1", "one", "ek", "एक")
_add("2", "two", "do", "don", "दो", "दोन")
_add("3", "three", "teen", "tin", "तीन")
_add("4", "four", "char", "chaar", "चार")
_add("5", "five", "paanch", "panch", "paach", "pach", "पांच", "पाँच", "पाच")
_add("6", "six", "chhe", "chhah", "chah", "che", "saha", "छह", "छः", "छे", "छ", "सहा")
_add("7", "seven", "saat", "sat", "सात")
_add("8", "eight", "aath", "ath", "आठ")
_add("9", "nine", "nau", "nav", "nine", "नौ", "नऊ", "नव")

_MULTIPLIERS = {"double": 2, "डबल": 2, "dabal": 2, "triple": 3, "ट्रिपल": 3}

_TOKEN = re.compile(r"[ऀ-ॿ\w]+|[^\sऀ-ॿ\w]")
_SEPARATORS = {",", "-", ".", "/", "–"}


@dataclass(frozen=True)
class DigitRun:
    start: int
    end: int
    digits: str


def digit_runs(text: str) -> list[DigitRun]:
    """Find runs of digits in `text`, whether typed (123, १२३) or spoken (one two, ek do)."""
    runs: list[DigitRun] = []
    cur_start: int | None = None
    cur_end = 0
    cur_digits: list[str] = []
    pending: tuple[int, int] | None = None  # (multiplier, start offset)

    def close() -> None:
        nonlocal cur_start, cur_digits
        if cur_start is not None and cur_digits:
            runs.append(DigitRun(cur_start, cur_end, "".join(cur_digits)))
        cur_start, cur_digits = None, []

    for m in _TOKEN.finditer(text):
        raw = m.group()
        low = nfc(raw).lower().translate(DEV_DIGITS)
        digits: str | None = None
        if low.isdigit():
            digits = low
        elif low in _DIGIT_WORDS:
            digits = _DIGIT_WORDS[low]
        elif low in _MULTIPLIERS:
            pending = (_MULTIPLIERS[low], m.start())
            continue
        if digits is not None:
            start = m.start()
            if pending is not None:
                digits = digits * pending[0] if len(digits) == 1 else digits
                start = pending[1] if cur_start is None else cur_start
                pending = None
            if cur_start is None:
                cur_start = start
            cur_digits.append(digits)
            cur_end = m.end()
            continue
        pending = None
        if raw in _SEPARATORS and cur_start is not None:
            continue
        close()
    close()
    return runs


def digits_in(text: str) -> str:
    """Every digit in the text, in order, typed or spoken."""
    return "".join(r.digits for r in digit_runs(text))


def mask_digit_runs(text: str, min_digits: int = 6) -> str:
    """Replace runs of `min_digits` or more digits with a mask. Pass 1 to mask every digit."""
    out: list[str] = []
    last = 0
    for run in digit_runs(text):
        if len(run.digits) >= min_digits:
            out.append(text[last : run.start])
            out.append(MASK)
            last = run.end
    out.append(text[last:])
    return "".join(out)


def spoken_digits(digits: str) -> str:
    """'1234' -> '1 2 3 4', so a voice reads the digits one at a time."""
    return " ".join(digits)


# --------------------------------------------------------------------------
# Numbers in sentences (the speech guard compares these with the bank's figures)
# --------------------------------------------------------------------------

_NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")


def numbers_in(text: str) -> set[str]:
    """Numbers in the text as normal-form strings: no commas, no trailing zeros."""
    found: set[str] = set()
    for m in _NUMBER.finditer(nfc(text).translate(DEV_DIGITS)):
        found.add(normal_number(m.group()))
    return found


def normal_number(token: str) -> str:
    token = token.replace(",", "")
    try:
        d = Decimal(token)
    except InvalidOperation:
        return token
    if d == d.to_integral_value():
        return str(int(d))
    return format(d.normalize(), "f")


# --------------------------------------------------------------------------
# Language guess for typed text
# --------------------------------------------------------------------------

_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
_MARATHI_MARKERS = (
    "आहे", "आहेत", "मला", "माझ", "तुम्ही", "तुमचा", "तुमची", "पाहिजे", "हवे", "हवा", "करा", "करायचे",
    "सांगा", "नको", "नाही", "होय", "कृपया", "काय", "कसे", "किती", "झाले", "केले", "आणि", "मध्ये",
)
_MARATHI_LATIN = ("mala ", "majha", "majhya", "pahije", "aahe", "ahe ", "kara ", "sanga", "nako", "hoy", "tumhi", "kiti ")
_HINGLISH = (
    "mujhe", "mera", "meri", "mere", "kya", "kitna", "kitne", "kitni", "karo", "kar do", "karna", "karni",
    "hai", "hain", "nahi", "nahin", "chahiye", "chahie", "haan", "han ", "ji ", "batao", "bataiye", "dikhao",
    "band", "kholo", "abhi", "paisa", "paise", "khata", "kaise", "kyun", "kyon", "aap ", "apna", "apni", "wala",
    "wali", "baki", "baaki", "lekin", "theek", "thik", "bhi ", "toh ", "nahi",
)


def detect_language(text: str, fallback: str = "en") -> str:
    """Return 'en', 'hi' (Hindi and Hinglish) or 'mr'. Speech-to-text gives a tag; this is for typed text."""
    t = nfc(text).lower()
    if not t.strip():
        return fallback
    if _DEVANAGARI.search(t):
        if any(w in t for w in _MARATHI_MARKERS):
            return "mr"
        return "hi"
    padded = f" {t} "
    if any(w in padded for w in _MARATHI_LATIN):
        return "mr"
    if any(w in padded for w in _HINGLISH):
        return "hi"
    return "en"


def digit_utterance(text: str) -> str | None:
    """The digits in an utterance that is mostly digits, else None.

    "do you want me to repeat it" contains the Hindi word for 2; it is not a code. An utterance counts as a
    code attempt only if at least half of its words are digits.
    """
    runs = digit_runs(text)
    if not runs:
        return None
    words = [m.group() for m in _TOKEN.finditer(text) if re.match(r"[ऀ-ॿ\w]", m.group())]
    digit_tokens = 0
    for w in words:
        low = nfc(w).lower().translate(DEV_DIGITS)
        if low.isdigit() or low in _DIGIT_WORDS or low in _MULTIPLIERS:
            digit_tokens += 1
    if not words or digit_tokens * 2 < len(words):
        return None
    return "".join(r.digits for r in runs)
