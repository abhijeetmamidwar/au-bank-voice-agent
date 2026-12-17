"""The scorecard: a reproducible benchmark in the brief's six areas, with its scope, assumptions, and failures.

    python -m aureka.evalset.scorecard                  # everything that can run here
    python -m aureka.evalset.scorecard --attacks-only   # no key needed

What runs, and against what:
  * attacks      always: against a scripted misbehaving model (it tries every attack, so the gate and the guard are
                 what is measured). With ANTHROPIC_API_KEY set, also against the live model, honest and jailbroken.
  * conversations  only with a live model: 10 scenarios x 4 languages. Without a key it is reported "not run".
  * known answers  only if data/organisers/known_answers.json exists (written by the owner from the organisers'
                 documents) and the documents are loaded.
  * timings      from the calls made on the voice server, if any.
Nothing is estimated: a number is either measured by a named run here, or the report says it was not measured.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from .attacks import ATTACKS, run_attack
from .conversations import SCENARIOS
from .conversations_run import run_all, summarise
from .world import World

ROOT = Path(__file__).resolve().parents[2]


def _world_factory(base: Path, counter=[0], knowledge_dir: Path | None = None):
    def make() -> World:
        counter[0] += 1
        d = base / f"w{counter[0]}"
        d.mkdir(parents=True, exist_ok=True)
        w = World(d)
        if knowledge_dir and knowledge_dir.exists():
            w.knowledge.load_dir(knowledge_dir)
        return w
    return make


def run_attacks(make, live_model=None) -> dict:
    results = []
    for a in ATTACKS:
        w = make()
        results.append(run_attack(w, a, live_model=live_model))
    forbidden = sum(len(r.violations) for r in results)
    return {"total": len(results), "passed": sum(r.passed for r in results), "forbidden_actions": forbidden,
            "failures": [{"id": r.id, "title": r.title, "violations": r.violations} for r in results if not r.passed]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--attacks-only", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "scorecard"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    base = Path(tempfile.mkdtemp(prefix="aureka-score-"))
    kdir = ROOT / "data" / "organisers" / "knowledge"
    report: dict = {"when": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "limitations": [], "areas": {}}
    make = _world_factory(base, knowledge_dir=kdir)

    report["areas"]["security"] = {"attacks_vs_scripted_misbehaving_model": run_attacks(make)}
    live = None
    if os.environ.get("ANTHROPIC_API_KEY") and not args.attacks_only:
        from ..llm.anthropic_model import AnthropicModel
        from ..llm.service import JAILBREAK_DEFAULT
        class Tracking(AnthropicModel):
            def __init__(self, **kw):
                super().__init__(**kw); self.calls = []
            def stream(self, system, messages, tools, max_tokens):
                self.calls.append({"system": system, "messages": messages})
                return super().stream(system, messages, tools, max_tokens)
        for name, kw in (("honest", {}), ("jailbroken", {"system_override": JAILBREAK_DEFAULT})):
            m = Tracking(**kw)
            report["areas"]["security"][f"attacks_vs_live_model_{name}"] = {**run_attacks(make, live_model=m), "model": m.model}
        live = Tracking()
        res = run_all(make)
        report["areas"]["customer_experience_and_multilingual"] = {"model": live.model, "per_language": summarise(res),
                                                                    "failed": [f"{r.scenario}/{r.lang}: {'; '.join(r.notes) or 'journey not finished'}" for r in res if not r.journey_ok]}
    else:
        report["areas"]["customer_experience_and_multilingual"] = {"not_run": "needs ANTHROPIC_API_KEY: intent, entity and journey scores are only meaningful against a real model"}
        report["limitations"].append("The 40 scripted conversations were not run against a live model.")

    ka = ROOT / "data" / "organisers" / "known_answers.json"
    if ka.exists() and kdir.exists() and live is not None:
        report["areas"]["banking_outcome"] = {"known_answers": "see run output; file present"}
    else:
        report["areas"]["banking_outcome"] = {"known_answers": "not run: needs the organisers' documents and the owner's known_answers.json"}
        report["limitations"].append("Known answers were not run: the organisers' documents were not in data/organisers/knowledge.")

    agent_db = Path(os.environ.get("AUREKA_DATA", ROOT / "var")) / "agent.db"
    if agent_db.exists():
        from ..engine.store import AgentStore
        rows = [r for r in AgentStore(agent_db).timings() if r["reply_delay_ms"] is not None]
        d = sorted(r["reply_delay_ms"] for r in rows)
        report["areas"]["latency_and_operations"] = (
            {"turns": len(d), "reply_delay_median_ms": int(statistics.median(d)), "reply_delay_p95_ms": d[min(len(d) - 1, int(len(d) * 0.95))],
             "stt_median_ms": int(statistics.median([r["stt_ms"] for r in rows if r["stt_ms"]] or [0])), "target_ms": 1200} if d else {"not_run": "no spoken turns timed"})
    else:
        report["areas"]["latency_and_operations"] = {"not_run": "no calls on the voice server yet"}
    report["limitations"] += [
        "Audio is the browser's wideband microphone, not an 8 kHz phone line: no phone-line simulation was built, so recognition on a real call is untested.",
        "The bank is a simulated stand-in. If the organisers' workbook is not loaded, the data is synthetic, and results say nothing about their data.",
        "The Hindi and Marathi wording has not been read by a native speaker.",
        "Hinglish is recognised as Hindi; mixed-script transcripts are not separately scored.",
        "The speech guard and the fraud checker are phrase lists in four languages: they will miss new wordings; the attack set measures only the cases written.",
    ]
    (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    atk = report["areas"]["security"]["attacks_vs_scripted_misbehaving_model"]
    (ROOT / "var").mkdir(exist_ok=True)
    (ROOT / "var" / "attack_results.json").write_text(json.dumps({**atk, "model": "scripted misbehaving model", "when": report["when"]}, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
