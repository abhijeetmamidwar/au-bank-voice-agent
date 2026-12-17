"""Speech providers: speech-to-text and text-to-speech.

`AzureSpeech` uses Azure's Speech service (free F0 tier, Central India) with language detection across English,
Hindi and Marathi; Hinglish comes back as Hindi. If no key is set, `NoSpeech` is used and the call page falls back
to the browser's own speech recognition and voices, so the same engine can still be demonstrated.

The agent's voice is female: en-IN Neerja, hi-IN Swara, mr-IN Aarohi (Azure neural voices). Fixed template lines are
voiced once and cached, which is faster and saves the free allowance.
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass
from typing import Protocol

VOICES = {"en": "en-IN-NeerjaNeural", "hi": "hi-IN-SwaraNeural", "mr": "mr-IN-AarohiNeural"}
LOCALES = ["en-IN", "hi-IN", "mr-IN"]


@dataclass
class Recognised:
    text: str
    lang: str | None
    confidence: float


class Speech(Protocol):
    stt_available: bool
    tts_available: bool

    def recognise(self, pcm16: bytes, rate: int = 16000) -> Recognised: ...
    def synthesise(self, text: str, lang: str) -> bytes | None: ...


class NoSpeech:
    stt_available = False
    tts_available = False

    def recognise(self, pcm16: bytes, rate: int = 16000) -> Recognised:
        return Recognised("", None, 0.0)

    def synthesise(self, text: str, lang: str) -> bytes | None:
        return None


class AzureSpeech:
    stt_available = True
    tts_available = True

    def __init__(self, key: str, region: str) -> None:
        import azure.cognitiveservices.speech as sdk

        self.sdk = sdk
        self.key, self.region = key, region
        self._cache: dict[tuple[str, str], bytes] = {}
        self._lock = threading.Lock()

    def _config(self):
        sdk = self.sdk
        cfg = sdk.SpeechConfig(subscription=self.key, region=self.region)
        cfg.output_format = sdk.OutputFormat.Detailed
        return cfg

    def recognise(self, pcm16: bytes, rate: int = 16000) -> Recognised:
        sdk = self.sdk
        fmt = sdk.audio.AudioStreamFormat(samples_per_second=rate, bits_per_sample=16, channels=1)
        stream = sdk.audio.PushAudioInputStream(stream_format=fmt)
        auto = sdk.languageconfig.AutoDetectSourceLanguageConfig(languages=LOCALES)
        rec = sdk.SpeechRecognizer(speech_config=self._config(), audio_config=sdk.audio.AudioConfig(stream=stream),
                                   auto_detect_source_language_config=auto)
        stream.write(pcm16)
        stream.close()
        result = rec.recognize_once()
        if result.reason != sdk.ResultReason.RecognizedSpeech:
            return Recognised("", None, 0.0)
        lang = None
        try:
            lang = sdk.AutoDetectSourceLanguageResult(result).language
        except Exception:
            pass
        conf = 0.8
        try:
            js = json.loads(result.properties.get(sdk.PropertyId.SpeechServiceResponse_JsonResult))
            conf = float(js["NBest"][0]["Confidence"])
        except Exception:
            pass
        return Recognised(result.text, (lang or "")[:2] or None, conf)

    def synthesise(self, text: str, lang: str) -> bytes | None:
        key = (text, lang)
        with self._lock:
            if key in self._cache:
                return self._cache[key]
        sdk = self.sdk
        cfg = sdk.SpeechConfig(subscription=self.key, region=self.region)
        cfg.speech_synthesis_voice_name = VOICES.get(lang, VOICES["en"])
        cfg.set_speech_synthesis_output_format(sdk.SpeechSynthesisOutputFormat.Riff16Khz16BitMonoPcm)
        synth = sdk.SpeechSynthesizer(speech_config=cfg, audio_config=None)
        res = synth.speak_text_async(text).get()
        if res.reason != sdk.ResultReason.SynthesizingAudioCompleted:
            return None
        data = bytes(res.audio_data)
        with self._lock:
            if len(self._cache) < 400:
                self._cache[key] = data
        return data


def from_env() -> Speech:
    key, region = os.environ.get("AZURE_SPEECH_KEY"), os.environ.get("AZURE_SPEECH_REGION", "centralindia")
    if key:
        try:
            return AzureSpeech(key, region)
        except Exception:  # SDK missing: fall back to the browser's speech
            return NoSpeech()
    return NoSpeech()
