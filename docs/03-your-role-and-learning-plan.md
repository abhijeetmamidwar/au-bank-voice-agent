# Your role and learning plan

## Where you fit

You are the architect and the main presenter. You build the trust layer yourself: the policy gate, the identity check, the audit log and the mock bank. Judges will push hardest there, and your past work already gives you depth in it.

The voice loop is new to you. You learn it by building the thinnest version that works, then improving it with Claude.

| Part | What you already bring | What you need to learn | Who builds |
| --- | --- | --- | --- |
| Policy gate and tiers | Regulated software where code refuses what policy has not allowed; ports and adapters | How a model calls tools; prompt injection | You |
| Identity check | An OTP login behind a provider interface, with a stub for development | Keypad (DTMF) input during a call; phone-banking PINs; SIM-swap risk | You |
| Audit log | A tamper-evident, hash-chained history | Nothing new: reuse the design | You |
| Mock bank | REST services on PostgreSQL | Banking basics: savings, FD, EMI, stop-cheque, RBI's card-blocking rules | You, with Claude |
| Voice loop | Offline Hindi speech pipelines: speech-to-text and voice synthesis | Real-time streaming, silence detection, interruption, the latency budget | Claude drafts, you take over |
| Languages | A bilingual Marathi-English portal, and the rules for what gets translated | Mixed-language speech; 8 kHz phone audio | You set the rules, Claude builds |
| Knowledge search |  | Retrieval basics: splitting pages, searching, citing the source | Claude drafts, you review |
| Evaluation | Scoring output with a panel of model judges | Word error rate; building an attack set | You |
| Regulation | Working inside a government rulebook | RBI's FREE-AI report, card directions, payment-data storage, outsourcing rules, DPDP Act | You, from the cross-questions file |

## How we work so you can explain every line

The aim is that no question finds a part of the system you have not touched.

1. Nothing goes into the demo that you cannot explain on a whiteboard in two minutes.
2. Claude writes code in small pieces. After each piece you explain it back in your own words, then Claude asks you the cross-questions for that part.
3. You write the policy gate's rules yourself. They answer about half of what judges will ask.
4. Every number said on stage is measured by us or quoted from a source in the cross-questions file.
5. Every "we don't know yet" has a prepared answer: what it depends on, and how we would find out.
6. You make the demo calls yourself in rehearsal, in Hindi and English, until nothing surprises you.

## Learning plan

You learn each topic in the phase that builds it, so every concept lands on code you have just written. Each phase ends with a check you must pass out loud.

| Phase | Learn | Read | Check, out loud |
| --- | --- | --- | --- |
| 1. Text first | How a model calls tools; prompt injection; retrieval and citing a source | [OWASP LLM01: Prompt Injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/); Claude walks you through tool calls on our own code | Why fooling the model cannot unblock a card. Show the attack-set result. |
| 2. Voice in the browser | Silence detection and turn-taking; streaming speech-to-text and synthesis; interruption; the latency budget | [Pipecat quickstart](https://docs.pipecat.ai/pipecat/get-started/quickstart); [Sarvam's Pipecat guide](https://docs.sarvam.ai/api/integration/build-voice-agent-with-pipecat); [Silero VAD](https://github.com/snakers4/silero-vad) | Draw one turn on a timeline and say where each millisecond goes. |
| 3. Phone audio | 8 kHz audio and mu-law encoding; keypad tones (DTMF); word error rate | [Sarvam realtime streaming](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/realtime-streaming); [Exotel AgentStream](https://exotel.com/products/agentstream-voice-streaming/) | Measure word error rate on ten recordings and explain the three worst errors. |
| 4. Rules and the story | RBI's AI report, card rules, payment-data storage, outsourcing; cost per call | [FREE-AI report](https://rbi.org.in/Scripts/PublicationReportDetails.aspx?ID=1306); [card directions, 2025](https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=13155); [payment data storage, 2018](https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=11244&Mode=0); [outsourcing directions, 2025](https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=13139) | Answer 20 random cross-questions, 30 seconds each, without notes. |

## The pitch

This is a solo entry, so you tell the story, run the demo and take the questions. The judges' screen follows each call by itself, so you can face the panel. The timings assume a ten-minute slot and move with the real one.

| Part | Minutes | What is said | Who |
| --- | --- | --- | --- |
| The caller | 1 | A farmer in Rajasthan for whom the phone is the bank | You |
| Live demo | 6 | The nine demo steps from the design file, or the short version: calls 2 and 4, the jailbroken model, the tamper check and a judge's turn | You; the screen follows the call by itself |
| Why it is safe | 1 | The diagram: the model asks, the gate acts | You |
| What we measured | 1 | Task success, reply delay, zero forbidden actions | You |
| What production needs | 0.5 | The bank's OTP or PIN service, sandbox APIs, an India-hosted model, the contact-centre link | You |
| Questions | rest | Answers from the cross-questions file | You |

If the slot is short, open with the jailbroken-model test and the fraud call. They show what other teams will not.

## Drills

Answers stick by saying them aloud, not by reading them. Ask Claude to start any of these drills.

- **Daily, 15 minutes:** Claude asks ten random cross-questions. You answer aloud in 30 seconds each. Weak answers get rewritten in the cross-questions file the same day.
- **At each phase gate:** you explain that phase's part on a whiteboard without notes, and Claude asks follow-ups until an answer runs out.
- **Two days before:** a mock panel. Claude plays a security head, a product head and a compliance officer, each pushing past the first answer.
- **The day before:** run all nine demo steps twice, then the backup video once.
