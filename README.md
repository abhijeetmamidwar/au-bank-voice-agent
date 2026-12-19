# AUreka voice agent: AU Bank hackathon, solo entry

A multilingual inbound voice agent for AU Small Finance Bank's AUreka hackathon (HackerEarth), theme
*Multilingual Inbound Voice Agent Challenge*. It speaks English, Hindi, Hinglish and Marathi. The core idea is that
the AI talks and fixed rules decide.

**Private.** Everything for this entry lives in this folder and its private repository,
`abhijeetmamidwar/au-bank-voice-agent`. Nothing is published or shared.

**Status, 18 December 2026:** the build is running end to end in a browser: call page, judges' screen, human-team
page and a simulated customer phone, in four containers. 52 tests pass and the attack set holds 19 of 19 against a
scripted misbehaving model. The live model, Azure speech and the organisers' data have not been tried yet; see
[docs/07-build-notes.md](docs/07-build-notes.md) for exactly what is tested and what is not.

**Run it:** `make test`, `make up`, then open http://localhost:27871 (call) and http://localhost:27873 (judges).

## What is here

| Path | What it is |
|---|---|
| [docs/00-problem-statement.md](docs/00-problem-statement.md) | The organisers' brief, word for word: tasks, inputs, required journeys, scoring |
| [docs/01-design.md](docs/01-design.md) | The design proposal, checked against the brief |
| [docs/02-build-plan.md](docs/02-build-plan.md) | Prototype build plan: architecture, gate rules, test sets, day by day from 17 to 28 December |
| [docs/03-your-role-and-learning-plan.md](docs/03-your-role-and-learning-plan.md) | What you build, what you learn, how you present |
| [docs/04-cross-questions.md](docs/04-cross-questions.md) | Jury questions with sourced answers, and what to check before presenting |
| [docs/05-idea-submission.md](docs/05-idea-submission.md) | The idea-form text, ready to paste |
| [docs/07-build-notes.md](docs/07-build-notes.md) | What was built, how it differs from the plan, what is tested and what is not |
| [docs/aureka-demo.mp4](docs/aureka-demo.mp4) | The 5-minute demo video (real engine and rules; scripted model and system voices) |
| [demo/README.md](demo/README.md) | The recorded demo: how it is made, and what in it is real and what is a stand-in |
| [docs/06-attack-review.md](docs/06-attack-review.md) | The design attacked as a breaker would, with fixes and new attack-set cases |
| `docs/AUreka-voice-agent-idea-deck.pdf` | The 13-slide idea deck to upload; the `.pptx` beside it is the same deck |
| `data/organisers/` | The organisers' Excel, knowledge documents and recordings. Git ignores it |
| [docs/diagrams/](docs/diagrams/) | The architecture and timeline pictures used in the design |
| [deck/](deck/README.md) | The source that builds the deck |

## Dates

| When | What |
|---|---|
| 9 December, 11:59 pm IST | Idea submission closes |
| 10 to 20 December | Prototype phase |
| Not yet announced | Demo day or virtual presentation |
| 28 December, tentative | Finale in Jaipur: live testing, demos, jury questions |
