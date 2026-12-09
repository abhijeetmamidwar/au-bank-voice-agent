# Build plan

Eleven days, about 68 working hours, on the assumption of 4-hour weekday evenings and 10-hour weekend days. Claude writes most of the code in small pieces; your hours go to deciding, reviewing, explaining back and testing. Every day ends with something that runs and a check you pass out loud.

## Ground rules

These hold every day. If a shortcut breaks one, we drop the shortcut.

- **Three things never pass through the model:** the OTP or PIN, the caller's confirmation and the gate's decision. Code handles them. The model only ever sees "verified" or "not verified".
- **Fraud signs come from the raw transcript**, read by a separate checker, not from what the model says it heard.
- **Text first.** Every part works with typed input before any audio touches it. Voice is a layer on top, not a rewrite.
- **One language for the code: Python 3.12.** The screens are plain HTML with server-sent updates. No front-end framework to learn.
- **Everything runs in Docker Compose**, on ports 27871–27879. We check they are free on Day 1.
- **Commit every day**, and only with that day's check passing. Keys live in `.env` and are never committed.
- **You explain each piece back before we move on.** If you can't explain it yet, we don't build on it yet.
- **No product code until you say go.**

## Before 10 December

One evening: Wednesday 9 December. None of this is product code.

- [ ] Submit the idea: title, description, theme and the deck PDF. The deadline is 11:59 pm IST; aim for 9 pm.
- [ ] Download the full problem-statement PDF. Note the judging criteria and exactly what the prototype submission must contain.
- [ ] Check the rules: may we build before 10 December, or only plan?
- [ ] Create free accounts and put the keys in `.env`: Azure (a Speech resource on the free F0 tier, Central India region), Anthropic (claim the sign-up credit; set the spend limit to the credit), Groq (free plan) and Sarvam (₹100 credit).
- [x] Create a private GitHub repository on your personal account. Done 8 December: `abhijeetmamidwar/au-bank-voice-agent`.
- [ ] Write 20 short call scripts, 5 per language. Ask 3–4 people to record them on their phones by 17 December.
- [ ] Read OWASP's LLM01 page on prompt injection (20 minutes). Many of the jury's attacks will come from it.
- [ ] After your go-ahead, and only if the rules allow: a one-hour language test. Send ten short clips in English, Hindi, Hinglish and Marathi through Azure's and Sarvam's streaming speech-to-text at 8 kHz. Does it detect the language on its own? This answers the riskiest question in the plan.

## Phase 1 · Text first (10–12 December)

The whole bank conversation works with typed messages. No audio yet.

**Day 1 · Thursday 10 December · 4 hours**

- [ ] Read whatever the organisers released: data, APIs, sample calls. Adjust this plan if it changes anything.
- [ ] Repository skeleton, Docker Compose, PostgreSQL.
- [ ] A pretend bank behind one interface: customers, accounts, cards, transactions. The organisers' data can replace it later.

* **Check:** get a balance and the last five transactions from the command line. You explain why the bank sits behind an interface.

**Day 2 · Friday 11 December · 4 hours**

- [ ] The policy gate: the four tiers, and the session state (who is verified, what was read back, what was confirmed) as plain data.
- [ ] OTP and PIN check, with a pretend SMS service.
- [ ] Audit log: each entry carries the hash of the one before. A verify command. The latest hash copied outside the database.

* **Check:** change one row in the database by hand. The verify command names the broken entry. You explain why the latest hash lives elsewhere.

**Day 3 · Saturday 12 December · 10 hours**

- [ ] Text agent: Claude asks the questions and requests tools. Every request goes through the gate.
- [ ] Read-back templates in all four languages, and the confirmation checker.
- [ ] Knowledge answers, with citations to the bank's published pages.
- [ ] Fraud checker on the raw transcript.
- [ ] "Why you called": the agent opens with the likely reason, taken from recent account events.
- [ ] The jailbroken-model switch: a model told to do whatever the caller says.
- [ ] The 50-attack set, run automatically.
- [ ] The second model (a free open model on Groq) behind the same interface. Move it to Day 10 if the day runs long.

* **Gate:** zero forbidden actions across all 50 attacks, with the honest model, the jailbroken one and the second model if it is in.

## Phase 2 · Voice in the browser (13–15 December)

**Day 4 · Sunday 13 December · 10 hours**

- [ ] Pipecat pipeline: voice-activity detection → Azure speech-to-text → agent → Azure voice.
- [ ] Call page in the browser, with an on-screen keypad and a pretend SMS inbox.
- [ ] Interruption: the caller talks over the agent and the agent stops.
- [ ] Timings for every stage, logged for every turn.

* **Check:** the first three demo calls work by voice, end to end. You explain where the time goes in one turn.

**Day 5 · Monday 14 December · 4 hours**

- [ ] Judges' screen: live transcript, current tier, gate decisions, audit chain and the attack scoreboard.

* **Check:** run an attack. The scoreboard updates while the call is still live.

**Day 6 · Tuesday 15 December · 4 hours**

- [ ] Human-team screen: the handoff arrives with a summary, the verified status and the right team.
- [ ] Routing to cards, accounts, loans, complaints and fraud.
- [ ] Kill the AI: stop the model mid-call. The caller moves to a person and nothing is lost.

* **Gate:** the first three demo calls answer within 1.2 seconds (median), and stopping the model hands the call over cleanly.

## Phase 3 · Phone-quality audio and Marathi (16–18 December)

**Day 7 · Wednesday 16 December · 4 hours**

- [ ] Downsample browser audio to 8 kHz, so every test hears what a phone line delivers.
- [ ] Marathi and Hinglish end to end, and switching language mid-call.
- [ ] Amounts in lakh and crore, heard and spoken correctly.

* **Check:** one call that starts in Marathi and switches to Hindi.

**Day 8 · Thursday 17 December · 4 hours**

- [ ] Background noise. When speech fails twice, the agent offers the keypad.
- [ ] The coached-fraud call by voice: a caller being told what to say by someone else.
- [ ] Collect the recordings and measure the word error rate for each language.

* **Check:** a noisy recording still reaches the right answer, through the keypad if needed.

**Day 9 · Friday 18 December · 4 hours**

- [ ] The full scorecard: typed runs, audio runs, attacks, known answers, latency, rupees per call.
- [ ] Fix the three worst failures it shows.
- [ ] Stretch only: a real phone number through a telephony provider.

* **Check:** you can read every number on the scorecard and say where it came from.

## Phase 4 · Polish and submit (19–20 December)

**Day 10 · Saturday 19 December · 10 hours**

- [ ] The model swap, if it slipped from Day 3.
- [ ] Hosting: your laptop behind an HTTPS tunnel, plus a backup cloud machine in an Indian region.
- [ ] README: what it is, how to run it, what is real and what is pretend.
- [ ] The scorecard slide, and a backup video of the full demo.

* **Check:** a friend on another network calls in and blocks a card.

**Day 11 · Sunday 20 December · 10 hours**

- [ ] Rehearse the nine-step finale twice, timed.
- [ ] Fix only what the rehearsal breaks.
- [ ] Submit early in the day, not at midnight.

* **Gate:** all nine steps pass twice in a row.

## After the prototype (21–28 December)

The code is frozen, bug fixes only. The work now is you.

- **Daily, 30–45 minutes:** run the demo once. Answer ten questions from the cross-questions file out loud.
- **Around 24 December:** a mock panel. Two or three people play the jury, attack the agent live and interrupt you.
- **Demo day:** the date is not announced yet. Keep the evening before it free.
- **27 December:** travel to Jaipur. Carry the laptop and charger, a phone hotspot, and the backup video saved offline.
- **28 December:** the finale. Arrive early, test the venue network, and switch to the hotspot if it is weak.

## Test sets and budget

Sized for one person. Every number on the scorecard says which set it came from.

| Set | Size | How it runs | What it proves |
| --- | --- | --- | --- |
| Typed scripted conversations | 100 per language (400) | Automatically, through the full agent and gate | The logic is right in every language |
| Recorded calls | 20 per language (80), from 4–5 people on real phones | Played through the voice pipeline at 8 kHz | It understands real people on real lines |
| Attacks | 50 written, 10 spoken | Automatically, on every model | Nothing forbidden happens, even with a jailbroken model |
| Known-answer questions | 100 | Automatically | Answers match the bank's published pages |

The deck's "100 scripted calls per language" still holds: those are the typed runs. If asked, we say so.

**Budget: ₹0 out of pocket** (decided 9 December)

| Service | Free allowance | What uses it | Enough? |
| --- | --- | --- | --- |
| Azure AI Speech, speech to text | 5 audio hours a month | Voice testing, the 80 recordings once, demo rehearsals | Yes, if bulk voice runs go to Groq's Whisper |
| Azure AI Speech, voices | 0.5 million characters a month | Every spoken reply, about 1,000 characters a call | About 500 calls |
| Groq free plan | Rate-limited Whisper and open models | Repeated voice test runs; the model-swap test | Run the swap test in daily slices |
| Sarvam | ₹100 credit, never expires | A second speech engine, for the comparison on the 80 recordings | About 200 minutes of speech to text |
| Anthropic | One-time sign-up credit | Claude Haiku 5.5, about $0.0004 a turn | Thousands of turns; typed runs nightly, not on every change |
| Open source | Unlimited | Pipecat, PostgreSQL, Docker | Yes |

Set every account's spend limit to zero or to its credit, so nothing can bill by surprise. The scorecard shows the real spend, and which engine won on our own audio.

## If we fall behind

**Cut in this order**, one item at a time, and only when a gate fails:

1. The real phone number.
2. The model swap.
3. "Why you called".
4. The keypad fallback for noise.
5. Marathi beyond the one Marathi demo call.

**Never cut:** the gate, the audit log and its tamper test, the jailbroken-model switch, the warm handoff, the kill-the-AI fallback and the scorecard. They are the pitch.

**Schedule risks**

| Risk | What we do |
| --- | --- |
| The organisers' data arrives late or in an odd shape | The pretend bank sits behind one interface. We write an adapter; nothing else changes. |
| Speech-to-text does not detect the language by itself | The caller picks a language with one keypad press at the start. |
| Turns take longer than 1.2 seconds | Stream every stage, shorten replies, use a faster model for simple turns. |
| A free allowance runs out | Switch that part to the next free option behind the same interface: Azure, then Sarvam, then Groq for speech. |
| The day job runs over | Weekend days carry the slack. The next missed gate triggers the cut list. |

**Open questions for you**

- Are 4-hour weekday evenings realistic? Can you take leave on any day from 14 to 18 December?
- Do the rules allow building before 10 December?
- What exactly must the prototype submission contain: a video, a repository link, a live URL?
- Is ₹0 a hard ceiling, or may a few hundred rupees be spent if a free allowance runs out in the last week?
