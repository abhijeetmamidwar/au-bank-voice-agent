"""Voices for the recorded demo, from the Mac's own text-to-speech (`say`). Not Azure; nothing leaves the machine.

The agent is female: English Tara (en-IN), Hindi Lekha (hi-IN). The caller in the recording is a different, male voice
(Rishi, en-IN), so the two are easy to tell apart. Clips are cached on disk so a re-run is identical."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

from aureka.voice.speech import Recognised

CACHE = Path(__file__).parent / "audio"
AGENT = {"en": "Tara", "hi": "Lekha", "mr": "Lekha"}
CALLER = "Rishi"


def clip(text: str, voice: str, rate: int = 175) -> Path:
    CACHE.mkdir(exist_ok=True)
    out = CACHE / (hashlib.sha1(f"{voice}|{rate}|{text}".encode()).hexdigest()[:16] + ".wav")
    if not out.exists():
        subprocess.run(["say", "-v", voice, "-r", str(rate), "-o", str(out), "--data-format=LEI16@16000", text], check=True)
    return out


class MacSpeech:
    stt_available = False  # the recording hands the words over as a transcript, as speech recognition would
    tts_available = True

    def recognise(self, pcm16: bytes, rate: int = 16000) -> Recognised:
        return Recognised("", None, 0.0)

    def synthesise(self, text: str, lang: str) -> bytes | None:
        return clip(text, AGENT.get(lang, "Tara")).read_bytes()
