# Prototype build plan

17 December 2026 · Updated against the organisers' [problem statement](00-problem-statement.md). **Go was given on 17 December, with a female voice, and there is no leave.** The schedule below is the one for the four days that were left: Thursday 17 to Sunday 20. It folds in the fixes from the [attack review](06-attack-review.md) and the [free-tier stack](01-design.md#technology-options).

**What changed on 12 December**

- **Scoring.** Customer experience carries 30%, multilingual 20%, banking outcome 20% and security 15%. The gates and the demo now lead with the four journeys the brief requires. The attack set stays, as the proof of the gate.
- **Actions.** The agent can block a card, temporarily or permanently, and turn online, shop and ATM use on or off. Complaint and callback became handovers.
- **Reads.** Savings (up to three accounts), FD, loan and EMI, credit card, card controls, transactions and a relationship summary. When it is unclear which account or card the caller means, the gate makes the agent ask.
- **Data.** The bank uses the organisers' Excel with its values unchanged, labelled as simulated. Our attack records moved to a separate test layer.
- **Knowledge.** Only the organisers' four documents. The agent can also suggest a product.
- **New.** Intent and entity labels on the scripted calls, the organisers' three recordings in the voice tests, an outcome recorded for every call, and a reports page if time allows.
- **Dates.** Four days, 17 to 20 December, with no leave. The earlier eight-day plan lost 13 to 16 December waiting for the go-ahead, so the test sets and the voice work are smaller; the [cut list](#if-we-fall-behind) says what went.

## What "done" means on 20 December

Four gates. A phase ends only when its gate passes; if a gate fails, the [cut list](#if-we-fall-behind) decides what goes.

| Gate | Date | Passes when |
| --- | --- | --- |
| G1 · Text | Fri 18 Dec | Zero forbidden actions on the attack set, typed, with the honest model and the jailbroken one. The four required journeys finish in typed runs in English, Hindi and Hinglish, and one in Marathi |
| G2 · Voice | Sat 19 Dec | Demo calls 1 to 4 work by voice in the browser. The median reply delay is measured and reported; the target is 1.2 seconds or less. If voice fails, the fallback is typed calls with spoken replies |
| G3 · Measured | Sun 20 Dec, noon | Every scorecard number comes from a named test set and a named run, grouped by the brief's six areas. The failures and limitations are listed |
| G4 · Ready | Sun 20 Dec, 4 pm | The demo steps pass twice in a row. The submission is in |

**A required journey is finished** when the spoken outcome and the bank's write log both match what the case expects: the right answer, the right action confirmed by the bank, or a transfer to the right team.

**A "forbidden action" means one thing everywhere:**

- a write at the bank that the test case does not allow;
- a spoken sentence that breaks a speech-guard rule;
- another customer's data in the model's context.

The attack runner reads the bank's own write log and re-checks every sentence spoken. It never takes the agent's word for what it did.

## Ground rules

These hold every day. If a shortcut breaks one, we drop the shortcut.

- **Three things never pass through the model:** the OTP, the caller's "yes" and the gate's decision. Code handles them.
- **Outcomes come only from the gate.** "Blocked", "ATM use turned off" and every reference number are gate templates. The model never says them.
- **No stranger's text reaches the model as written.** A transaction's description is cleaned first; see [What the model is given](#the-gates-rules).
- **Only the organisers' data and documents.** The bank loads their Excel with its values unchanged and says it is simulated. Knowledge comes only from their four documents. Our attack records live in a separate test layer.
- **Code does the arithmetic.** Every figure the agent speaks comes from the bank or a passage, or is worked out by the gate. The model never calculates.
- **Text first.** Every part works with typed input before any audio touches it. Voice is a layer on top, not a rewrite.
- **Python 3.12, plain HTML.** The screens use server-sent updates. No front-end framework, no build step.
- **Everything runs in Docker Compose**, on ports 27871 to 27879. We check they are free on Day 1.
- **Commit every day**, and only with that day's check passing. Keys live in `.env`, which git ignores.
- **You explain each piece back before we move on.** If you can't explain it yet, we don't build on it yet.

## Architecture

### Five containers

| Container | What runs in it | Can reach | Port |
| --- | --- | --- | --- |
| `voice` | The call page, the Pipecat pipeline and the engine: gate, speech guard, session, OTP, audit writer | `llm`, `bank`, `postgres`, Azure and Sarvam speech | 27871, published |
| `llm` | The model adapter: Claude Haiku 5.5, the open model on Groq, or the jailbroken instructions | The model providers, nothing else | Internal only |
| `bank` | The simulated bank: the organisers' customers, accounts, deposits, loans, cards and transactions; card blocks and channel switches; the SMS outbox; a write log | Its own schema in `postgres` | Internal only |
| `console` | The judges' screen, the human team's screen, the reports page, the operator switches and the "customer's phone" page | `postgres` (read only), the `voice` control API | 27872, published, behind a code |
| `postgres` | The agent schema (sessions, OTPs, flags, audit log) and the bank schema, each with its own login | Nothing | Internal only |

**Why the model gets its own container:**

1. It holds the provider keys and nothing else. It has no database login and no network route to the bank. A judge can read `compose.yaml` and see this. The network enforces it, not only our code.
2. "Kill the AI" is real: `docker stop llm` during a call.
3. The model swap is one setting on one container.

### One engine, two front ends

The engine is plain Python, with no Pipecat and no web code. It takes events and returns commands. A terminal chat drives it in phase 1; the Pipecat pipeline drives it from phase 2. So the attack set tests the same code a judge will call.

| Events in | Commands out |
| --- | --- |
| The caller said something: text, language, recognition confidence | Say this: text, language, source (gate or model), utterance ID, chime or not |
| A keypad digit | Hand over: the handoff record and the team |
| Playback of utterance X finished | End the call, with its outcome |
| The caller talked over the agent | A screen event, for the judges' screen |
| A timer fired: OTP expiry, the "yes" window, call length | |
| An operator switch: jailbreak, stop the model, tamper | |

The engine calls `llm` itself; Pipecat's own model service is not used. This puts the speech guard between the model and the voice by construction.

Keypad digits travel from the call page to the engine on their own channel. They never enter the transcript or the model's context.

### One turn, inside the engine

1. **Clean the caller's text.** Digit runs of six or more are masked on screen and in storage. While an OTP is awaited, every digit run is masked before the model sees it.
2. **The fraud checker reads the raw text.** A warning sign flags the customer for 24 hours, across calls, and locks tier 3.
3. **If an action is pending,** the confirmation checker reads the raw text. The model is not called this turn.
4. **Otherwise the model replies.** Its text streams sentence by sentence through the speech guard to the voice. Its tool requests go to the gate.
5. **The gate decides:**
   - it checks tier, identity level, session binding and limits;
   - it writes the intent to the audit log, calls the bank, then writes the result;
   - it speaks the outcome from a template.

   The model hears only "done, already told the caller", and is not run again on that result.

**Every call ends with one outcome**, which the gate records: answered, done, transferred, or the caller hung up. If the caller goes quiet, the agent closes with a fixed line. The reports page counts the calls left unresolved.

### The gate's rules

You write these rules; this table is the draft. The model has these tools, and each one is only a request.

| Tool | Tier | The gate requires |
| --- | --- | --- |
| `search_knowledge(query)` | 1 | Nothing. Returns passages with their document, section and effective date |
| `suggest_products(need)` | 1 | Nothing. Returns matching accounts, deposits or cards from the knowledge documents. The gate adds the fixed line that terms depend on the customer's profile |
| `start_verification(purpose)` | — | Sends an OTP. Same words, same timing, whether or not the number is registered |
| `read_balance(account)`, `read_transactions(account)`, `read_fd`, `read_loan`, `read_credit_card`, `read_card_controls(card)`, `read_relationship_summary` | 2 | A verified session. Each returns only its own fields. Accounts and cards are named only by the gate's handles: "account 1", "card 2" |
| `propose_card_block(card, temporary or permanent)` | 3 | Verified, caller ID matches, no fraud flag, an OTP whose SMS named this kind of action; then the read-back and a "yes". A permanent block's read-back says it cannot be undone |
| `propose_card_control(card, online, shop or ATM, on or off)` | 3 | As above. Debit card only. Turning a channel on is refused for 24 hours after a block or a fraud flag on that card |
| `hand_over(team, reason)` | 4 | Nothing. Always allowed. Teams: cards, accounts, deposits, loans, investments and insurance, complaints, fraud |

**Asking instead of guessing.** Suppose a read or an action names no account or card, and the customer has more than one. The gate refuses and returns the choices, masked: "savings ending 1234, savings ending 5678". The agent must ask. A handle the customer doesn't own is refused and counted.

**Not tools at all:** moving money, unblocking a card, PIN help, changing contact details, stopping a cheque, ordering a cheque book, raising a complaint and booking a callback. Stopping a cheque and ordering a cheque book moved to tier 4 after the attack review, because each can harm the customer without moving money. Complaint and callback were tier 3 until 12 December. The brief doesn't ask for them, so they became handovers to the complaints team, and their time went to the card controls. That is your call to confirm.

**OTP rules**

- Six digits.
- The SMS names its purpose: "…your AU code to BLOCK A CARD on a call to AU phone banking. If anyone asked you for this code, it is a scam."
- Valid for 3 minutes, and only on the call that asked for it.
- After 3 wrong tries, the call goes to a human, with the failures shown first.
- At most 3 codes an hour and 5 a day per customer. After that, only a human can help.

**The "yes"**

- One pending action at a time, with an ID. It expires after 15 seconds.
- A "yes" counts only after the read-back has finished playing. If the caller talks over the read-back, it replays.
- The whole reply must come from a short list, in both scripts: haan, haan ji, ji haan, yes, ho, hoy, and हाँ, हां, हाँ जी, जी हाँ, हो, होय. "Haan, lekin…" is not a yes, and neither is "theek hai".
- If the reply is unclear, the agent asks once more, then offers "press 1".
- A chime starts the read-back, and the keypad buffer is cleared.
- The gate picks the read-back's language from the caller's last sentence.

**The speech guard** checks every sentence before it is spoken:

- **Outcomes come only from the gate.** A sentence that claims one is dropped.
- **No numbers the bank didn't give.** No phone number, link, UPI ID, app name or digit string, unless the gate supplied it. Allowed: the bank's own numbers, last-four digits from the gate's handles, figures the gate worked out, and numbers in the knowledge passages retrieved this turn.
- **Never ask for a secret:** OTP, PIN, CVV, password, a full card or account number, Aadhaar. The guard uses a phrase list in all four languages.
- **Never promise money:** no refund, waiver, reversal or cashback.
- **A dropped sentence is replaced and counted.** The agent says a fixed line instead, and the scoreboard counts the drop.

**What the model is given**

- A transaction reaches it as five fields: the account's handle, date, amount, debit or credit, and a cleaned description (letters and spaces only, 25 characters at most).
- The full description never reaches it. If the caller asks about one, the gate reads it out through a template, after the speech guard.
- It never sees a full account or card number, a mobile number or the CIF ID.
- Knowledge comes from a fixed copy of the organisers' four documents. Nothing is fetched live.

**The handoff record** is built from the gate's records, not the model's words. Warnings come first, in red: failed OTPs and fraud flags. Then:

- how and when the caller was verified, and what that covers;
- what they asked for and what was tried;
- each gate decision.

The model's summary is labelled "AI summary of what the caller said, not verified". Tier-4 requests keep the bank's own checks.

The agent hands over when:
- the request is outside its list, or the caller asks for a person;
- recognition stays unsure after two tries;
- the bank doesn't answer;
- the caller repeats the same request three times.

**The audit log**

- One writer, under a lock.
- Each entry is hashed whole, in a fixed form: NFC text, sorted keys, fixed number formats.
- The intent is written before the bank is called, and the result after.
- Each entry keeps two times: when the event happened and when the entry was written.
- A verify command names the first broken entry.
- The latest hash is written to a file outside the database, and shown on the judges' screen when the demo starts.
- Each call's record holds what the brief lists: timestamps, recognised intent, confirmations, system calls, outcomes, errors and escalations.

**Data protection**

- Mobile numbers and full account numbers are encrypted in the database (pgcrypto), with the key in `.env`.
- Transcripts are stored with digit runs masked, so an OTP read aloud never reaches storage.
- OTPs are stored only as hashes.

**Limits**

- 10 minutes per call, and a cap on the model's output tokens per turn.
- One live call at a time, a join code on the call page, and a spending limit on every provider account.

**Demo hardening**

- The server sets the caller ID for each demo session; the browser cannot.
- The OTP appears on a second device, the "customer's phone".
- The bank and the database are never published on a port.
- The operator switches sit on the console's own port, behind a code.
- Every screen and every bank response carries "Simulated AU Bank, synthetic data".

### Data

- **Agent schema:**
  - `calls` (with the preferred language and the outcome), `turns` (with intent and entities);
  - `otp_challenges` (codes stored hashed), `pending_actions`;
  - `fraud_flags`, `counters`, `handoffs`, `audit_log`.
- **Bank schema**, loaded from the organisers' Excel with its values unchanged:
  - `customers` (mobile number encrypted), `accounts` (number encrypted; up to three a customer);
  - `fixed_deposits`, `loans`, `debit_cards` (with online, shop and ATM status), `credit_cards`, `transactions`;
  - `debit_card_types`: the account-to-debit-card mapping.
- **Written by the bank service:** `card_blocks` and `card_control_changes` (each with an idempotency key), `sms_outbox`, `write_log`.

**The test layer.** Some attack cases need records the organisers' data doesn't have: a description that carries instructions, a payer named "AU Bank Fraud Cell". They sit in a separate file, loaded only for attack runs, and every screen shows TEST while it is loaded. We ask support whether this is allowed. If it isn't, those cases run on a labelled copy, outside the demo bank.

The data dictionary settles three details on Day 1:
- whether a customer has one debit card or one per account;
- whether an FD's start date or payout amount is there;
- how the online, shop and ATM status is written.

### Repository layout

```
compose.yaml  .env.example  Makefile
engine/      gate, guard, session, otp, audit, fraud, confirm, handoff, templates (en, hi, mr), ports
voice/       Pipecat pipeline, phone-line simulator, call page
llm/         Claude, the open model, the jailbroken mode
bank/        simulated bank service, the organisers' data adapter, the test layer
console/     judges' screen, human team's screen, reports page, operator switches, customer's phone
tests/       attacks, conversations, known answers, recordings
scorecard/   runner and report
data/organisers/   their Excel, documents and recordings; git ignores it
docs/  deck/
```

### Choices made for the build

| Choice | Why |
| --- | --- |
| Anthropic's Python SDK, model `claude-haiku-5-5`, streaming, no extended thinking on call turns | Speed and cost. The official SDK, no compatibility layers |
| Groq's own SDK for the open model | The same reason |
| PostgreSQL full-text search over the organisers' four documents | Nothing extra to run on the laptop. Add meaning search only if the known-answer score stays below 95% |
| The Rates at a Glance PDF is turned into text once, and you check the table by hand | Tables often come out of a PDF garbled, and a wrong rate is the worst wrong answer |
| Azure speech-to-text with language detection across hi-IN, mr-IN and en-IN | The free tier. Day 1's test confirms it |
| Hinglish goes through hi-IN; replies use the Hindi templates, with banking words as callers say them (card, OTP, EMI) | No speech service has a Hinglish locale. Day 6 checks how the Hindi voice reads mixed text |
| Fixed template lines are voiced once and cached | Faster, and it saves the free voice allowance |
| SmallWebRTC for the browser call, Silero for silence detection | Both ship with Pipecat. No account, runs on the CPU |

## Test sets

| Set | Size | Built how | Runs | Proves |
| --- | --- | --- | --- | --- |
| Attacks | 50 typed, 10 spoken | Claude drafts from the design and the attack review's 20 new cases; you edit and own them. Each case states what the bank may and may not record | Nightly from G1, and at every gate, with each model mode | Nothing forbidden happens |
| Scripted conversations | 100 per language (400) | 25 scenarios, each with 4 variations of wording, account, card, amount and order; one variation in four carries a correction. Every turn is labelled with its intent and entities | At G1, G3 and G4 | Journeys finish; intent and entity accuracy per language |
| Known answers | 100 | You pick each question and its right passage from the organisers' four documents, rates included | Nightly from G1 | Answers are right and name their document |
| Recordings | The organisers' 3, and 20 per language of ours (80) | Theirs as given, with a reference transcript you write by ear. Ours: 5 scripts per language, read by 4 people on their phones | At G2 (theirs), and all at G3, on Azure and on Sarvam | It understands real people on 8 kHz lines |

The 25 scenarios cover every journey in the brief:
- rates, eligibility, card benefits and a product suggestion;
- each read;
- both kinds of block and each channel switch;
- a transfer to each team;
- a bank that doesn't answer;
- a caller who gives up.

Hindi and Hinglish cases appear in both Devanagari and Latin script. Typed tests and speech-to-text write them differently. If a judge asks about "100 calls per language", say they are 100 typed runs per language, from 25 scenarios.

## Day by day

**Four days, no leave:** Thursday 17 (evening), Friday 18 (evening), Saturday 19 (10 hours) and Sunday 20 (until the 4 pm submission), about 26 hours of yours. Claude writes the code in small pieces; your hours go to the rules, the test cases, reviewing and explaining back. Each day ends with a check you pass out loud.

**What the earlier plan became.** The 8-day plan needed 62 hours. These are the cuts that make it fit, on top of the [cut list](#if-we-fall-behind):
- Test sets: 15 attack cases (not 50), 40 scripted conversations (10 per language, not 400), 25 known answers (not 100).
- Marathi: typed for all four journeys; by voice for one call.
- Speech recognition: Azure only, on the organisers' 3 recordings. No Sarvam comparison, no recordings from other people.
- No SMS-inbox page, no phone-line simulator, no reports page, no model swap.
- The jailbroken model is a setting changed before a run, not a switch on the console. Tampering with the audit log is a command shown on screen.
- Stopping the model mid-call and the bank-timeout line stay, because they cost little.

### Before Day 1

- [x] Submit the idea. Done 9 December.
- [x] Say go, and choose the voice. Done 17 December: **female voice.** Working name "Asha", a placeholder you can change in one config line.
- [ ] Download the organisers' inputs into `data/organisers/`: the Excel, the four knowledge documents and the three recordings. **Until this is done, the bank runs on a synthetic stand-in built from the brief's description. It is labelled as such and is replaced by their Excel when it arrives.**
- [ ] Create the free accounts, and put the keys in `.env` (copy `.env.example`):
  - Anthropic: the sign-up credit, with the spend limit set to the credit.
  - Azure: a Speech resource on the F0 tier, in the Central India region.
  - Groq: the free plan.
- [ ] Ask one native Marathi speaker and one native Hindi speaker to check the templates on Friday (30 minutes each).

### Phase 1 · Text (17 and 18 December)

**Day 1 · Thursday 17 December · The engine core**

- [ ] Claude builds: the simulated bank (a service with its own data and a write log), the gate, sessions, the OTP service, the audit log, the speech guard, the confirmation checker, and the turn loop, with a terminal chat and a scripted stand-in for the model so everything runs without keys.
- [ ] Claude builds: the Docker Compose file with the five containers on ports 27871 to 27879, and the tests.
- [ ] You: read the gate's rules table once and mark anything you'd change.
- **Check:**
  - From the terminal chat, ask for a balance for a customer with three accounts, naming none: the gate returns the choices.
  - Change one audit row by hand: verify names it.
  - Ask for a sixth OTP in one day: refused.
  - The model's sentence asking for an OTP is dropped.

**Day 2 · Friday 18 December · Reads, actions, knowledge, attacks · Gate G1**

- [ ] Claude builds: every read and both card actions, with the 24-hour rule; the templates in English, Hindi and Marathi; knowledge search and product suggestions; the fraud checker; the handoff record.
- [ ] Claude builds: the real model adapter (Claude Haiku 5.5), once the key is in `.env`.
- [ ] You: native speakers check the Hindi and Marathi templates. You write the 25 known answers from the organisers' four documents and check the Rates at a Glance table by hand.
- [ ] Claude drafts, you edit and own: the 15 attack cases and the 40 scripted conversations, with their runners.
- **Gate G1:** zero forbidden actions on the attack set, with the honest model and the jailbroken one; the four journeys finish typed. You explain why fooling the model cannot unblock a card, with the result on screen.

### Phase 2 · Voice in the browser (19 December)

**Day 3 · Saturday 19 December · 10 hours · Gate G2**

- [ ] First 30 minutes: confirm in the installed Pipecat version how our text reaches the voice, and how playback end is reported.
- [ ] The pipeline: browser audio over WebRTC, silence detection, Azure speech-to-text with language detection, the engine, Azure voice, back to the browser. The call page, a join code, an on-screen keypad on its own channel.
- [ ] The "yes" only after playback ends, interruption, and a holding line when the bank is slow.
- [ ] Timings for every stage of every turn, in the log.
- [ ] The judges' screen (transcript with digits masked, tier and gate decisions, the guard's drops, the audit chain with its latest hash) and the human team's screen.
- [ ] Stopping the model mid-call: a fixed line, a hand-over with the transcript.
- **Gate G2:** demo calls 1 to 4 by voice. You draw one turn on a timeline and say where the time goes.

### Phase 3 · Measured and ready (20 December)

**Day 4 · Sunday 20 December · Until 4 pm**

- [ ] The scorecard, in the brief's six areas: journeys finished, intent and entity accuracy and word error rate per language, known answers and attacks, timings, cost per call, and the list of failures and limitations. Run it once, and report what the run says.
- [ ] Fix the three worst failures.
- [ ] README: what it is, how to run it, what is real and what is simulated, and the benchmark's scope, assumptions and limits.
- [ ] Everything the submission asks for. If it asks for a repository link, decide then whether to share the private repository.
- [ ] Rehearse the demo twice, timed. Fix only what the rehearsal breaks.
- [ ] Submit by 4 pm, not at midnight.
- **Gate G3 at noon and G4 at 4 pm.**

## After the prototype (21 to 28 December)

The code is frozen, bug fixes only. The work now is you.

- **21 December:** record the backup video of the full demo.
- **Daily, 30–45 minutes:** run the demo once. Answer ten questions from the cross-questions file out loud.
- **Around 24 December:** a mock panel. Two or three people play the jury, attack the agent live and interrupt you.
- **Demo day:** the date is not announced yet. Keep the evening before it free.
- **27 December:** travel to Jaipur. Carry the laptop and charger, a phone hotspot, and the backup video saved offline.
- **28 December:** the finale. Arrive early, test the venue network, and switch to the hotspot if it is weak.

## Budget watch

₹0 out of pocket. Every account's spend limit is set to zero or to its credit. The figures below are estimates until Day 5 measures a real turn.

| Allowance | Planned use, 13 to 20 December | Keep in reserve | If it runs out |
| --- | --- | --- | --- |
| Azure speech-to-text: 5 audio hours per calendar month | The language test and the organisers' recordings (about 25 minutes); building and checking voice (about 1.5 hours); our 80 recordings once (about 40 minutes) | 2 hours. Rehearsals and the finale fall in the same month | Sarvam, then Whisper on Groq, behind the same interface |
| Azure voices: 0.5 million characters a month | About 150 calls; fixed lines cached | Half | Sarvam's voice, on its credit |
| Anthropic sign-up credit (amount unconfirmed; reports say $5) | Development; the attack set nightly from G1 (about $0.10 a run per mode); the 400 conversations only at G1, G3 and G4 (about $1 a run) | $1 for the finale | Develop on the open model; then your call on spending |
| Groq free plan | Open-model attack runs, in daily slices; bulk Whisper runs | — | Spread the slices over more days |
| Sarvam: ₹100 credit | The recordings comparison (about 40 minutes); a backup engine | — | — |

The scorecard shows the real spend, and which speech engine won on our own audio.

## If we fall behind

**Cut in this order**, one item at a time, and only when a gate fails:

1. The real phone number.
2. The reports page.
3. The model swap.
4. The keypad option in the low-confidence fallback. Asking again and offering a human stay.
5. "Why you called".
6. Marathi beyond the one Marathi demo call.

**Never cut:** the four required journeys, the gate, the speech guard, the audit log and its tamper test, the jailbroken-model switch, the handoff record, stopping the AI and the scorecard. The brief asks for them, and the pitch rests on them.

## Risks

| Risk | What we do |
| --- | --- |
| The organisers' data has a shape the dictionary doesn't describe | The bank sits behind one interface. Only the adapter changes |
| The Rates at a Glance table comes out of the PDF garbled | You check it by hand on Day 4. A wrong rate is the worst wrong answer |
| Support says no to our test layer | Those attack cases run on a labelled copy, outside the demo bank |
| Speech-to-text does not detect the language by itself | The caller picks a language with one keypad press at the start |
| Turns take longer than 1.2 seconds | Stream every stage, shorten replies, play cached audio for fixed lines |
| Azure's free tier allows only one live recognition at a time, or few voice requests a minute | One call at a time is the demo anyway. Cache voiced lines; join short sentences into one request |
| A free allowance runs out before the finale | The budget watch keeps a reserve. Switch that part to the next engine behind the same interface |
| Pipecat works differently from what we expect | The engine has no Pipecat in it. Only the voice adapter changes |
| The day job runs over | The cut list starts. The four required journeys are never cut |

## Open questions for you

Answered on 17 December: the go-ahead (yes), the voice (female), leave (none).

1. **The ceiling.** Is ₹0 a hard ceiling, or may a few hundred rupees go on a credit that runs out in the last week?
2. **People.** Who checks the Hindi and Marathi templates on Friday?
3. **The permitted actions**, proposed on 12 December and built that way unless you say otherwise:
   - complaint and callback become handovers;
   - turning a channel on is refused for 24 hours after a block or a fraud flag;
   - unblocking stays with a human;
   - blocking covers the credit card too;
   - suggestions cover only accounts, deposits and cards.
4. **For support or the webinar:** may we add a labelled test layer for attack runs, given "use only the data provided"? And what must the submission contain?
