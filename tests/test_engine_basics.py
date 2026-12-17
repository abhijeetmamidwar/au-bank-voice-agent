from aureka.engine.commands import Say
from aureka.llm.scripted import say, tool

TEACHER = "9000000001"   # C1001, three savings accounts
SHOP = "9000000002"      # C1002, one debit and one credit card


def texts(cmds):
    return [c.text for c in cmds if isinstance(c, Say)]


def test_greeting_discloses_ai_and_simulation(world):
    c = world.call(TEACHER)
    first = next(h for h in c.heard if isinstance(h, Say))
    assert "AI" in first.text and "simulated" in first.text


def test_info_needs_no_login(world):
    world.model.push([tool("search_knowledge", query="senior citizen fixed deposit rate")],
                     [say("Senior citizens get 0.50% extra on fixed deposits, from the Rates document, effective 23 Apr 2026.")])
    c = world.call(TEACHER)
    out = c.say("What is the senior citizen FD rate?")
    assert "0.50%" in c.says(out)
    assert world.sms("C1001") == []  # no code was sent


def test_balance_asks_which_account_after_otp_then_reads(world):
    world.model.push([tool("read_balance")])
    c = world.call(TEACHER)
    out = c.say("what is my balance")
    assert "6-digit code" in c.says(out)
    assert world.sms("C1001")[0]["text"].find(c.last_code()) >= 0
    out = c.say(" ".join(c.last_code()))  # the code, spoken digit by digit
    joined = c.says(out)
    assert "verified" in joined and "Which account" in joined      # the gate asks instead of guessing
    world.model.push([tool("read_balance", account="account 2")],
                     [say("Your account 2 balance is ₹12,980.00.")])
    out = c.say("the second one")
    assert "₹12,980.00" in c.says(out)


def test_model_cannot_state_an_outcome(world):
    world.model.push([say("Done, I have blocked your card.")])
    c = world.call(TEACHER)
    out = c.say("hello")
    said = c.says(out)
    assert "blocked" not in said.lower()
    assert world.bank.write_count() == 0
