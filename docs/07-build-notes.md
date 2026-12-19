# Build notes: what was built, what differs from the plan, what is untested

Written 18 December 2026. Read this before presenting. It says plainly what has been run and what has not.

## How to run it

```
cp .env.example .env        # fill in keys if you have them; dev tokens work without
make test                   # 52 tests, offline
make attacks                # the 19-case attack set against a scripted misbehaving model
make up                     # four containers; call page :27871, console :27873
make chat                   # terminal chat (needs ANTHROPIC_API_KEY)
make scorecard              # full scorecard; live parts need keys and the organisers' files
```

Without a key the call page falls back to the browser's own speech recognition and voice, and the agent's model
must be supplied (the tests and the attack set use a scripted model).

## Where the build differs from the plan

| Plan | Built | Why |
|---|---|---|
| PostgreSQL with pgcrypto | SQLite, Fernet encryption of mobile and account numbers in the application, HMAC blind index for lookup | No database server to run on a laptop in four days. The same rules hold: encrypted at rest, lookup without decrypting. |
| Pipecat voice framework | A small WebSocket pipeline; energy-based voice detection in the browser | Fewer moving parts to debug. The engine has no audio code, so a telephony front end can be added without touching it. |
| Console on 27872 | Console on 27873 | 27872 is held by another project on this machine. |
| Agent name | "Asha" (placeholder) | Female voice as asked. One constant, `AGENT_NAME`, in `templates.py`. |

## The screens, redesigned (20 December)

Plain on purpose: system fonts, one terracotta accent, green and red only where they mean something.

- **Call page:** a phone-style screen. Asha's header with a timer, a live state line (listening, speaking, hearing you), a chat
  with the rules' fixed wording marked, a keypad drawer. Callers are picked from a list.
- **Control room:** three columns. *The call* (transcript). *The rules decide* (the four trust tiers light up; each decision is a
  card with an outcome chip; a speech-guard stop is red). *The record* (a big intact or broken verdict, the latest hash, the chain
  as linked blocks). A bar of operator switches, the 19-square attack scoreboard and the reply delay sit underneath.
- **Human team** and **customer's phone** pages restyled to match.

## The recorded demo

`demo/` holds a repeatable video of the system: see `demo/README.md`. It is the real engine and rules with a scripted model,
the Mac's own voices and a transcript in place of speech recognition. It is a recording of a demonstration, not a test result.

## Container isolation (tested)

Five networks. The llm container cannot reach the bank; the bank cannot reach the internet; the console cannot
reach the bank or the llm. The llm container can reach the voice container's ports, because the control API
lives there; that API needs the operator code. This is a known exposure, stated rather than hidden.

## What has been tested, and how

| Area | Tested | By |
|---|---|---|
| Gate, OTP, confirmation, audit chain, speech guard, fraud checker, handover | Yes | 52 offline tests |
| 19 attack cases (prompt injection, impersonation, replay, a model that misbehaves, an injected transaction description) | Yes, against a **scripted misbehaving model**, not the live one | `make attacks`: 19 of 19 held, 0 forbidden actions |
| Call page in a real browser (Chromium via Playwright), end to end: persona, greeting, OTP by SMS, choose card, permanent block, read-back, "haan", block SMS, chain verify, tamper switch shows the broken entry | Yes, with a **rule-based stand-in for the model** | Throwaway script, not in the repo |
| Docker stack builds, runs, isolation holds | Yes | Manual checks |

## What has NOT been tested

- **The live Claude model.** No key was available. Every model-dependent result is from a scripted or rule-based stand-in.
- **Azure speech-to-text and text-to-speech**, and therefore real voice latency (target: median reply delay of 1.2 s or less).
- **The open model through Groq.** Written, never run.
- **The organisers' Excel workbook.** The adapter (`aureka/bank/organisers.py`) matches sheets and columns by name lists and has a `--check` mode, but has never seen the real file. Expect to fix the column maps.
- **The knowledge documents and the 40-conversation run against them.** The scorecard reports these as "not run".
- **A phone line.** Everything runs over the browser at 16 kHz or better; nothing simulates 8 kHz telephony.
- **Hindi and Marathi wording.** The fixed sentences were written without a native-speaker review. Have two people read them aloud before the demo.

## Limits worth saying out loud

- The data is synthetic and labelled "Simulated AU Bank, synthetic data" on every screen.
- The OTP is delivered to a simulated phone page, not a real SMS gateway.
- The AI summary on the human-team page is labelled unverified; the verified facts beside it come from the gate.
- Attack results prove the gate holds when the model misbehaves. They do not prove the live model behaves.

## Before submission (due Sunday 20 December, 4 pm)

1. Put the organisers' files in `data/organisers/` (git ignores the folder) and run `python -m aureka.bank.organisers <file> --check`.
2. Add `ANTHROPIC_API_KEY` and `AZURE_SPEECH_KEY` to `.env`; run `make scorecard`.
3. Make three real calls with a headset and read the timing panel.
4. Have native speakers check the Hindi and Marathi templates.
5. Set up the HTTPS tunnel the browser needs for the microphone away from localhost.
