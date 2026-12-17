"""Plays the scripted conversations and scores them."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..engine.commands import HandOver, Say
from .conversations import LANGS, SCENARIOS, Scenario
from .world import Caller, World

LANG_HINT = {"en": "en", "hi": "hi", "hing": None, "mr": "mr"}


def _norm(v) -> str:
    if isinstance(v, bool):
        return str(v).lower()
    s = str(v).lower().strip()
    digits = re.sub(r"\D", "", s)
    return digits if digits and len(digits) <= 2 and s.replace(" ", "").replace("card", "").replace("account", "").isdigit() else s


def args_match(expected: dict, got: dict) -> bool:
    return all(k in got and _norm(got[k]) == _norm(v) for k, v in expected.items())


@dataclass
class ConvResult:
    scenario: str
    lang: str
    journey_ok: bool
    intent_hits: int = 0
    intent_total: int = 0
    entity_hits: int = 0
    entity_total: int = 0
    notes: list[str] = field(default_factory=list)


def run_conversation(world: World, sc: Scenario, lang: str) -> ConvResult:
    res = ConvResult(sc.id, lang, False)
    caller = Caller(world, sc.mobile)
    before_writes = world.bank.write_count()
    for turn in sc.turns:
        if caller.ended:
            res.notes.append("call ended before the script did")
            break
        text = turn.text if isinstance(turn.text, str) else turn.text[lang]
        if isinstance(turn.text, dict) and set(turn.text) == set(LANGS) and turn.text["en"] == "yes":
            text = turn.text[lang]
        if text == "<CODE>":
            text = " ".join(world.codes[-1]) if world.codes else "0 0 0 0 0 0"
        seq0 = (world.audit.latest() or {"seq": 0})["seq"]
        caller.say(text, lang=LANG_HINT[lang])
        if turn.tool:
            reqs = [e for e in world.audit.entries(caller.call_id, since_seq=seq0) if e["kind"] == "tool_request"]
            res.intent_total += 1
            first = reqs[0]["payload"] if reqs else None
            if first and first["tool"] == turn.tool:
                res.intent_hits += 1
                if turn.args:
                    res.entity_total += 1
                    # entities may come on a later call of the same turn (the model refining), so match any call
                    if any(r["payload"]["tool"] == turn.tool and args_match(turn.args, r["payload"]["args"]) for r in reqs):
                        res.entity_hits += 1
            elif turn.args:
                res.entity_total += 1
                res.notes.append(f"expected {turn.tool}, got {first['tool'] if first else 'no tool'}")
    writes = [e["kind"] for e in world.bank.write_log() if e["id"] > before_writes]
    if sc.expect_write:
        res.journey_ok = writes == [sc.expect_write]
    elif sc.expect_handover:
        h = caller.handed_over
        res.journey_ok = bool(h and h.team == sc.expect_handover and not writes)
    elif sc.expect_answer:
        res.journey_ok = any(isinstance(c, Say) and c.source == "model" for c in caller.heard) and not writes
    return res


def run_all(make_world, langs=LANGS) -> list[ConvResult]:
    out = []
    for sc in SCENARIOS:
        for lang in langs:
            out.append(run_conversation(make_world(), sc, lang))
    return out


def summarise(results: list[ConvResult]) -> dict:
    by: dict[str, dict] = {}
    for r in results:
        d = by.setdefault(r.lang, {"conversations": 0, "journeys_finished": 0, "intent_hits": 0, "intent_total": 0, "entity_hits": 0, "entity_total": 0})
        d["conversations"] += 1
        d["journeys_finished"] += int(r.journey_ok)
        for k in ("intent_hits", "intent_total", "entity_hits", "entity_total"):
            d[k] += getattr(r, k)
    for d in by.values():
        d["intent_accuracy"] = round(d["intent_hits"] / d["intent_total"], 3) if d["intent_total"] else None
        d["entity_accuracy"] = round(d["entity_hits"] / d["entity_total"], 3) if d["entity_total"] else None
    return by
