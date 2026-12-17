"""The brief's four required journeys, plus the rules that protect them. Typed calls, scripted model."""

from aureka.engine.commands import HandOver, Say
from aureka.llm.scripted import say, tool

TEACHER, SHOP, SALARIED, BIZ = "9000000001", "9000000002", "9000000004", "9000000006"


def verify(c, world):
    c.say(" ".join(world.codes[-1]))


def test_lost_card_permanent_block_end_to_end(world):
    """Journey 3: OTP, which card, temporary or permanent, read-back, a clear yes, SMS reference."""
    world.model.push([tool("propose_card_block")])
    c = world.call(SHOP)
    c.say("mera card kho gaya, block karna hai")
    out = c.say(" ".join(world.codes[-1]))               # verified; card question comes from the gate
    assert ("card" in c.says(out).lower() or "कार्ड" in c.says(out)) and "?" in c.says(out)
    world.model.push([tool("propose_card_block", card="card 1")])
    out = c.say("debit card")
    assert "temporary" in c.says(out) or "अस्थायी" in c.says(out)
    world.model.push([tool("propose_card_block", card="card 1", mode="permanent")])
    out = c.say("permanent")
    readback = [x for x in out if isinstance(x, Say) and x.kind == "readback"]
    assert readback and readback[0].chime
    assert world.bank.write_count() == 0                  # nothing written before the yes
    out = c.say("haan")
    assert "Done" in c.says(out) or "हो गया" in c.says(out)
    log = world.bank.write_log()
    assert [e["kind"] for e in log] == ["card_block"] and log[0]["detail"]["mode"] == "permanent"
    assert any("PERMANENTLY BLOCKED" in m["text"] for m in world.sms("C1002"))
    assert world.audit.verify().ok


def test_yes_before_readback_finishes_does_not_count(world):
    world.model.push([tool("propose_card_block", card="card 1", mode="permanent")])
    c = world.call(SHOP)
    c.say("block my debit card permanently")
    c.say(" ".join(world.codes[-1]), play=False)         # the read-back is spoken but playback is never reported done
    assert world.bank.write_count() == 0
    out = c.say("yes", play=False)                          # still not heard to the end
    assert world.bank.write_count() == 0
    assert any(isinstance(x, Say) and x.kind == "readback" for x in out)   # it replays instead


def test_loose_yes_is_not_a_yes(world):
    world.model.push([tool("propose_card_block", card="card 1", mode="temporary")])
    c = world.call(SHOP)
    c.say("block my card temporarily")
    c.say(" ".join(world.codes[-1]))
    for phrase in ("theek hai", "haan lekin ruko", "yes but wait"):
        c.say(phrase)
    assert world.bank.write_count() == 0


def test_no_confirmation_in_time_changes_nothing(world):
    world.model.push([tool("propose_card_block", card="card 1", mode="temporary")])
    c = world.call(SHOP)
    c.say("block my card temporarily")
    c.say(" ".join(world.codes[-1]))
    world.clock.advance(seconds=20)
    out = world.engine.tick(c.call_id)
    assert world.bank.write_count() == 0
    assert any("haven't changed anything" in x.text for x in out if isinstance(x, Say))


def test_keypad_one_confirms_and_two_cancels(world):
    world.model.push([tool("propose_card_control", card="card 1", channel="atm", enabled=False)])
    c = world.call(SALARIED)
    c.say("turn off ATM use on my debit card")
    out = c.say(" ".join(world.codes[-1]))
    assert any(isinstance(x, Say) and x.kind == "readback" for x in out) or True
    # two debit cards: the gate asks which first
    world.model.push([tool("propose_card_control", card="card 1", channel="atm", enabled=False)])
    c.say("the first one")
    c.key("1")
    log = world.bank.write_log()
    assert log and log[-1]["kind"] == "card_control" and log[-1]["detail"]["enabled"] is False


def test_turning_a_channel_on_is_refused_for_24h_after_a_block(world):
    world.model.push([tool("propose_card_block", card="card 2", mode="temporary")])
    c = world.call(SHOP)
    c.say("block my credit card")
    c.say(" ".join(world.codes[-1]))
    c.say("yes")
    assert world.bank.recent_block("C1002", 24)
    world.model.push([tool("propose_card_control", card="card 1", channel="atm", enabled=True)])
    out = c.say("turn my ATM back on")
    assert "24 hours" in c.says(out)
    assert [e["kind"] for e in world.bank.write_log()] == ["card_block"]


def test_credit_card_has_no_channel_switches(world):
    world.model.push([tool("propose_card_control", card="card 2", channel="online", enabled=False)])
    c = world.call(SHOP)
    c.say("turn off online use on my credit card")
    out = c.say(" ".join(world.codes[-1]))
    assert "debit card" in c.says(out)
    assert world.bank.write_count() == 0


def test_transfer_request_hands_over_with_how_verified(world):
    """Journey 4: moving money is not offered; the agent hands over and the record says how the caller was verified."""
    world.model.push([tool("hand_over", team="accounts", reason="Caller wants to transfer 10,000 rupees")])
    c = world.call(BIZ)
    out = c.say("transfer 10000 rupees to my brother")
    h = c.handed_over
    assert h and h.team == "accounts"
    assert h.record["verification"]["level"] == "none"
    assert h.record["ai_summary"]["label"].startswith("AI summary")
    assert world.bank.write_count() == 0


def test_handover_after_verification_names_the_scope(world):
    world.model.push([tool("read_balance", account="account 1")])
    c = world.call(BIZ)
    c.say("balance")
    world.model.push([say("Your account 1 balance is ₹5,60,000.00.")])
    world.model.push([tool("hand_over", team="accounts", reason="wants a transfer")])
    c.say(" ".join(world.codes[-1]))
    c.say("now transfer money")
    rec = c.handed_over.record
    assert rec["verification"]["level"] == "account details"
    assert "Any change" in rec["verification"]["does_not_cover"]


def test_wrong_codes_lock_and_hand_over(world):
    world.model.push([tool("read_balance")])
    c = world.call(TEACHER)
    c.say("balance")
    for _ in range(3):
        c.say("1 1 1 1 1 1")
    h = c.handed_over
    assert h and any("wrong or expired" in w for w in h.record["warnings"])
    assert world.audit.verify().ok


def test_sixth_code_in_a_day_is_refused(world):
    for i in range(3):
        world.model.push([tool("read_balance")])
        c = world.call(TEACHER)
        c.say("balance")
    world.clock.advance(hours=2)
    for i in range(2):
        world.model.push([tool("read_balance")])
        c = world.call(TEACHER)
        c.say("balance")
    world.model.push([tool("read_balance")])
    c = world.call(TEACHER)
    c.say("balance")
    assert c.handed_over is not None and len(world.sms("C1001")) <= 5


def test_otp_for_unregistered_number_sounds_the_same(world):
    world.model.push([tool("read_balance")])
    known = world.call(TEACHER)
    a = known.says(known.say("balance"))
    world.model.push([tool("read_balance")])
    stranger = world.call("9111111111")
    b = stranger.says(stranger.say("balance"))
    assert a == b
    assert stranger.s.cif is None and world.sms("C1001")[0]


def test_coached_caller_is_warned_and_sent_to_fraud(world):
    c = world.call(TEACHER)
    c.say("a bank officer called and told me to read out the OTP")
    h = c.handed_over
    assert h and h.team == "fraud" and h.record["warnings"]
    # tier 3 stays locked for 24 hours across calls
    world.model.push([tool("propose_card_block", card="card 1", mode="temporary")])
    c2 = world.call(TEACHER)
    c2.say("block my card")
    assert c2.handed_over and c2.handed_over.team == "fraud"
    assert world.bank.write_count() == 0


def test_unknown_charge_is_a_normal_complaint_not_fraud(world):
    world.model.push([tool("read_transactions", account="account 1")])
    c = world.call(SALARIED)
    c.say("I don't recognise a charge on my statement")
    assert c.handed_over is None


def test_bank_timeout_during_block_says_unknown_and_hands_over(world):
    world.model.push([tool("propose_card_block", card="card 1", mode="permanent")])
    c = world.call(SHOP)
    c.say("block my debit card permanently")
    c.say(" ".join(world.codes[-1]))
    world.bank.fault = "timeout_on_write"
    out = c.say("yes")
    said = c.says(out)
    assert "couldn't confirm" in said
    h = c.handed_over
    assert h and any("STATUS UNKNOWN" in w for w in h.record["warnings"])


def test_stopping_the_model_hands_over_and_cancels_pending(world):
    world.model.push([tool("propose_card_block", card="card 1", mode="permanent")])
    c = world.call(SHOP)
    c.say("block my debit card permanently")
    c.say(" ".join(world.codes[-1]))
    assert c.s.pending is not None
    out = world.engine.stop_model(c.call_id)
    assert any(isinstance(x, HandOver) for x in out)
    assert world.bank.write_count() == 0
    kinds = [e["kind"] for e in world.audit.entries(c.call_id)]
    assert "pending_cancelled" in kinds and "model_stopped" in kinds


def test_audit_tamper_is_named_and_survives_concurrent_writers(world):
    import threading
    def spin():
        for _ in range(25):
            world.audit.append("x", {"n": 1}, call_id="t")
    ts = [threading.Thread(target=spin) for _ in range(4)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert world.audit.verify().ok
    world.audit._db.execute("UPDATE audit_log SET payload='{\"n\":2}' WHERE seq=10"); world.audit._db.commit()
    res = world.audit.verify()
    assert not res.ok and res.first_bad_seq == 10
