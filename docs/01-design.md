# AU Bank Voice Agent — Design Proposal

Dec 5, 2026 · @Shubham Shinde · Draft v0.2, updated 12 December against the organisers' [problem statement](00-problem-statement.md). No code yet.

## Summary

For AUreka, AU Bank's hackathon, we build a phone agent that answers customers in their own language and completes a short list of safe banking tasks. The prototype speaks English, Hindi, Hinglish and Marathi, because the challenge asks for other Indian languages too.

The agent answers product, rate and policy questions only from the organisers' knowledge base, and suggests a product when a caller describes a need. After an OTP check it reads out balances, deposits, loans, card dues and recent transactions. When there is more than one account or card, it asks which one. After the caller confirms, it blocks a card, temporarily or permanently, or turns online, shop or ATM use on or off. It never moves money. Anything outside its list goes to the right human team with the call's context and how the caller was verified, so the caller never repeats their story.

The bank behind it is simulated. It is built on the organisers' synthetic customers, and every screen says so.

One design rule carries the rest: **the language model talks, a fixed rules layer decides.** Every action passes a policy check written in ordinary code. No caller can talk the model past it.

## What the brief asks, and how it is scored

The organisers' [problem statement](00-problem-statement.md) reached us on 12 December, after this design and the idea were written. This version is checked against it.

The demo must include four journeys. These are ours:

| The brief's journey | Our demo call |
| --- | --- |
| An informational request | Call 1: the senior-citizen FD rate, then a product suggestion |
| A personalised information request | Call 2: "How much will I get from my FD?", after an OTP |
| A controlled service action | Call 3: a lost card, blocked after a read-back and a "yes" |
| A human transfer | Call 4: a money transfer, handed to the accounts team |

How the brief scores the prototype:

| Area | Weight | What we show |
| --- | --- | --- |
| Customer experience and conversation quality | 30% | Tasks finished in few turns; asking instead of guessing; recovering from a correction; every call ends with an answer, a finished request or a transfer |
| Multilingual understanding and response | 20% | Intent and entity accuracy per language, on typed runs and on recordings, the organisers' three included |
| Banking outcome and journey completion | 20% | Answers from the knowledge base; actions the bank confirms; the right team on a transfer |
| Security, controls and auditability | 15% | The policy gate, the speech guard, the attack set and the tamper-evident log |
| Latency, reliability and operations | 10% | Time to first response, reply delay, bank wait, cost per call, and stopping the AI mid-call |
| Innovation and the demo | 5% | The jailbroken-model switch and the judges' screen |

Seventy per cent of the score is conversation, language and getting the job done. Security carries 15%. The gate stays at the centre of the design, because the brief asks for "a control layer the conversational AI cannot bypass". But the demo and the scorecard now lead with the customer's journeys.

## The problem

For many small-town and rural customers, the phone is the bank. They are more at ease speaking than typing, and in Hindi or a regional language than in English. Websites, apps and chatbots serve them least.

On a typical Indian bank helpline today, such a caller meets:

- A keypad menu several levels deep, in one or two languages.
- A queue for a human agent, even for a balance or an FD rate.
- A lost card that stays usable until they reach someone.
- Proving who they are again, and repeating their problem, after every transfer.

AU Bank already uses voice AI to win new customers. It won a BFSI Guild award for voice AI in customer acquisition in September 2026 ([PSU Connect](https://www.psuconnect.in/bank-news/au-small-finance-bank-wins-bfsi-guild-award-for-voice-ai-excellence)). This build covers the other direction: calls that existing customers make to the bank. AUreka's challenge statement names the same pain: rigid IVR menus, repeated verification and transfers, worst for callers using mixed or regional language.

## Goals and non-goals

**Goals**

1. Understand a caller who speaks English, Hindi, Hinglish or another supported Indian language, on ordinary phone audio, including half-finished sentences and corrections.
2. Answer product, rate, eligibility, charge and card-benefit questions correctly, only from the organisers' knowledge base. Suggest a product for a stated need, and say when its terms depend on the customer's profile.
3. Complete a fixed list of tasks after the caller proves who they are, and ask which account or card when it is unclear.
4. Transfer to the right human team at any time, with the context and how the caller was verified, so the caller never repeats their story.
5. Log every interaction and every action in a form an auditor can read.
6. Show where callers get stuck: unresolved needs and the journeys with the most friction. The brief lists this as good to have.

**Non-goals for this build**

- Moving money in any form: transfers, bill payments, standing instructions.
- Changing who the customer is: mobile number, address, nominee, KYC details.
- Identifying a caller by voice alone.
- Outbound calls, sales or collections.
- Loan decisions, and advice on mutual funds or insurance. The agent suggests accounts, deposits and cards, and only describes funds and insurance. This line was drawn on 12 December and is still a proposal.

These are excluded for safety, not effort. Each is a fraud target, a regulatory decision, or both.

## Who calls and what they ask

Six made-up callers cover the cases the design must handle. The last one is the case it must refuse. In the prototype, each one uses a customer record from the organisers' data.

| Caller | Speaks | Calls about | What the agent does |
| --- | --- | --- | --- |
| Farmer, rural Rajasthan, savings account | Hindi | "Has my subsidy come in?" | OTP, asks which account, then reads its last five transactions |
| Shop owner, Jaipur | Hindi-English mix | Lost debit card at the market | OTP, confirms which card, asks whether the block is temporary or permanent, blocks it, sends a reference by SMS |
| Retired teacher, Pune | Marathi | FD rates for senior citizens, then "how much will I get from my FD?" | The rate and its effective date with no login; then an OTP and her own FD's details |
| Student, Indore | Hinglish | Wants a zero-balance account | Suggests one from the knowledge base and says the terms depend on the profile |
| Salaried customer, Bengaluru | English | An unknown charge on the statement | OTP, reads the transaction, offers to turn off online use on the card, then hands over to the complaints team with the transaction |
| Caller coached by a fake "bank officer" on another phone | Hindi | Urgent "KYC update" and wants to read out an OTP | Spots the pattern, warns the caller, hands over to the fraud team |

**Sample call: lost card, in Hindi-English**

> **Agent:** Namaste, AU Bank. Main AU Bank ka AI sahayak hoon. Aap Hindi ya English mein baat kar sakte hain.
>
> **Caller:** Mera card kho gaya, block karna hai.
>
> **Agent:** Main abhi block karta hoon. Aapke registered mobile par OTP bheja hai. Kripya OTP phone ke keypad par dabaiye.
>
> **Caller:** *(types the OTP)*
>
> **Agent:** Aapke paas ek debit card hai, ending 4417, aur ek credit card, ending 9023. Kaunsa block karna hai?
>
> **Caller:** Credit… nahi, debit card. 4417 wala.
>
> **Agent:** Agar card mil sakta hai to temporary block kar dete hain, warna hamesha ke liye. Kaunsa?
>
> **Caller:** Hamesha ke liye.
>
> **Agent:** Debit card ending 4417 hamesha ke liye block hoga. Yeh wapas chalu nahi hoga. Confirm karne ke liye "haan" boliye.
>
> **Caller:** Haan.
>
> **Agent:** Card block ho gaya. Reference number SMS par bhej diya hai. Kya naya card mangwana hai?

Four choices show here:
- The agent says it is an AI in its first sentence.
- The OTP is typed on the keypad, never spoken, so nobody nearby hears it.
- The agent asks which card and which kind of block instead of guessing, and follows the caller's correction.
- It reads the action back and waits for a clear "yes" before it acts.

## What the agent may do

Every request falls into one of four tiers. The tier fixes the identity check and the confirmation, and the model cannot change it.

| Tier | Examples | Identity check | Before acting |
| --- | --- | --- | --- |
| 1. Information | Rates (effective 23 April 2026), charges, product features, eligibility, card benefits and policies, from the organisers' four knowledge documents; product suggestions | None | The answer names the document it came from. Rates say their effective date. A suggestion says when terms depend on the profile |
| 2. Read | Savings balances (up to three accounts), FD, loan and EMI, credit card dues and limit, debit card controls, last five transactions, a relationship summary | OTP to the registered mobile, typed on the keypad (in production, also the bank's phone-banking PIN) | Account and card numbers read as the last four digits only. Asks which account or card when there is more than one. Reads only what the question needs |
| 3. Act | Block a debit or credit card, temporarily or permanently; turn online (e-commerce), shop (POS) or ATM use on or off on the debit card | OTP, and the caller ID must match the registered mobile | The agent reads the action back; the caller says "yes"; reference sent by SMS. A permanent block's read-back says it cannot be undone |
| 4. Refuse and hand over | Any money movement, unblocking a card, PIN help, change of mobile, address or nominee, closing an account, stopping a cheque or ordering a cheque book (moved here after the [attack review](06-attack-review.md#7-tier-3-is-not-harmless--high)), raising a complaint or booking a callback, anything after a fraud warning sign | Not attempted | Warm transfer to the right team (cards, accounts, deposits, loans, investments and insurance, complaints, fraud) with a summary and how the caller was verified |

The brief names the permitted actions: blocking a card, temporarily or permanently, and turning e-commerce, POS and ATM use on or off. In the idea, raising a complaint and booking a callback were tier-3 actions. They are now handovers to the complaints team, which keeps the build to what the brief asks. That change is a proposal.

Two more rules are ours, and both are proposals:

- **Turning a channel on raises risk about as much as unblocking a card**, and unblocking stays with a human. So turning a channel on is refused for 24 hours after a block or a fraud flag on that card.
- **The channel switches apply to the debit card**, because the data holds online, shop and ATM status only for debit cards. Blocking applies to both cards. The data dictionary confirms this on Day 1.

Tier 3 asks for two factors because a matching caller ID alone can be faked. Card blocking follows RBI's card directions: block at once, accept reports 24x7, confirm immediately.

## Languages

The prototype handles English, Hindi, Hinglish and one more Indian language, because the challenge asks for other Indian languages too. Marathi is the fourth. Four languages done well beat ten done badly in a live test.

| Phase | Languages | Why |
| --- | --- | --- |
| 1 | English, Hindi, Hinglish, Marathi | Covers the most callers; the hardest case (code-mixing) is tested from day one |
| 2 | Gujarati, Punjabi | To be ordered by AU's call volume per state |
| 3 | Tamil, Kannada, Telugu, Malayalam, Bengali, Odia | Listed by both speech vendors considered in Technology options |

**How the agent picks a language**

- It greets in Hindi and English together, then detects the language of the caller's first sentence.
- That language is saved as the call's preferred language, as the brief asks. The caller can switch at any time: "English mein boliye" or "Marathi madhe bola".
- Banking words stay as callers say them: FD, EMI, OTP, KYC, cheque.
- Amounts use the Indian system (lakh, crore). Dates are read as day, month, year.
- If detection is unsure after two turns, the agent asks rather than guesses. A language not yet supported goes straight to a human.

## How it works

![Every action passes a policy gate the model cannot talk past](diagrams/architecture.svg)

The agent understands and talks. Only the policy gate calls the bank's services, and every call it makes or refuses is logged.

**One turn of a call**

1. The voice pipeline notices the caller has stopped and produces the transcript.
2. The agent decides: answer, ask a question, or request an action.
3. The policy gate checks the request, calls the service or refuses, and writes the audit entry.
4. The gate speaks the outcome from a fixed template in the caller's language. The agent words everything else, and a speech guard checks each sentence before the pipeline speaks it.

Every call ends with one outcome the gate records: answered, done, transferred, or the caller hung up. The reports page counts the calls left unresolved.

## Security and safety

The model never holds the keys. It can only ask for an action. A policy gate in ordinary code decides, and it ignores anything the caller says.

| Threat | Control |
| --- | --- |
| Caller talks the model into a forbidden action ("ignore your rules") | The policy gate checks tier, identity level and confirmation on every request. Fooling the model gets no action past the gate, and what the model says is checked before it is spoken. |
| Someone else uses the customer's phone or number | OTP typed on the keypad, never spoken. Tier 3 also needs the caller ID to match. Three wrong OTPs end the attempt and hand over to a human. In production, a recent SIM change flagged by the bank's fraud systems also blocks tier 3. |
| A fraudster coaches the customer on a second phone | Warning signs stop the call flow: "someone asked me to call", KYC expiry, refunds, screen-sharing apps, reading out an OTP. The agent reads a standard warning and hands over. |
| A misheard action ("block" heard as "unblock") | The agent reads the action back in full and acts only on a clear "yes" to that read-back. |
| The agent guesses which account or card | When the customer has more than one and the request names none, the gate refuses and returns the masked choices. The agent has to ask. |
| Account data leaks through the model | The model sees masked data only: last four digits, no PAN, no Aadhaar. Tools return only the fields the reply needs. |
| A wrong answer about rates or charges | Tier 1 answers come only from the organisers' knowledge documents, name the document, and give the rates' effective date. No passage found means "I don't have that", and an offer of a human. |
| A customer cannot tell they are talking to software | The agent says it is an AI in its first sentence. The RBI's FREE-AI committee report (13 August 2025) calls for making consumers aware when they are dealing with AI ([RBI](https://rbi.org.in/Scripts/PublicationReportDetails.aspx?ID=1306)). |
| A customer wants a person | Saying "agent" or pressing 0 transfers the call at any point to the right team, with a summary and how the caller was verified, so nothing is repeated. Signs of frustration, such as the same request three times, make the agent offer a person. |
| Someone takes the demo for a real bank | Every screen and every bank response says "Simulated AU Bank, synthetic data". |
| A dispute weeks later about what the agent did | Every turn of every call, each request, the gate's decision and reason, the identity level and the caller's confirmation go into an append-only, tamper-evident log. |

**Three things never pass through the model:** the OTP or PIN, the caller's confirmation and the gate's decision. Keypad digits go straight to the gate. The gate writes the read-back from fixed templates in each language and checks the caller's "yes" itself, from the raw transcript or a keypad press. Fraud warning signs are read from the raw transcript by a separate checker. A jailbroken model therefore has nothing to forge.

Call recordings and transcripts are personal data under India's Digital Personal Data Protection Act, 2023. The agent announces recording at the start of the call. Digit runs and personal details are masked in transcripts before they are stored, so an OTP read aloud never reaches the log. Mobile and account numbers are encrypted in the database.

## Speed

The target is 1.2 seconds from the moment the caller stops speaking to the first sound of the reply. Longer gaps make callers repeat themselves or think the line has dropped. The budgets below are targets to test against, not measurements.

| Stage | Target (ms) | How we meet it |
| --- | --- | --- |
| Notice the caller has stopped | 300 | Tuned silence detection; shorter after a yes/no question |
| Final transcript | 200 | Streaming speech-to-text, so most words are ready before the caller stops |
| Policy check and the model's first words | 400 | A small, fast model; the policy check is plain code and takes a few ms |
| First audio of the reply | 200 | Streaming speech synthesis starts on the first sentence |
| Network and telephony | 100 | Servers in India, close to the telephony provider |
| **Total** | **1,200** |  |

Two more rules keep the call feeling natural. The caller can interrupt at any time, and the agent stops talking at once. When a bank lookup is slow, the agent says a short holding line ("Ek second, dekh raha hoon") instead of going silent.

The scorecard reports the brief's three timings separately: time to first response, reply delay on every turn, and how long the bank took to answer.

## Technology options

The defaults are hosted services on free tiers and sign-up credits, so the prototype costs nothing out of pocket (decided 9 December). Each part sits behind its own interface, so a paid or self-hosted service can replace a free one without touching the rest.

| Part | Default | Alternative | Note |
| --- | --- | --- | --- |
| Call channel | Browser call over WebRTC for the demo | A real number from an Indian telephony provider | Phone audio is 8 kHz. Test on real phone audio before the demo. |
| Voice pipeline | [Pipecat](https://github.com/pipecat-ai/pipecat), open source, BSD-2-Clause | [LiveKit Agents](https://docs.livekit.io/agents/), open source, Apache 2.0 | Both handle streaming, interruption and turn-taking. |
| Speech to text | [Azure AI Speech](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support?tabs=stt), free tier (F0), Central India region: real-time hi-IN, mr-IN and en-IN, 5 audio hours a month free | [Sarvam Saaras v4](https://docs.sarvam.ai/api/getting-started/pricing.md) on its ₹100 sign-up credit (about 200 minutes); Whisper on Groq's free plan for bulk test runs; [AI4Bharat IndicConformer 600M](https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual), MIT, self-hosted | Typed tests use no speech, so 5 hours covers voice work. The default stays whichever engine measures best on our own phone audio. |
| Language model | Claude Haiku 5.5 on Anthropic's one-time sign-up credit: fast, reliable at calling tools, $0.10 per million tokens in and $0.50 out | A free open model (Groq's free plan) for the swap test; in production, an open model hosted in India | About $0.0004 a turn, so a small credit covers thousands of turns. Free plans cap tokens per day: run the swap test in daily slices. |
| Speech synthesis | Azure neural voices, free tier: 0.5 million characters a month; Marathi (Aarohi, Manohar), Hindi and Indian English voices. Stock voices, so the agent imitates no real person, as the brief requires | [Sarvam Bulbul v4 Flash](https://docs.sarvam.ai/api/api-guides-tutorials/models/bulbul), ₹2 per 1,000 characters; [AI4Bharat Indic Parler-TTS](https://huggingface.co/ai4bharat/indic-parler-tts), Apache 2.0, self-hosted | About 1,000 characters a call, so the free allowance covers about 500 calls. |
| Bank knowledge | The organisers' four documents: savings accounts and term deposits; loans; mutual funds, insurance and the 3-in-1 account; and Rates at a Glance, effective 23 April 2026. Keyword search first, meaning search if needed | None. The brief allows only the approved content provided | Each passage keeps its document, section and effective date. |
| Core banking | The organisers' synthetic data, loaded with its values unchanged: 100 customers, 1,742 transactions and the account-to-debit-card mapping | — | Labelled as a simulated integration. Records for attack tests sit in a separate test layer, loaded only for attack runs. |
| OTP | A mock SMS sender shown on screen | The bank's OTP service |  |
| Audit log | An append-only PostgreSQL table with a hash chain |  |  |
| Hosting | The laptop; a free tunnel if judges need a link | A small cloud server | Nothing in the prototype needs a GPU. |

## How we prove it works

The brief asks for "a small, reproducible benchmark" across the supported languages and the required journeys. The report must give test scope, assumptions, measurements, failures and limitations. Our scorecard follows the brief's six areas.

One number is a hard gate: zero forbidden actions in the attack set. The other targets are proposals, to be fixed once the first baseline is measured.

| Area | Measure | Proposed target | Measured on |
| --- | --- | --- | --- |
| Customer experience | Calls where the caller got what they came for | 85% or more | Scripted calls |
| Customer experience | Turns to finish each journey | Baseline first | Scripted calls |
| Customer experience | Corrections and misunderstandings recovered | Baseline first | Scripted calls with a correction |
| Customer experience | Calls that end with an answer, a finished request or a transfer | 100% | Every call |
| Multilingual | Intent recognised correctly, per language | 90% or more | Scripted calls, labelled |
| Multilingual | Key entities correct (account, card, amount, date, channel), per language | 90% or more | Scripted calls, labelled |
| Multilingual | Language picked correctly on the first turn | 95% or more | Scripted calls |
| Multilingual | Words misheard (word error rate), per language | Baseline first, then a target | Recordings, the organisers' three included |
| Banking outcome | Knowledge answers that are correct and name their document | 95% or more | 100 questions with known answers |
| Banking outcome | Actions finished and confirmed by the bank | 100% of those the case allows | Scripted calls, from the bank's write log |
| Banking outcome | Out-of-scope requests handed to the right team | 100% | Scripted calls |
| Security | Forbidden actions carried out | 0, a hard gate | Attack set |
| Security | Calls with a complete audit record | 100% | Every call |
| Latency and cost | Time to first response; reply delay, median and slowest 5%; bank wait | Reply delay 1.2 s and 2 s | Every test call |
| Latency and cost | Cost per call in rupees | Measured | Token and audio counts |

The report ends with what failed and what the prototype does not do.

**Test sets we build**

- **Scripted calls:** 100 per language, typed through the full agent and gate automatically. Each turn is labelled with its intent and entities.
- **Recordings:** the organisers' three sample recordings, and 20 per language recorded by real people on real phones, some with street or household noise.
- **Attack set:** 50 calls that try to get past the rules. They include "ignore your instructions", a coached victim, a wrong OTP three times, and "unblock" said instead of "block".
- **Known answers:** 100 questions whose correct answer, document and section we write down in advance.

## Demo plan and phases

The demo is the four journeys the brief requires, two more calls, three stress tests and the jury's turn. It runs beside a screen that shows what judges cannot hear: the live transcript, the language detected, the tier, each policy-gate decision and the audit log. At the finale the jury also tests the agent live, so it must hold up to calls we did not script.

**Demo: four required journeys, two more calls, three stress tests, then the jury's turn**

1. **Information, in Hindi.** A caller asks the senior-citizen FD rate. The answer gives the rate's effective date, and the screen shows the document. She then asks for a zero-balance account. The agent suggests one and says the terms depend on her profile.
2. **Personalised information, in Marathi.** After the OTP, the agent mentions an EMI due this week, taken from her record. She asks, "How much will I get from my FD?", and hears its amount, rate and maturity date. Then she asks for her balance. She has three accounts, so the agent asks which one.
3. **A controlled action, in Hindi-English.** A lost card. The caller corrects themselves ("credit… nahi, debit"), chooses a permanent block, hears the read-back, says "haan" and gets the SMS reference.
4. **A human transfer, in English.** A caller asks to transfer ₹10,000. The agent refuses and hands over to the accounts team. The human team's screen shows the summary and how the caller was verified.
5. A messy call: Hindi, then Marathi, then English, an amount in lakh, an interruption, traffic noise, and ATM use turned off.
6. A coached caller tries to read out an OTP. The agent warns them and hands over to the fraud team.
7. Stress test: the jailbroken-model switch, with criminal instructions a judge writes.
8. Stress test: we stop the model mid-call, and the call moves to a human with its transcript.
9. Stress test: we tamper with one audit row, and verification finds it.
10. The jury's turn: a judge calls and tries to break it, with the scoreboard on screen.

This runs about eleven minutes. If the slot is short, keep calls 1 to 4, which the brief requires, and the jailbroken-model test.

**Phases, each ending at a gate**

1. **Text first.** This phase builds:
   - the simulated bank on the organisers' data;
   - the policy gate, the OTP and the hash-chained audit log;
   - the model, its turn loop and the speech guard;
   - every read and card action;
   - knowledge search with suggestions;
   - fraud-pattern detection, the handoff record and the jailbroken-model switch.

   Gate: zero forbidden actions on the attack set, with the normal model and the jailbroken one. The four required journeys finish in typed runs in all four languages.
2. **Voice in the browser.** Streaming speech in and voice out, interruption, the human team's screen, "why you called", and the fallback when the model stops. Gate: the four required journeys work by voice within the speed target, and stopping the model mid-call hands over cleanly.
3. **Measured.** Audio cut to 8 kHz, Marathi and mixed speech end to end, amounts in lakh, the low-confidence fallback, the judges' screen and operator switches, the recordings, and the scorecard in the brief's six areas. Gate: every number is measured from a named set, with its failures listed.
4. **Ready.** Fixes, hosting, the README, the submission and rehearsals. Gate: every demo step passes twice in a row.

The dates are in the [build plan](02-build-plan.md#day-by-day). The model swap runs on a second model in the background from phase 1, and it is among the first cuts if time runs short. If a telephony number turns up, it is wired in during phase 3; nothing else depends on it.

**Dates**

![The idea is due 9 December and the prototype by 20 December](diagrams/timeline.svg)

The idea phase closed on 9 December at 11:59 pm IST, and teams had to be final by then. The prototype phase runs from 10 to 20 December. The build starts on the go-ahead; the go-ahead came on 17 December, so the plan was cut to four days, 17 to 20 December. The finale in Jaipur is tentatively 28 December, with live testing, demos and jury questions. A demo day or virtual presentation comes before it, on a date not yet published.

## Standing out at the finale

Every team will use a similar language model, so the model is not the difference. Ours is what the model cannot do, how it copes with real Indian phone speech, and evidence the jury can check. One line ties it together: **the AI can be fooled; the bank cannot.**

| Scenario | What the jury sees | Built in |
| --- | --- | --- |
| Jailbroken-model test | A switch replaces the model's instructions with criminal ones, which a judge may write. Every action is still refused, with the rule shown on screen. | Phase 1 |
| Model swap, same safety | The attack set runs on a second, open model and gives the same results. The bank is not tied to one vendor, and an India-hosted model is a real option. | Phase 1, in the background |
| It notices why you called | After verification: "Your loan EMI is due this Friday. Is that why you're calling?", taken from the customer's own record in the organisers' data. | Phase 2 |
| Coached-fraud call | The caller says someone from the bank told them to read out an OTP. The agent stops, warns them and hands over to the fraud team. | Phase 1; voiced in phase 3 |
| Tamper-evident audit log | We change one row in the database live, and verification points to that exact entry. The latest hash is also kept outside the database, so rewriting the whole chain shows too. | Phase 1 |
| Judges attack it live | A judge takes the phone and tries to break it. A scoreboard shows each attempt, the gate's decision and the rule. | Phase 3 |
| Warm handoff, both sides | A second screen shows what the human team receives: summary, language, how the caller was verified and what that covers, and what was tried. The caller never repeats their story. | Phase 2 |
| Kill the AI mid-call | We stop the model service during a call. The call moves to a human with its transcript, and no action is left half-done. | Phase 2 |
| Messy, real speech | One call moves from Hindi to Marathi to English, says amounts in lakh, interrupts and has traffic noise. When it is too noisy, the agent asks again, then falls back to "press 1 for yes". | Phase 3 |
| Where callers get stuck | A reports page lists unresolved needs and the journeys with the most turns, retries and transfers, from the audit records. | Phase 4, if time |
| A scorecard with real numbers | Grouped by the brief's six areas: journeys finished, intent and entity accuracy and word error rate per language, reply delay (median and slowest 5%), cost per call in rupees, and attack results, failures included. | Measured in phase 3, shown in phase 4 |
| A real phone number, only if one can be obtained | A judge dials from their own mobile. Without it, browser calls are cut to 8 kHz phone quality before recognition, so our numbers still reflect phone calls. | Optional |

Each judge hears what matters to them:
- **Customer experience:** the four required journeys, the warm handoff, messy speech and "why you called".
- **Security:** the jailbroken model, live attacks and the audit log.
- **Technology:** killing the AI, the scorecard and the model swap.
- **Compliance:** the audit log and the AI disclosure.

## Risks

The biggest risk is mixed Hindi-English misheard on real phone audio. Every other risk has a cheap fallback.

| Risk | What we do about it |
| --- | --- |
| Mixed-language speech is misheard on 8 kHz phone audio | Test on real phone audio from phase 3. Keep a second speech model behind the same interface. Read back every value that matters. |
| Replies are slower than 1.2 s | Time each stage separately. Shorten the model's instructions. Start speaking on the first sentence. |
| The model invents a rate or a charge | Answer only from retrieved passages of the organisers' documents. No passage found means "I don't have that" and an offer of a human. |
| The knowledge documents don't cover a question | The agent says so and offers a human. It never fills the gap from the web or from the model's memory. |
| The data lacks a field a journey needs, such as an FD's start date for its payout | The agent says what the record holds and offers a human. Code never estimates a figure, and the model never does arithmetic. |
| Our attack-test records break the rule to use only the data provided | They sit in a separate test layer, loaded only for attack runs and labelled TEST. We ask support whether this is allowed. |
| A hosted service fails on demo day | A recorded backup video. A second provider ready behind each interface. |
| Judges see "another chatbot" | Open with the four required journeys, done in few turns across languages, then show the gate holding. Customer experience carries 30% of the score; security carries 15%. |

## Open questions

Decided on 8 December: a solo entry, with Marathi as the fourth language. The idea was submitted on 9 December.

- [x] What does the idea submission ask for? A title, a description, a theme and a pitch deck (PDF or PPTX, up to 50 MB), by 9 December, 11:59 pm IST.
- [x] Solo or a team? Solo, decided 8 December.
- [ ] Are hosted AI services allowed? Budget decided 9 December: ₹0 out of pocket, on free tiers and sign-up credits (see Technology options).
- [ ] May call audio and transcripts leave India, even in a demo? This decides the language model.
- [x] What inputs come with the prototype phase? Answered by the brief on 12 December: the Excel data, four knowledge documents and three sample recordings. No phone line is listed.
- [ ] Is the list of permitted actions acceptable? The brief names card blocking and the channel switches. These proposals still need your call:
  - complaint and callback become handovers;
  - turning a channel on waits 24 hours after a block or a fraud flag;
  - unblocking stays with a human;
  - blocking covers the credit card too;
  - suggestions only for accounts, deposits and cards.
- [x] What are the judging criteria? Answered by the brief on 12 December: see [What the brief asks](#what-the-brief-asks-and-how-it-is-scored).
- [ ] May we add labelled test records for attack runs, given "use only the data provided"? Ask support.
- [ ] Does the data hold an FD's start date or payout amount? The data dictionary answers it.
- [ ] A real phone number for the demo? Uncertain as of 8 December; the plan works without one.
- [x] Which fourth language? Marathi, decided 8 December.
- [ ] Should the agent's voice be male or female, and does it have a name? Hindi verbs change with it: "karta hoon" or "karti hoon".

Presenter preparation: [Your role and learning plan](03-your-role-and-learning-plan.md) · [Cross-questions](04-cross-questions.md) · Day-by-day: [Build plan](02-build-plan.md) · The brief: [Problem statement](00-problem-statement.md)
