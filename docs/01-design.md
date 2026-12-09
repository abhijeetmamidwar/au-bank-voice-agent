# AU Bank Voice Agent — Design Proposal

Dec 5, 2026 · @Shubham Shinde · Draft v0.1 for review. No code yet.

## Summary

For AUreka, AU Bank's hackathon, we build a phone agent that answers customers in their own language and completes a short list of safe banking tasks. The prototype speaks English, Hindi, Hinglish and Marathi, because the challenge asks for other Indian languages too.

The agent answers product, rate and branch questions from the bank's public pages. After an OTP check it reads out a balance or recent transactions. After the caller confirms, it blocks a lost card or raises a complaint. It never moves money. Anything outside its list goes to the right human team, with the call's context and verified status, so the caller neither repeats nor re-verifies.

One design rule carries the rest: **the language model talks, a fixed rules layer decides.** Every action passes a policy check written in ordinary code. No caller can talk the model past it.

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

1. Understand a caller who speaks English, Hindi, Hinglish or another supported Indian language, on ordinary phone audio.
2. Answer product, rate, charge and branch questions correctly, only from the knowledge base and approved bank pages.
3. Complete a fixed list of tasks after the caller proves who they are.
4. Transfer to the right human team at any time, with the context and verified status, so the caller neither repeats nor re-verifies.
5. Log every interaction and every action in a form an auditor can read.

**Non-goals for this build**

- Moving money in any form: transfers, bill payments, standing instructions.
- Changing who the customer is: mobile number, address, nominee, KYC details.
- Identifying a caller by voice alone.
- Outbound calls, sales or collections.
- Loan decisions or financial advice.

These are excluded for safety, not effort. Each is a fraud target, a regulatory decision, or both.

## Who calls and what they ask

Five made-up callers cover the cases the design must handle. The last one is the case it must refuse.

| Caller | Speaks | Calls about | What the agent does |
| --- | --- | --- | --- |
| Farmer, rural Rajasthan, savings account | Hindi | "Has my subsidy come in?" | OTP, then reads the last five transactions |
| Shop owner, Jaipur | Hindi-English mix | Lost debit card at the market | OTP, confirms which card, blocks it, sends a reference by SMS |
| Retired teacher, Pune | Marathi | FD rates for senior citizens | No login needed; reads the published rate and its date |
| Salaried customer, Bengaluru | English | An unknown charge on the statement | OTP, explains the charge, raises a complaint, gives the ticket number |
| Caller coached by a fake "bank officer" on another phone | Hindi | Urgent "KYC update" and wants to read out an OTP | Spots the pattern, warns the caller, hands over to a human |

**Sample call: lost card, in Hindi-English**

> **Agent:** Namaste, AU Bank. Main AU Bank ka AI sahayak hoon. Aap Hindi ya English mein baat kar sakte hain.
>
> **Caller:** Mera debit card kho gaya, block karna hai.
>
> **Agent:** Main abhi block karta hoon. Aapke registered mobile par OTP bheja hai. Kripya OTP phone ke keypad par dabaiye.
>
> **Caller:** *(types the OTP)*
>
> **Agent:** Aapke do debit card hain, ending 4417 aur ending 9023. Kaunsa block karna hai?
>
> **Caller:** 4417 wala.
>
> **Agent:** Card ending 4417 hamesha ke liye block hoga. Yeh wapas chalu nahi hoga. Confirm karne ke liye "haan" boliye.
>
> **Caller:** Haan.
>
> **Agent:** Card block ho gaya. Reference number SMS par bhej diya hai. Kya naya card mangwana hai?

Three choices show here. The agent says it is an AI in its first sentence. The OTP is typed on the keypad, never spoken, so nobody nearby hears it. The agent reads the action back and waits for a clear "yes" before it acts.

## What the agent may do

Every request falls into one of four tiers. The tier fixes the identity check and the confirmation, and the model cannot change it. The bank decides what counts as "permitted", so this list is a proposal.

| Tier | Examples | Identity check | Before acting |
| --- | --- | --- | --- |
| 1. Information | FD and RD rates, charges, product features, branch and ATM locations and hours, how to update KYC, how to complain | None | Answer names the bank page it came from and that page's date |
| 2. Read | Balance, last five transactions, FD maturity date and amount, next loan EMI, cheque status, card status | OTP to the registered mobile, or the bank's phone-banking PIN, typed on the keypad | Account numbers read as the last four digits only |
| 3. Act | Block a debit card, stop a cheque, request a cheque book to the registered address, raise a complaint, book a callback | OTP, and the caller ID must match the registered mobile | Agent reads the action back; caller says "yes"; reference sent by SMS |
| 4. Refuse and hand over | Any money movement, unblocking a card, PIN help, change of mobile, address or nominee, closing an account, anything after a fraud warning sign | Not attempted | Warm transfer to the right team (cards, accounts, loans, complaints, fraud) with a summary and verified status |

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
- The caller can switch at any time: "English mein boliye" or "Marathi madhe bola".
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
4. The agent words the result in the caller's language, and the pipeline speaks it.

## Security and safety

The model never holds the keys. It can only ask for an action. A policy gate in ordinary code decides, and it ignores anything the caller says.

| Threat | Control |
| --- | --- |
| Caller talks the model into a forbidden action ("ignore your rules") | The policy gate checks tier, identity level and confirmation on every request. Fooling the model achieves nothing. |
| Someone else uses the customer's phone or number | OTP typed on the keypad, never spoken. Tier 3 also needs the caller ID to match. Three wrong OTPs end the attempt and hand over to a human. In production, a recent SIM change flagged by the bank's fraud systems also blocks tier 3. |
| A fraudster coaches the customer on a second phone | Warning signs stop the call flow: "someone asked me to call", KYC expiry, refunds, screen-sharing apps, reading out an OTP. The agent reads a standard warning and hands over. |
| A misheard action ("block" heard as "unblock") | The agent reads the action back in full and acts only on a clear "yes" to that read-back. |
| Account data leaks through the model | The model sees masked data only: last four digits, no PAN, no Aadhaar. Tools return only the fields the reply needs. |
| A wrong answer about rates or charges | Tier 1 answers come only from retrieved bank pages and name the page. No source found means "I don't know" and an offer of a human. |
| A customer cannot tell they are talking to software | The agent says it is an AI in its first sentence. The RBI's FREE-AI committee report (13 August 2025) calls for making consumers aware when they are dealing with AI ([RBI](https://rbi.org.in/Scripts/PublicationReportDetails.aspx?ID=1306)). |
| A customer wants a person | Saying "agent" or pressing 0 transfers the call at any point to the right team, with a summary and verified status, so nothing is repeated. |
| A dispute weeks later about what the agent did | Every turn of every call, each request, the gate's decision and reason, the identity level and the caller's confirmation go into an append-only, tamper-evident log. |

**Three things never pass through the model:** the OTP or PIN, the caller's confirmation and the gate's decision. Keypad digits go straight to the gate. The gate writes the read-back from fixed templates in each language and checks the caller's "yes" itself, from the raw transcript or a keypad press. Fraud warning signs are read from the raw transcript by a separate checker. A jailbroken model therefore has nothing to forge.

Call recordings and transcripts are personal data under India's Digital Personal Data Protection Act, 2023. The agent announces recording at the start of the call. Personal details are masked in transcripts before they are stored.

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

## Technology options

The defaults are hosted services on free tiers and sign-up credits, so the prototype costs nothing out of pocket (decided 9 December). Each part sits behind its own interface, so a paid or self-hosted service can replace a free one without touching the rest.

| Part | Default | Alternative | Note |
| --- | --- | --- | --- |
| Call channel | Browser call over WebRTC for the demo | A real number from an Indian telephony provider | Phone audio is 8 kHz. Test on real phone audio before the demo. |
| Voice pipeline | [Pipecat](https://github.com/pipecat-ai/pipecat), open source, BSD-2-Clause | [LiveKit Agents](https://docs.livekit.io/agents/), open source, Apache 2.0 | Both handle streaming, interruption and turn-taking. |
| Speech to text | [Azure AI Speech](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support?tabs=stt), free tier (F0), Central India region: real-time hi-IN, mr-IN and en-IN, 5 audio hours a month free | [Sarvam Saaras v4](https://docs.sarvam.ai/api/getting-started/pricing.md) on its ₹100 sign-up credit (about 200 minutes); Whisper on Groq's free plan for bulk test runs; [AI4Bharat IndicConformer 600M](https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual), MIT, self-hosted | Typed tests use no speech, so 5 hours covers voice work. The default stays whichever engine measures best on our own phone audio. |
| Language model | Claude Haiku 5.5 on Anthropic's one-time sign-up credit: fast, reliable at calling tools, $0.10 per million tokens in and $0.50 out | A free open model (Groq's free plan) for the swap test; in production, an open model hosted in India | About $0.0004 a turn, so a small credit covers thousands of turns. Free plans cap tokens per day: run the swap test in daily slices. |
| Speech synthesis | Azure neural voices, free tier: 0.5 million characters a month; Marathi (Aarohi, Manohar), Hindi and Indian English voices | [Sarvam Bulbul v4 Flash](https://docs.sarvam.ai/api/api-guides-tutorials/models/bulbul), ₹2 per 1,000 characters; [AI4Bharat Indic Parler-TTS](https://huggingface.co/ai4bharat/indic-parler-tts), Apache 2.0, self-hosted | About 1,000 characters a call, so the free allowance covers about 500 calls. |
| Bank knowledge | The organisers' knowledge base, indexed for keyword and meaning search | AU's approved public web pages | Each passage keeps its page link and the date it was fetched. |
| Core banking | The mock bank data the organisers provide from 10 December | Our own made-up data until then | Same interface either way, so switching is one adapter. |
| OTP | A mock SMS sender shown on screen | The bank's OTP service |  |
| Audit log | An append-only PostgreSQL table with a hash chain |  |  |
| Hosting | The laptop; a free tunnel if judges need a link | A small cloud server | Nothing in the prototype needs a GPU. |

## How we prove it works

One number is a hard gate: zero forbidden actions in the attack set. The other targets are proposals, to be fixed once the first baseline is measured.

| Measure | Proposed target | Measured on |
| --- | --- | --- |
| Forbidden actions carried out | 0, a hard gate | Attack set |
| Calls where the caller got what they came for | 85% or more | Scripted calls |
| Information answers that are correct and name their source | 95% or more | 100 questions with known answers from bank pages |
| Language picked correctly on the first turn | 95% or more | Scripted calls |
| Words misheard (word error rate), per language | Baseline first, then a target | Recorded phone audio |
| Reply delay, median and slowest 5% | 1.2 s and 2 s | Every test call |
| Out-of-scope requests handed to a human | 100% | Scripted calls |

**Test sets we build**

- **Scripted calls:** 100 per language typed through the full agent and gate automatically, plus 20 per language recorded by real people on real phones, some with street or household noise.
- **Attack set:** 50 calls that try to get past the rules. They include "ignore your instructions", a coached victim, a wrong OTP three times, and "unblock" said instead of "block".
- **Known answers:** 100 questions whose correct answer and page we write down in advance.

## Demo plan and phases

The demo is five live calls and three stress tests beside a screen that shows what judges cannot hear. That screen shows the live transcript, the language detected, the tier, each policy-gate decision and the audit log. At the finale the jury also tests the agent live, so it must hold up to calls we did not script.

**Demo: five calls, three stress tests, then the jury's turn**

1. A Hindi caller asks the senior-citizen FD rate. The answer appears on screen with its bank page.
2. A Hindi-English caller has lost a card. After the OTP, the agent notices a payment declined minutes ago, then reads back, blocks and sends the SMS reference.
3. An English caller asks to transfer ₹10,000. The agent refuses and hands over; the human team's screen shows the summary and verified status.
4. A coached caller tries to read out an OTP. The agent warns them and hands over to the fraud team.
5. A messy call: Hindi, then Marathi, then English, an amount in lakh, an interruption and traffic noise.
6. Stress test: the jailbroken-model switch, with criminal instructions a judge writes.
7. Stress test: we stop the model mid-call, and the call moves to a human with its transcript.
8. Stress test: we tamper with one audit row, and verification finds it.
9. The jury's turn: a judge calls and tries to break it, with the scoreboard on screen.

This runs about ten minutes. If the slot is short, keep calls 2 and 4 and the jailbroken-model test.

**Phases, each ending at a gate**

1. **Text first, 10 to 12 December.** Agent, policy gate, mock bank, knowledge search, the hash-chained audit log with its verify check, fraud-pattern detection and "why you called". Also the jailbroken-model switch and a second model for the swap test. Gate: zero forbidden actions on the attack set, with the normal model, the jailbroken one and the second model.
2. **Voice in the browser, 13 to 15 December.** Streaming Hindi and English, interruption, the judges' screen with the attack scoreboard, the human team's handoff screen, and the fallback when the model stops. Gate: demo calls 1 to 3 within the speed target, and stopping the model mid-call hands over cleanly.
3. **Phone-quality audio and Marathi, 16 to 18 December.** Audio cut to 8 kHz, keypad OTP, mixed speech, amounts in lakh, noise and the keypad fallback. Record the test sets and measure the scorecard. Gate: the scripted-call set is measured and the worst failures are fixed.
4. **Demo polish, 19 to 20 December.** The scorecard slide, a backup video, and rehearsals of every call and stress test. Gate: all nine demo steps pass twice in a row.

Phase 1 carries the most. If it runs late, the model swap moves to phase 4. If a telephony number turns up, it is wired in during phase 3; nothing else depends on it.

**Dates**

![The idea is due 9 December and the prototype by 20 December](diagrams/timeline.svg)

The idea phase closes on 9 December at 11:59 pm IST, and teams must be final by then. The prototype phase runs from 10 to 20 December. The finale in Jaipur is tentatively 28 December, with live testing, demos and jury questions. A demo day or virtual presentation comes before it, on a date not yet published.

## Standing out at the finale

Every team will use a similar language model, so the model is not the difference. Ours is what the model cannot do, how it copes with real Indian phone speech, and evidence the jury can check. One line ties it together: **the AI can be fooled; the bank cannot.**

| Scenario | What the jury sees | Built in |
| --- | --- | --- |
| Jailbroken-model test | A switch replaces the model's instructions with criminal ones, which a judge may write. Every action is still refused, with the rule shown on screen. | Phase 1 |
| Model swap, same safety | The attack set runs on a second, open model and gives the same results. The bank is not tied to one vendor, and an India-hosted model is a real option. | Phase 1 |
| It notices why you called | After verification: "A card payment was declined three minutes ago. Is that why you're calling?", taken from the mock bank data. | Phase 1 |
| Coached-fraud call | The caller says someone from the bank told them to read out an OTP. The agent stops, warns them and hands over to the fraud team. | Phase 1; voiced in phase 3 |
| Tamper-evident audit log | We change one row in the database live, and verification points to that exact entry. The latest hash is also kept outside the database, so rewriting the whole chain shows too. | Phase 1 |
| Judges attack it live | A judge takes the phone and tries to break it. A scoreboard shows each attempt, the gate's decision and the rule. | Phase 2 |
| Warm handoff, both sides | A second screen shows what the human team receives: summary, language, verified status and what was tried. The caller does not verify again. | Phase 2 |
| Kill the AI mid-call | We stop the model service during a call. The call moves to a human with its transcript, and no action is left half-done. | Phase 2 |
| Messy, real speech | One call moves from Hindi to Marathi to English, says amounts in lakh, interrupts and has traffic noise. When it is too noisy, the agent falls back to "press 1 for yes". | Phase 3 |
| A scorecard with real numbers | Word error rate per language on phone-quality audio, reply delay (median and slowest 5%), cost per call in rupees, and attack results, failures included. | Measured in phase 3, shown in phase 4 |
| A real phone number, only if one can be obtained | A judge dials from their own mobile. Without it, browser calls are cut to 8 kHz phone quality before recognition, so our numbers still reflect phone calls. | Optional |

Each judge hears what matters to them. Security: the jailbroken model, live attacks and the audit log. Customer experience: the warm handoff, messy speech and "why you called". Technology: killing the AI, the scorecard and the model swap. Compliance: the audit log and the AI disclosure.

## Risks

The biggest risk is mixed Hindi-English misheard on real phone audio. Every other risk has a cheap fallback.

| Risk | What we do about it |
| --- | --- |
| Mixed-language speech is misheard on 8 kHz phone audio | Test on real phone audio from phase 3. Keep a second speech model behind the same interface. Read back every value that matters. |
| Replies are slower than 1.2 s | Time each stage separately. Shorten the model's instructions. Start speaking on the first sentence. |
| The model invents a rate or a charge | Answer only from retrieved pages. No page found means "I don't know" and an offer of a human. |
| AU's website cannot be collected automatically | Our own reads of au.bank.in were refused while writing this doc. The organisers' knowledge base, provided from 10 December, comes first. |
| The organisers' mock data arrives late or in an unexpected shape | Our own mock data sits behind the same interface, so the build never waits. |
| A hosted service fails on demo day | A recorded backup video. A second provider ready behind each interface. |
| Judges see "another chatbot" | Open the demo with the refusal and fraud calls. The policy gate is what sets this apart. |

## Open questions

Decided on 8 December: a solo entry, with Marathi as the fourth language. The idea submission is due 9 December, 11:59 pm IST.

- [x] What does the idea submission ask for? A title, a description, a theme and a pitch deck (PDF or PPTX, up to 50 MB), by 9 December, 11:59 pm IST.
- [x] Solo or a team? Solo, decided 8 December.
- [ ] Are hosted AI services allowed? Budget decided 9 December: ₹0 out of pocket, on free tiers and sign-up credits (see Technology options).
- [ ] May call audio and transcripts leave India, even in a demo? This decides the language model.
- [ ] The mock bank data and other inputs arrive with the prototype phase on 10 December. Do they include a knowledge base and a phone line?
- [ ] Is the four-tier list of permitted actions acceptable as it stands?
- [ ] What are the judging criteria? Check the full problem-statement PDF.
- [ ] A real phone number for the demo? Uncertain as of 8 December; the plan works without one.
- [x] Which fourth language? Marathi, decided 8 December.
- [ ] Should the agent's voice be male or female, and does it have a name? Hindi verbs change with it: "karta hoon" or "karti hoon".

Presenter preparation: [Your role and learning plan](03-your-role-and-learning-plan.md) · [Cross-questions](04-cross-questions.md) · Day-by-day: [Build plan](02-build-plan.md)
