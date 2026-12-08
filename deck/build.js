// Builds the AUreka idea-phase deck. Run inside the aureka-deck-tools container.
const pptxgen = require("pptxgenjs");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const md = require("react-icons/md");
const { applyTheme } = require("./apply_theme.js");

const OUT = process.argv[2] || "/out/AUreka-voice-agent-idea-deck.pptx";

const THEME = {
  name: "AUreka Voice Agent",
  headFontFace: "Calibri",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1B1F3B", lt1: "FFFFFF", dk2: "2E3456", lt2: "F1F2F7",
    accent1: "F29E38", accent2: "2A9D8F", accent3: "E76F51",
    accent4: "5B54D6", accent5: "7C819C", accent6: "264653",
    hlink: "2A9D8F", folHlink: "5B54D6",
  },
};

const ICONS = ["MdPerson", "MdDialpad", "MdRepeat", "MdCallSplit", "MdTranslate", "MdRecordVoiceOver",
  "MdVpnKey", "MdPolicy", "MdSupportAgent", "MdMenuBook", "MdVisibility", "MdCreditCard", "MdBlock",
  "MdSmartToy", "MdPhoneInTalk", "MdWarning", "MdHearing", "MdLock", "MdFactCheck", "MdMic",
  "MdLeaderboard", "MdReceiptLong", "MdPowerSettingsNew"];

async function renderIcons(hex) {
  const out = {};
  for (const name of ICONS) {
    const Icon = md[name];
    if (!Icon) throw new Error(`missing icon ${name}`);
    const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(Icon, { size: 256, color: `#${hex}` }));
    const buf = await sharp(Buffer.from(svg)).resize(256, 256).png().toBuffer();
    out[name] = "image/png;base64," + buf.toString("base64");
  }
  return out;
}

async function main() {
  const white = await renderIcons("FFFFFF");
  const ink = await renderIcons(THEME.colors.dk1);

  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5 in
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  pres.title = "AUreka: Multilingual Inbound Voice Agent";
  pres.author = "Abhijeet Mamidwar";
  const C = pres.SchemeColor;
  const S = pres.ShapeType;

  // ---------- layouts ----------
  pres.defineSlideMaster({
    title: "DARK",
    background: { color: C.text1 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.7, y: 1.6, w: 8.2, h: 1.9, fontSize: 40, bold: true, align: "left", color: C.background1, valign: "bottom", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: 0.7, y: 3.75, w: 8.2, h: 1.3, fontSize: 18, align: "left", color: C.background2, valign: "top", margin: 0 }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "DARK_WIDE",
    background: { color: C.text1 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.7, y: 1.6, w: 11.9, h: 1.9, fontSize: 40, bold: true, align: "left", color: C.background1, valign: "bottom", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: 0.7, y: 3.75, w: 9.5, h: 1.3, fontSize: 18, align: "left", color: C.background2, valign: "top", margin: 0 }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "CONTENT",
    background: { color: C.background1 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.42, w: 12.13, h: 0.85, fontSize: 32, bold: true, color: C.text1, valign: "middle", margin: 0 }, text: "" } },
      { text: { text: "AUreka 2026 · Multilingual Inbound Voice Agent", options: { x: 0.6, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: C.accent5, margin: 0 } } },
    ],
    slideNumber: { x: 12.23, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: C.accent5, align: "right" },
  });

  // ---------- helpers ----------
  const tb = (slide, text, o) => slide.addText(text, Object.assign({ isTextBox: true, margin: 0, valign: "top", color: C.text1, fontSize: 15 }, o));
  const card = (slide, x, y, w, h, fill, name, line) => slide.addShape(S.roundRect, {
    x, y, w, h, rectRadius: 0.12, fill: { color: fill }, line: line ? { color: line, width: 1 } : { type: "none" }, objectName: name,
  });
  const circle = (slide, x, y, d, fill, name) => slide.addShape(S.ellipse, { x, y, w: d, h: d, fill: { color: fill }, line: { type: "none" }, objectName: name });
  const iconCircle = (slide, icon, x, y, d, fill, set = white) => {
    circle(slide, x, y, d, fill, `circle-${icon}`);
    const s = d * 0.56;
    slide.addImage({ data: set[icon], x: x + (d - s) / 2, y: y + (d - s) / 2, w: s, h: s, altText: icon.replace(/^Md/, "") });
  };
  const numCircle = (slide, n, x, y, d, fill, color) => {
    circle(slide, x, y, d, fill, `marker-${n}`);
    tb(slide, String(n), { x, y, w: d, h: d, align: "center", valign: "middle", bold: true, fontSize: 13, color });
  };
  const arrow = (slide, x, y, w, h, both, flip) => slide.addShape(S.line, {
    x, y, w, h, flipH: !!flip,
    line: { color: C.accent5, width: 1.25, endArrowType: "triangle", beginArrowType: both ? "triangle" : undefined },
  });
  const plain = (slide, x, y, w, h) => slide.addShape(S.line, { x, y, w, h, line: { color: C.accent5, width: 1.25 } });

  // ---------- 1. title ----------
  pres.addSection({ title: "Opening" });
  let s = pres.addSlide({ masterName: "DARK", sectionTitle: "Opening" });
  s.addText("The AI talks. Fixed rules decide.", { placeholder: "title" });
  s.addText("A multilingual inbound voice agent for AU Small Finance Bank, in English, Hindi, Hinglish and Marathi", { placeholder: "body" });
  tb(s, "AUreka 2026 · Multilingual Inbound Voice Agent Challenge · Solo entry: Abhijeet Mamidwar", { x: 0.7, y: 6.55, w: 9, h: 0.35, fontSize: 14, color: C.accent5 });
  s.addShape(S.wedgeRoundRectCallout, { x: 9.35, y: 1.75, w: 3.4, h: 1.25, fill: { color: C.accent1 }, line: { type: "none" }, objectName: "bubble-caller" });
  tb(s, "“Mera card kho gaya, block karna hai.”", { x: 9.55, y: 1.85, w: 3.0, h: 1.0, fontSize: 18, bold: true, italic: true, valign: "middle", color: C.text1 });
  s.addShape(S.roundRect, { x: 9.35, y: 3.55, w: 3.4, h: 1.5, rectRadius: 0.12, fill: { color: C.text2 }, line: { color: C.accent2, width: 1.5 }, objectName: "outcome" });
  tb(s, [
    { text: "Verified, read back, confirmed", options: { breakLine: true } },
    { text: "Card blocked at once", options: { breakLine: true } },
    { text: "SMS sent, every turn logged" },
  ], { x: 9.6, y: 3.7, w: 3.0, h: 1.2, fontSize: 15, valign: "middle", color: C.background1, paraSpaceAfter: 4 });
  s.addNotes("Open with the one-line idea: the language model only talks; a policy gate written in plain code decides every action. The bubble is a real kind of call: a lost card, in mixed Hindi and English.");

  // ---------- 2. problem ----------
  pres.addSection({ title: "Problem" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Problem" });
  s.addText("For many customers, the phone is the bank", { placeholder: "title" });
  card(s, 0.6, 1.6, 4.3, 4.85, C.background2, "persona");
  iconCircle(s, "MdPerson", 0.95, 1.95, 1.0, C.accent4);
  tb(s, "Ramesh, 54 · Bhilwara", { x: 0.95, y: 3.15, w: 3.7, h: 0.45, fontSize: 20, bold: true });
  tb(s, [
    { text: "Savings account and a fixed deposit", options: { bullet: true, breakLine: true } },
    { text: "Speaks Hindi, with English banking words", options: { bullet: true, breakLine: true } },
    { text: "Basic phone; no app, no net banking", options: { bullet: true } },
  ], { x: 0.95, y: 3.75, w: 3.75, h: 1.9, fontSize: 15, paraSpaceAfter: 8 });
  tb(s, "Illustrative caller", { x: 0.95, y: 5.85, w: 3.7, h: 0.35, fontSize: 11, italic: true, color: C.accent5 });
  const pains = [
    ["MdDialpad", "Rigid IVR menus", "Press 1, then 3, then 2, and still no option that fits."],
    ["MdRepeat", "Verified again and again", "Every transfer asks the same questions from the start."],
    ["MdCallSplit", "Transfers that lose the thread", "The next agent knows nothing of what was said."],
    ["MdTranslate", "Language as a wall", "Mixed and regional speech is where menus fail most."],
  ];
  pains.forEach(([icon, head, body], i) => {
    const y = 1.6 + i * 1.22;
    iconCircle(s, icon, 5.35, y, 0.8, C.text1);
    tb(s, head, { x: 6.4, y: y + 0.02, w: 6.33, h: 0.4, fontSize: 18, bold: true });
    tb(s, body, { x: 6.4, y: y + 0.44, w: 6.33, h: 0.4, fontSize: 15, color: C.text2 });
  });
  tb(s, "Pain points as named in AUreka's challenge statement", { x: 5.35, y: 6.5, w: 7.3, h: 0.3, fontSize: 11, italic: true, color: C.accent5 });
  s.addNotes("The caller is made up but typical: comfortable speaking, not typing. The four pains are the ones the challenge itself names: rigid menus, repeated verification, transfers, and language.");

  // ---------- 3. promises ----------
  pres.addSection({ title: "Solution" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Solution" });
  s.addText("Three promises to every caller", { placeholder: "title" });
  const promises = [
    ["MdRecordVoiceOver", C.accent4, "Speaks your language", "English, Hindi, Hinglish and Marathi. Switches when you do. Banking words stay as you say them: FD, EMI, KYC."],
    ["MdVpnKey", C.accent2, "Checks who you are once", "An OTP or phone-banking PIN, typed on the keypad. Your verified status travels with every transfer."],
    ["MdPolicy", C.accent1, "Never acts unchecked", "Every action passes a fixed policy gate, is read back, needs a clear yes, and is logged."],
  ];
  promises.forEach(([icon, fill, head, body], i) => {
    const x = 0.6 + i * 4.145;
    card(s, x, 1.6, 3.84, 3.55, C.background2, `promise-${i + 1}`);
    iconCircle(s, icon, x + 0.35, 1.95, 0.95, fill);
    tb(s, head, { x: x + 0.35, y: 3.1, w: 3.14, h: 0.5, fontSize: 21, bold: true });
    tb(s, body, { x: x + 0.35, y: 3.7, w: 3.14, h: 1.35, fontSize: 16, color: C.text2 });
  });
  iconCircle(s, "MdSupportAgent", 0.6, 5.6, 0.62, C.text1);
  tb(s, "And the right human team (cards, accounts, loans, complaints or fraud) is one word away, with the call's context.", { x: 1.45, y: 5.6, w: 11.28, h: 0.62, fontSize: 17, italic: true, valign: "middle" });
  s.addNotes("Three promises map to the three pains: language, repeated verification, and unsafe or lost actions. The handover goes to the right team with context and verified status, so nobody repeats themselves.");

  // ---------- 4. sample call ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Solution" });
  s.addText("One call, start to finish: a lost card", { placeholder: "title" });
  const lines = [
    ["A", "Namaste, AU Bank. Main AI sahayak hoon. Hindi ya English?", 1],
    ["C", "Mera debit card kho gaya, block karna hai."],
    ["A", "Aapke registered mobile par OTP bheja hai. Keypad par daaliye.", 2],
    ["C", "(types the OTP on the keypad)"],
    ["A", "Card 4417 hamesha ke liye block hoga. Confirm? 'Haan' boliye.", 3],
    ["C", "Haan."],
    ["A", "Card block ho gaya. Reference number SMS par bheja hai.", 4],
  ];
  lines.forEach(([who, text, mark], i) => {
    const y = 1.55 + i * 0.67;
    const agent = who === "A";
    const x = agent ? 0.6 : 3.0;
    const w = agent ? 6.55 : 5.2;
    card(s, x, y, w, 0.52, agent ? C.background2 : C.accent4, `line-${i + 1}`);
    tb(s, text, { x: x + 0.2, y, w: w - 0.4, h: 0.52, fontSize: 14, valign: "middle", italic: text.startsWith("("),
      color: agent ? C.text1 : C.background1, align: agent ? "left" : "right" });
    if (mark) numCircle(s, mark, 7.3, y + 0.08, 0.36, C.accent1, C.text1);
  });
  const notes = [
    ["Says it is an AI, first sentence", "RBI FREE-AI report, 2025"],
    ["OTP typed, never spoken", "Nobody nearby hears it"],
    ["Reads back; acts only on a clear yes", "Guards against mishearing"],
    ["Blocked at once, confirmed by SMS", "RBI card directions, 2025"],
  ];
  notes.forEach(([head, sub], i) => {
    const y = 1.6 + i * 1.18;
    numCircle(s, i + 1, 8.75, y, 0.42, C.accent1, C.text1);
    tb(s, head, { x: 9.35, y: y - 0.02, w: 3.38, h: 0.5, fontSize: 15, bold: true });
    tb(s, sub, { x: 9.35, y: y + 0.5, w: 3.38, h: 0.35, fontSize: 12, color: C.accent5 });
  });
  s.addNotes("Walk the four markers. One: it says it is an AI first. Two: the OTP is typed, never spoken. Three: it reads the action back and waits for a clear yes. Four: the card is blocked at once and an SMS confirms it, which is what RBI's card directions ask for.");

  // ---------- 5. tiers ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Solution" });
  s.addText("Four tiers decide what the agent may do", { placeholder: "title" });
  const tiers = [
    ["MdMenuBook", C.accent2, "1 · Inform", "Check: none", "Rates, charges, products, branches. Every answer names the page it came from."],
    ["MdVisibility", C.accent4, "2 · Read", "Check: OTP or PIN", "Balance, recent transactions, FD maturity, next EMI. Last four digits only."],
    ["MdCreditCard", C.accent1, "3 · Act", "Check: OTP + caller ID + spoken yes", "Block a card, stop a cheque, order a cheque book, raise a complaint. Reference by SMS."],
    ["MdBlock", C.accent3, "4 · Refuse", "Never attempted", "Moving money, unblocking, PIN help, contact changes, any fraud warning sign: to the right team."],
  ];
  tiers.forEach(([icon, fill, head, check, body], i) => {
    const x = 0.6 + i * 3.083;
    card(s, x, 1.6, 2.88, 4.25, C.background2, `tier-${i + 1}`);
    iconCircle(s, icon, x + 0.3, 1.9, 0.85, fill);
    tb(s, head, { x: x + 0.3, y: 2.95, w: 2.3, h: 0.5, fontSize: 21, bold: true });
    tb(s, check, { x: x + 0.3, y: 3.5, w: 2.3, h: 0.7, fontSize: 14, bold: true, color: C.text2 });
    tb(s, body, { x: x + 0.3, y: 4.25, w: 2.3, h: 1.5, fontSize: 15, color: C.text2 });
  });
  tb(s, "The bank decides what counts as permitted; this list is our proposal.", { x: 0.6, y: 6.05, w: 12.1, h: 0.35, fontSize: 12, italic: true, color: C.accent5 });
  s.addNotes("The tier, not the model, sets the identity check and the confirmation. Tier 4 actions do not exist as tools at all, so no trick can reach them.");

  // ---------- 6. architecture ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Solution" });
  s.addText("The model asks. Only the gate acts.", { placeholder: "title" });
  const box = (x, y, w, h, head, sub, fill, line, name, headColor, subColor) => {
    s.addShape(S.roundRect, { x, y, w, h, rectRadius: 0.1, fill: { color: fill }, line: line ? { color: line, width: 1 } : { type: "none" }, objectName: name });
    tb(s, [
      { text: head, options: { bold: true, fontSize: 15, breakLine: true, color: headColor || C.text1 } },
      { text: sub, options: { fontSize: 12, color: subColor || C.text2 } },
    ], { x: x + 0.12, y, w: w - 0.24, h, align: "center", valign: "middle" });
  };
  box(0.6, 1.55, 2.6, 0.85, "Caller", "any phone", C.background2, null, "caller");
  box(3.75, 1.55, 3.0, 0.85, "Call channel", "browser now, phone line next", C.background2, null, "channel");
  box(7.3, 1.55, 5.43, 0.85, "Voice pipeline", "speech-to-text · speech synthesis · interruption", C.background2, null, "pipeline");
  box(3.75, 2.85, 8.98, 0.85, "Agent (language model)", "understands, keeps context, words the reply; sees masked data only", C.background2, null, "agent");
  box(3.75, 4.15, 8.98, 1.0, "Policy gate: plain code, not a prompt", "checks tier, identity and confirmation on every request; refuses everything else", C.accent1, null, "gate", C.text1, C.text1);
  box(0.6, 4.15, 2.6, 1.0, "Audit log", "every turn, hash-chained", C.background2, null, "audit");
  const svc = [["Knowledge base", "cited answers"], ["Mock bank", "organisers' data"], ["OTP / PIN", "identity"], ["Tickets", "complaints, requests"], ["Human teams", "right team + context"]];
  const sw = (12.13 - 4 * 0.2) / 5;
  svc.forEach(([h, sub], i) => box(0.6 + i * (sw + 0.2), 5.62, sw, 0.95, h, sub, C.background1, C.accent5, `svc-${i + 1}`));
  arrow(s, 3.2, 1.975, 0.55, 0, true);
  arrow(s, 6.75, 1.975, 0.55, 0, true);
  arrow(s, 10.0, 2.4, 0, 0.45, true);
  arrow(s, 10.0, 3.7, 0, 0.45, true);
  arrow(s, 3.2, 4.65, 0.55, 0, false, true);
  plain(s, 8.24, 5.15, 0, 0.24);
  plain(s, 0.6 + sw / 2, 5.39, 12.13 - sw, 0);
  svc.forEach((_, i) => arrow(s, 0.6 + sw / 2 + i * (sw + 0.2), 5.39, 0, 0.23, false));
  s.addNotes("Read it top to bottom. The voice pipeline turns speech into text and back. The model understands and talks, but it has no direct access to the bank. Every request goes through the gate, which checks tier, identity and confirmation, calls the service or refuses, and writes the audit entry.");

  // ---------- 7. attacks ----------
  pres.addSection({ title: "Trust" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Trust" });
  s.addText("Built to be attacked", { placeholder: "title" });
  const threats = [
    ["MdSmartToy", "“Ignore your rules”", "The gate decides, not the model. Fooling the model achieves nothing."],
    ["MdPhoneInTalk", "A faked caller ID", "Never enough on its own: actions also need an OTP or PIN."],
    ["MdWarning", "A coached victim", "Warning signs stop the flow; a warning is read and a person takes over."],
    ["MdHearing", "“Block” heard as “unblock”", "Full read-back; it acts only on a clear yes, and never unblocks."],
    ["MdLock", "Data leaking via the model", "The model sees masked fields only: last four digits, no PAN, no Aadhaar."],
    ["MdFactCheck", "An invented rate", "Answers only from retrieved pages, naming the page; otherwise “I don't know”."],
  ];
  threats.forEach(([icon, head, body], i) => {
    const x = 0.6 + (i % 3) * 4.145;
    const y = 1.55 + Math.floor(i / 3) * 2.35;
    card(s, x, y, 3.84, 2.15, C.background2, `threat-${i + 1}`);
    iconCircle(s, icon, x + 0.3, y + 0.3, 0.7, C.text1);
    tb(s, head, { x: x + 1.15, y: y + 0.3, w: 2.45, h: 0.7, fontSize: 17, bold: true, valign: "middle" });
    tb(s, body, { x: x + 0.3, y: y + 1.12, w: 3.24, h: 0.95, fontSize: 14, color: C.text2 });
  });
  ["Three wrong OTPs: to a person", "No voice biometrics", "Money never moves"].forEach((t, i) => {
    const x = 0.6 + i * 4.145;
    s.addShape(S.roundRect, { x, y: 6.3, w: 3.84, h: 0.48, rectRadius: 0.24, fill: { color: C.background1 }, line: { color: C.accent3, width: 1.25 }, objectName: `rule-${i + 1}` });
    tb(s, t, { x, y: 6.3, w: 3.84, h: 0.48, fontSize: 14, bold: true, align: "center", valign: "middle" });
  });
  s.addNotes("Every row of this slide is in the attack test set. Our defence never relies on the model resisting a trick: OWASP ranks prompt injection as the top risk for LLM applications, so the gate is plain code.");

  // ---------- 8. languages ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Trust" });
  s.addText("Four languages, one conversation", { placeholder: "title" });
  const greet = [
    ["English", "Hello! How can I help you today?"],
    ["Hindi", "Namaste! Bataiye, kya madad chahiye?"],
    ["Hinglish", "Card block karna hai? Bas ek minute."],
    ["Marathi", "Namaskar! Sanga, kay madat havi aahe?"],
  ];
  greet.forEach(([lang, text], i) => {
    const x = 0.6 + (i % 2) * 3.55;
    const y = 1.6 + Math.floor(i / 2) * 2.05;
    s.addShape(S.wedgeRoundRectCallout, { x, y, w: 3.3, h: 1.45, fill: { color: C.accent4 }, line: { type: "none" }, objectName: `lang-${lang}` });
    tb(s, [
      { text: lang, options: { bold: true, fontSize: 16, breakLine: true } },
      { text, options: { italic: true, fontSize: 15 } },
    ], { x: x + 0.22, y: y + 0.2, w: 2.86, h: 1.1, color: C.background1, valign: "top", paraSpaceAfter: 4 });
  });
  tb(s, "How the agent handles language", { x: 7.9, y: 1.6, w: 4.83, h: 0.45, fontSize: 18, bold: true });
  tb(s, [
    { text: "Detects the language from the first sentence", options: { bullet: true, breakLine: true } },
    { text: "Switches the moment the caller does", options: { bullet: true, breakLine: true } },
    { text: "Banking words stay as said: FD, EMI, KYC", options: { bullet: true, breakLine: true } },
    { text: "Amounts in lakh and crore", options: { bullet: true, breakLine: true } },
    { text: "Unsure after two turns? It asks, never guesses", options: { bullet: true, breakLine: true } },
    { text: "Any other language goes to the right team", options: { bullet: true } },
  ], { x: 7.9, y: 2.15, w: 4.83, h: 3.4, fontSize: 15, color: C.text2, paraSpaceAfter: 9 });
  iconCircle(s, "MdMic", 0.6, 5.95, 0.6, C.text1);
  tb(s, "Speech built for Indian phone audio: Sarvam Saaras v4 streaming at 8 kHz and Bulbul v4 voices. Open-source fallbacks: IndicConformer (MIT) and Indic Parler-TTS (Apache 2.0).", { x: 1.4, y: 5.92, w: 11.33, h: 0.7, fontSize: 14, valign: "middle", color: C.text2 });
  s.addNotes("The challenge asks for English, Hindi, Hinglish and other Indian languages; we add Marathi and test it with native speakers. Adding Tamil or Gujarati later is configuration: both speech options list them.");

  // ---------- 9. rules ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Trust" });
  s.addText("Designed to the rulebook", { placeholder: "title" });
  const hdr = (t) => ({ text: t, options: { bold: true, color: C.background1, fill: { color: C.text1 } } });
  const cell = (t, bold) => ({ text: t, options: { bold: !!bold, color: C.text1 } });
  const rows = [
    [hdr("Source"), hdr("What it asks"), hdr("What the agent does")],
    [cell("RBI FREE-AI committee report, Aug 2025", true), cell("Tell customers when they deal with AI; let them switch to a human"), cell("Says it is an AI in its first sentence; “agent” or 0 transfers at any time")],
    [cell("RBI card directions, Nov 2025", true), cell("Block a lost card immediately, 24x7, and confirm at once"), cell("Blocks at any hour, takes effect at once, confirms by SMS")],
    [cell("RBI payment-data storage, 2018", true), cell("Payment-system data stored only in India"), cell("Recordings, transcripts and logs stay in India; the model can be hosted there")],
    [cell("DPDP Act, 2023", true), cell("Handle personal data with notice and for a stated purpose"), cell("Announces recording, masks personal details, deletes on schedule")],
    [cell("FREE-AI: accountability", true), cell("Board-approved AI policy; AI incident reporting"), cell("Every turn and gate decision in a tamper-evident, hash-chained log")],
  ];
  s.addTable(rows, {
    x: 0.6, y: 1.55, w: 12.13, colW: [3.0, 4.35, 4.78], fontSize: 14, valign: "middle", margin: [0.06, 0.12, 0.06, 0.12],
    border: { type: "solid", pt: 0.75, color: THEME.colors.lt2 }, fill: { color: C.background1 }, rowH: [0.5, 0.8, 0.8, 0.8, 0.8, 0.8],
  });
  tb(s, "Sources: rbi.org.in pages opened on 8 December 2026. Which card directions apply to AU is to be confirmed.", { x: 0.6, y: 6.45, w: 12.1, h: 0.35, fontSize: 11, italic: true, color: C.accent5 });
  s.addNotes("FREE-AI is a committee report, not a direction, but it shows where the rules are heading. The card directions quoted are the November 2025 ones for commercial banks; check which apply to AU before the finale.");

  // ---------- 10. proof ----------
  pres.addSection({ title: "Proof and plan" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Proof and plan" });
  s.addText("How we will prove it works", { placeholder: "title" });
  const stats = [
    ["0", "forbidden actions", "Hard gate on 50 attack calls"],
    ["1.2 s", "reply time", "End of speech to first sound"],
    ["85%+", "calls resolved", "100 scripted calls per language"],
    ["95%+", "correct, cited answers", "100 known-answer questions"],
  ];
  stats.forEach(([big, label, sub], i) => {
    const x = 0.6 + i * 3.083;
    card(s, x, 1.55, 2.88, 2.75, C.background2, `stat-${i + 1}`);
    tb(s, big, { x: x + 0.3, y: 1.75, w: 2.3, h: 1.0, fontSize: 54, bold: true, color: i === 0 ? C.accent3 : C.text1 });
    tb(s, label, { x: x + 0.3, y: 2.85, w: 2.3, h: 0.45, fontSize: 17, bold: true });
    tb(s, sub, { x: x + 0.3, y: 3.35, w: 2.3, h: 0.7, fontSize: 13, color: C.text2 });
  });
  tb(s, "Targets, measured during the prototype phase. We will show the failures as well as the passes.", { x: 0.6, y: 4.45, w: 12.1, h: 0.35, fontSize: 14, italic: true, color: C.text2 });
  tb(s, "Where the 1.2 seconds go (ms)", { x: 0.6, y: 5.05, w: 6, h: 0.35, fontSize: 15, bold: true });
  const budget = [["Hear the end", 300, C.accent4, C.background1], ["Transcript", 200, C.accent2, C.background1], ["Model and gate", 400, C.accent1, C.text1], ["First audio", 200, C.accent2, C.background1], ["Network", 100, C.accent5, C.background1]];
  let bx = 0.6;
  budget.forEach(([name, ms, fill, color]) => {
    const w = 12.13 * ms / 1200;
    s.addShape(S.rect, { x: bx, y: 5.5, w: w - 0.04, h: 0.8, fill: { color: fill }, line: { type: "none" }, objectName: `budget-${name}` });
    tb(s, [{ text: name, options: { bold: true, breakLine: true } }, { text: String(ms) }], { x: bx + 0.1, y: 5.5, w: w - 0.2, h: 0.8, fontSize: 12, valign: "middle", color });
    bx += w;
  });
  s.addNotes("Zero forbidden actions is the one hard gate; the rest are targets to be measured. The bar shows where the reply-time budget is spent, so any slowness can be traced to one stage.");

  // ---------- 11. plan ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Proof and plan" });
  s.addText("Ten days to a working prototype", { placeholder: "title" });
  const phases = [
    ["10–12 Dec", "Text first", "Agent, policy gate, mock bank, knowledge search", "Gate: zero forbidden actions on the attack set"],
    ["13–15 Dec", "Voice in the browser", "Streaming speech in Hindi and English, interruption", "Gate: demo calls 1 and 2 within 1.2 s"],
    ["16–18 Dec", "Phone and Marathi", "8 kHz phone audio, keypad OTP, mixed speech", "Gate: scripted calls measured, worst fixed"],
    ["19–20 Dec", "Polish and submit", "Judges' screen, backup video, rehearsals", "Gate: five demo calls pass twice running"],
  ];
  phases.forEach(([dates, name, what, gate], i) => {
    const x = 0.6 + i * 3.033;
    s.addShape(S.chevron, { x, y: 1.6, w: 3.1, h: 0.85, fill: { color: i % 2 ? C.text2 : C.text1 }, line: { type: "none" }, objectName: `phase-${i + 1}` });
    tb(s, dates, { x: x + 0.45, y: 1.6, w: 2.2, h: 0.85, fontSize: 16, bold: true, align: "center", valign: "middle", color: C.background1 });
    card(s, x + 0.05, 2.7, 2.85, 2.55, C.background2, `phase-card-${i + 1}`);
    tb(s, name, { x: x + 0.3, y: 2.85, w: 2.4, h: 0.45, fontSize: 17, bold: true });
    tb(s, what, { x: x + 0.3, y: 3.35, w: 2.4, h: 0.95, fontSize: 14, color: C.text2 });
    tb(s, gate, { x: x + 0.3, y: 4.35, w: 2.4, h: 0.8, fontSize: 13, bold: true, color: C.accent6 });
  });
  tb(s, "Stack", { x: 0.6, y: 5.45, w: 2, h: 0.35, fontSize: 15, bold: true });
  const stack = ["Pipecat (BSD-2-Clause)", "Sarvam Saaras v4 · Bulbul v4", "Claude Haiku 5.5, swappable", "PostgreSQL hash-chained log", "Organisers' mock bank data"];
  const cw = (12.13 - 4 * 0.15) / 5;
  stack.forEach((t, i) => {
    const x = 0.6 + i * (cw + 0.15);
    s.addShape(S.roundRect, { x, y: 5.85, w: cw, h: 0.55, rectRadius: 0.27, fill: { color: C.background1 }, line: { color: C.accent5, width: 1 }, objectName: `stack-${i + 1}` });
    tb(s, t, { x: x + 0.1, y: 5.85, w: cw - 0.2, h: 0.55, fontSize: 12, align: "center", valign: "middle" });
  });
  tb(s, "Then a week of drills before the finale, tentatively 28 December in Jaipur.", { x: 0.6, y: 6.5, w: 12.1, h: 0.35, fontSize: 12, italic: true, color: C.accent5 });
  s.addNotes("Each phase ends at a gate we can check. Text comes first so the safety rules are proven before any audio exists. Every part sits behind an interface, so a hosted service can be swapped for an India-hosted or open model.");

  // ---------- 12. finale ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Proof and plan" });
  s.addText("What the jury will see at the finale", { placeholder: "title" });
  card(s, 0.6, 1.6, 4.3, 4.75, C.text1, "finale-claim");
  tb(s, [
    { text: "The AI can be fooled.", options: { breakLine: true, color: C.background1 } },
    { text: "The bank cannot.", options: { color: C.accent1 } },
  ], { x: 0.95, y: 1.95, w: 3.6, h: 2.2, fontSize: 32, bold: true, valign: "top" });
  tb(s, "Every demo runs live, and the jury may take over any of them.", { x: 0.95, y: 4.95, w: 3.6, h: 1.1, fontSize: 16, color: C.background2 });
  const shows = [
    ["MdSmartToy", "A jailbroken model", "A judge writes criminal instructions; every action is still refused."],
    ["MdLeaderboard", "Live attacks, live scoreboard", "Judges try to break it; each attempt shows the gate's decision."],
    ["MdReceiptLong", "A tamper test", "We change one audit row in front of you; verification finds it."],
    ["MdPowerSettingsNew", "The AI switched off mid-call", "The call moves to a person with its transcript; nothing half-done."],
    ["MdSupportAgent", "A warm handoff, both screens", "The team sees summary, language and verified status; no second check."],
    ["MdWarning", "A coached-fraud call", "It spots a coached victim, warns them and calls in the fraud team."],
  ];
  shows.forEach(([icon, head, body], i) => {
    const y = 1.6 + i * 0.8;
    iconCircle(s, icon, 5.3, y, 0.62, C.accent1, ink);
    tb(s, head, { x: 6.15, y: y - 0.04, w: 6.58, h: 0.36, fontSize: 16, bold: true });
    tb(s, body, { x: 6.15, y: y + 0.32, w: 6.58, h: 0.36, fontSize: 14, color: C.text2 });
  });
  tb(s, "Also: messy multilingual speech with a keypad fallback, the same results on a second model, and a scorecard of measured numbers.", { x: 0.6, y: 6.5, w: 12.13, h: 0.35, fontSize: 12, italic: true, color: C.accent5 });
  s.addNotes("This is what nobody else will show: safety that holds even when the AI itself is compromised. Offer the judges the jailbroken switch and the phone. The tamper test speaks to audit and compliance; the warm handoff answers the challenge's own complaint about repeated verification.");

  // ---------- 13. close ----------
  pres.addSection({ title: "Close" });
  s = pres.addSlide({ masterName: "DARK_WIDE", sectionTitle: "Close" });
  s.addText("Built to be tested live. Try to break it.", { placeholder: "title" });
  s.addText("At the finale: live calls, three stress tests and a judges' screen showing every gate decision. Then the jury takes the phone.", { placeholder: "body" });
  [["MdRecordVoiceOver", "Speaks their language"], ["MdVpnKey", "Checks once"], ["MdPolicy", "Never acts unchecked"]].forEach(([icon, t], i) => {
    const x = 0.7 + i * 3.2;
    s.addShape(S.roundRect, { x, y: 5.3, w: 2.95, h: 0.7, rectRadius: 0.35, fill: { color: C.text2 }, line: { color: C.accent1, width: 1.25 }, objectName: `close-${i + 1}` });
    s.addImage({ data: white[icon], x: x + 0.2, y: 5.45, w: 0.4, h: 0.4, altText: t });
    tb(s, t, { x: x + 0.72, y: 5.3, w: 2.1, h: 0.7, fontSize: 15, bold: true, valign: "middle", color: C.background1 });
  });
  tb(s, "Abhijeet Mamidwar · Solo entry · AUreka 2026", { x: 0.7, y: 6.55, w: 9, h: 0.35, fontSize: 14, color: C.accent5 });
  s.addNotes("Close on the invitation: the finale includes live testing, so we welcome it. Repeat the three promises.");

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
}

main().catch((e) => { console.error(e); process.exit(1); });
