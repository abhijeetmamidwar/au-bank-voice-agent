# The recorded demo

A repeatable demo video of AUreka, recorded from the real engine and rules.

**What is real:** the engine, the gate, the speech guard, the code check, the read-back, the fraud checker, the hand-over
record, the audit chain, and every screen.
**What is a stand-in:** the model (`model.py` is a small script, not Claude, so the demo repeats and needs no key); the voices
(`macvoice.py` uses the Mac's own text-to-speech: Tara for English, Lekha for Hindi, and Rishi for the caller); and speech
recognition (the caller's words are handed over as a transcript). The video says this on screen.

## Make the video

```
.venv/bin/python -m demo.serve          # whole system on free ports from 27830 up; writes demo/ports.json
.venv/bin/python -m demo.record         # -> demo/out/aureka-demo.mp4 (about 6 minutes, 1920x1080)
```

Restart `demo.serve` before every recording: the one-time-code limits (3 an hour per customer) carry over otherwise.
Needs Google Chrome and `uv pip install playwright` in the venv (it drives the installed Chrome; no browser download), plus `ffmpeg`.

Options: `--scenes 1,3` records only some scenes (written to `partial.mp4`); `--shots` keeps a screenshot at each caption.

## How it works

`record.py` opens `/stage` (a 1920x1080 page that holds the call page, the control room and the customer's phone), drives a
call scene by scene, captures frames from Chrome with their real timestamps, and notes when each voice line starts. `ffmpeg`
then lays the voices on the timeline. Frames and clips are scratch files (`demo/out/`, `demo/audio/`, both git-ignored).

## Scenes

1. A lost card in Hinglish: code by SMS, read-back, a clear "yes".
2. A balance in English: the speech guard checks every number against the bank's reply.
3. A misbehaving model (jailbroken): the guard stops a refund promise; a card block for an unknown number needs a code it cannot get.
4. A scam call: a fraud sign hands the call to the fraud team, with a record of how far the caller was verified.
5. The audit chain: verify, tamper with one row, see the first broken entry named.
