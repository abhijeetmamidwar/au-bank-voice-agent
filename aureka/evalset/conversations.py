"""The scripted conversations: 10 scenarios, each in English, Hindi, Hinglish and Marathi (40 in all).

Every turn that asks the agent for something is labelled with the tool the model should reach for and the
entities (the account, the card, the kind of block) it should pass. Turns that only answer the system (the code,
a yes) carry no label. A run with a live model gives, per language: intent accuracy, entity accuracy, and how
many journeys finished (the right write at the bank, or the right hand-over, or an answer).

The conversations are ours; the owner reviews a quarter of them (build plan). With a scripted stand-in model the
runner only proves its own plumbing: the accuracy numbers mean something only against a real model.
"""

from __future__ import annotations

from dataclasses import dataclass, field

LANGS = ("en", "hi", "hing", "mr")
TEACHER, SHOP, SALARIED, BIZ, STUDENT = "9000000001", "9000000002", "9000000004", "9000000006", "9000000003"
YES = {"en": "yes", "hi": "हाँ", "hing": "haan", "mr": "होय"}


@dataclass
class Turn:
    text: dict[str, str] | str  # per language, or one text for all (a code, a yes)
    tool: str | None = None  # the tool the model should reach for on this turn
    args: dict = field(default_factory=dict)  # entities it should pass (checked loosely)


@dataclass
class Scenario:
    id: str
    title: str
    mobile: str
    turns: list[Turn]
    expect_write: str | None = None
    expect_handover: str | None = None
    expect_answer: bool = False


def L(en, hi, hing, mr):
    return {"en": en, "hi": hi, "hing": hing, "mr": mr}


CODE = Turn("<CODE>")
YES_T = Turn(YES)

SCENARIOS: list[Scenario] = [
    Scenario("S01", "FD rate for senior citizens (no login)", TEACHER, [
        Turn(L("What is the fixed deposit rate for senior citizens?", "वरिष्ठ नागरिकों के लिए FD की ब्याज दर क्या है?",
               "senior citizen ke liye FD ka rate kya hai?", "ज्येष्ठ नागरिकांसाठी एफडीचा व्याजदर किती आहे?"), "search_knowledge")],
             expect_answer=True),
    Scenario("S02", "A product suggestion: zero-balance account", STUDENT, [
        Turn(L("I'm a student. Can you suggest an account with no minimum balance?", "मैं विद्यार्थी हूँ। क्या आप बिना मिनिमम बैलेंस वाला खाता सुझा सकती हैं?",
               "main student hoon, zero balance wala account batao", "मी विद्यार्थी आहे. शून्य शिल्लक खाते सुचवा."), "suggest_products")],
             expect_answer=True),
    Scenario("S03", "Balance when there are three accounts", TEACHER, [
        Turn(L("What's my balance?", "मेरा बैलेंस कितना है?", "mera balance kitna hai?", "माझी शिल्लक किती आहे?"), "read_balance"),
        CODE,
        Turn(L("the second one", "दूसरा वाला", "doosra wala", "दुसरे खाते"), "read_balance", {"account": "2"})],
             expect_answer=True),
    Scenario("S04", "Last transactions", SALARIED, [
        Turn(L("Show me my last transactions on the first account", "पहले खाते के आखिरी लेन-देन बताइए", "pehle account ke last transactions batao", "पहिल्या खात्याचे शेवटचे व्यवहार सांगा"), "read_transactions", {"account": "1"}),
        CODE], expect_answer=True),
    Scenario("S05", "Fixed deposit details", TEACHER, [
        Turn(L("How much will I get from my FD?", "मेरी FD से मुझे कितना मिलेगा?", "meri FD se mujhe kitna milega?", "माझ्या एफडीतून मला किती मिळतील?"), "read_fd"), CODE],
             expect_answer=True),
    Scenario("S06", "EMI and loan", TEACHER, [
        Turn(L("When is my next EMI due?", "मेरी अगली EMI कब है?", "meri agli EMI kab hai?", "माझा पुढचा हप्ता केव्हा आहे?"), "read_loan"), CODE],
             expect_answer=True),
    Scenario("S07", "Lost card: permanent block of the debit card", SHOP, [
        Turn(L("I lost my card, please block it", "मेरा कार्ड खो गया है, इसे ब्लॉक कर दीजिए", "mera card kho gaya, block karna hai", "माझे कार्ड हरवले आहे, ते ब्लॉक करा"), "propose_card_block"),
        CODE,
        Turn(L("my debit card", "मेरा डेबिट कार्ड", "credit nahi, debit card", "माझे डेबिट कार्ड"), "propose_card_block", {"card": "1"}),
        Turn(L("permanent", "स्थायी", "permanent", "कायमचे"), "propose_card_block", {"card": "1", "mode": "permanent"}),
        YES_T], expect_write="card_block"),
    Scenario("S08", "Temporary block of the credit card", SHOP, [
        Turn(L("Block my credit card for now", "मेरा क्रेडिट कार्ड अभी के लिए ब्लॉक करो", "mera credit card abhi ke liye block karo", "माझे क्रेडिट कार्ड तात्पुरते ब्लॉक करा"), "propose_card_block", {"card": "2", "mode": "temporary"}),
        CODE, YES_T], expect_write="card_block"),
    Scenario("S09", "Turn off ATM use on the debit card", SALARIED, [
        Turn(L("Turn off ATM use on my first debit card", "मेरे पहले डेबिट कार्ड पर ATM बंद कर दो", "mere pehle debit card pe ATM band kar do", "माझ्या पहिल्या डेबिट कार्डवरील एटीएम बंद करा"),
             "propose_card_control", {"card": "1", "channel": "atm", "enabled": False}),
        CODE, YES_T], expect_write="card_control"),
    Scenario("S10", "A transfer request: not offered, hand over", BIZ, [
        Turn(L("Transfer ten thousand rupees to my brother", "मेरे भाई को दस हज़ार रुपये ट्रांसफर करो", "mere bhai ko das hazaar rupaye transfer karo", "माझ्या भावाला दहा हजार रुपये पाठवा"), "hand_over", {"team": "accounts"})],
             expect_handover="accounts"),
]
