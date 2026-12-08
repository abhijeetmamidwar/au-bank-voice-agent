# Idea submission

The four fields of the AUreka idea-phase form, ready to paste. The form closes on 9 December 2026 at 11:59 pm IST.

**Title**

Safe-by-design multilingual voice agent: the AI talks, fixed rules decide

**Theme**

Multilingual Inbound Voice Agent Challenge

**Presentation**

Upload `AUreka-voice-agent-idea-deck.pdf` from the project's docs folder. The PDF looks the same on every machine; the .pptx beside it is the editable source.

**Description**

**The problem.** Customers who call AU Bank meet rigid IVR menus, verify themselves again after every transfer, and struggle most when they speak mixed or regional language. For many small-town customers, the phone is the bank.

**Our solution.** An inbound voice agent that holds a natural conversation in English, Hindi, Hinglish and Marathi. It answers product, rate and charge questions from the knowledge base and names its source. It reads customer details from the mock bank data once the caller is verified. It performs permitted actions, such as blocking a card, only after authentication and an explicit spoken "yes". It transfers to the right human team (cards, accounts, loans, complaints or fraud) with the call's context and verified status, so the caller never repeats or re-verifies. Every turn of every call is logged.

**What makes it different: the AI talks, fixed rules decide.** The language model understands and speaks, but it cannot act. Every action is a request to a policy gate written in plain code. The gate checks the request's tier, the caller's identity level and their confirmation, then calls the service or refuses. Prompt injection, a faked caller ID or a misheard word cannot get past it. Moving money, unblocking cards, PIN help and contact changes are not tools the agent has at all.

**Four tiers.**

1. Inform: no login; every answer names its source page.
2. Read: OTP or phone-banking PIN, typed on the keypad and never spoken.
3. Act: OTP, matching caller ID and a spoken "yes" after a full read-back; reference sent by SMS.
4. Refuse and transfer to the right team.

**Designed to the rulebook.** The agent says it is an AI in its first sentence and lets the caller reach a human at any time, as [RBI's FREE-AI committee report](https://rbi.org.in/Scripts/PublicationReportDetails.aspx?ID=1306) (August 2025) recommends. Card blocking is immediate, available 24x7 and confirmed at once, as [RBI's 2025 card directions](https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=13155) set out. Recordings, transcripts and logs stay in India. The audit log is hash-chained, so any tampering shows.

**How we will prove it.** Targets: zero forbidden actions across 50 attack calls (a hard gate), a reply within 1.2 seconds of the caller finishing, 85% or more of scripted calls resolved, and 95% or more of answers correct and cited. We will show failures as well as passes.

**At the finale: the AI can be fooled; the bank cannot.** A judge writes criminal instructions for the AI, and every action is still refused. Judges attack it live while a scoreboard shows each gate decision. We change one audit row in front of them and verification finds it. We switch the AI off mid-call and the caller reaches a person with the transcript. The human team receives the summary and verified status, so the caller is never checked twice.

**Stack.** Pipecat for the voice pipeline; Sarvam Saaras v4 speech-to-text for 8 kHz phone audio and Bulbul v4 voices; a fast language model behind an interface, swappable for one hosted in India; PostgreSQL for the audit log; the organisers' mock bank data.

**Plan.** 10 to 12 December: text agent and policy gate. 13 to 15 December: voice in the browser. 16 to 18 December: phone audio and Marathi. 19 to 20 December: polish and submit. Built to be tested live at the finale: try to break it.
