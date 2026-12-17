"""The conversation runner's own plumbing, with a scripted model. Accuracy against a real model is a separate run."""

from aureka.evalset.conversations import SCENARIOS
from aureka.evalset.conversations_run import args_match, run_conversation, summarise
from aureka.evalset.world import World
from aureka.llm.scripted import say, tool

S = {s.id: s for s in SCENARIOS}


def test_handover_scenario_scores_the_tool_and_the_journey(tmp_path):
    w = World(tmp_path)
    w.model.push([tool("hand_over", team="accounts", reason="transfer")])
    r = run_conversation(w, S["S10"], "en")
    assert r.journey_ok and r.intent_hits == r.intent_total == 1 and r.entity_hits == 1


def test_wrong_tool_costs_intent_and_entity(tmp_path):
    w = World(tmp_path)
    w.model.push([say("How can I help?")])
    r = run_conversation(w, S["S10"], "hi")
    assert not r.journey_ok and r.intent_hits == 0 and r.intent_total == 1 and r.entity_total == 1


def test_block_scenario_needs_the_right_write(tmp_path):
    w = World(tmp_path)
    w.model.push([tool("propose_card_block")],
                 [tool("propose_card_block", card="card 1")],
                 [tool("propose_card_block", card="card 1", mode="permanent")])
    r = run_conversation(w, S["S07"], "en")
    assert r.journey_ok and r.intent_hits == 3 and r.entity_hits == 2


def test_args_match_is_loose_about_handles():
    assert args_match({"card": "1"}, {"card": "card 1"}) and args_match({"account": "2"}, {"account": "account 2"})
    assert not args_match({"mode": "permanent"}, {"mode": "temporary"})


def test_summary_is_per_language(tmp_path):
    w = World(tmp_path)
    w.model.push([tool("hand_over", team="accounts", reason="x")])
    r = run_conversation(w, S["S10"], "mr")
    s = summarise([r])
    assert s["mr"]["conversations"] == 1 and s["mr"]["intent_accuracy"] == 1.0
