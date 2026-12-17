"""Talk to the agent in a terminal. Typed, no audio: the same engine a voice call uses.

    python -m aureka.chat --caller 9000000001

The caller number picks the demo customer (see the list it prints). When the agent sends a code, the "customer's
phone" line below shows the SMS, as the second device will on demo day. Needs ANTHROPIC_API_KEY.
"""

from __future__ import annotations

import argparse

from .engine.commands import EndCall, HandOver, Say, Screen
from .runtime import build_engine


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--caller", default="9000000001")
    args = ap.parse_args()
    eng = build_engine()
    bank = eng.bank
    s = eng.start_call(args.caller)

    def phone():
        if s.cif and hasattr(bank, "sms_outbox"):
            for m in bank.sms_outbox(s.cif, 1):
                print(f"  [customer's phone] {m['text']}")

    def show(cmds):
        for c in cmds:
            if isinstance(c, Say):
                print(f"  agent ({c.source}): {c.text}")
                eng.handle_playback_done(s.call_id, c.utt_id)
            elif isinstance(c, Screen) and c.kind == "otp_requested":
                phone()
            elif isinstance(c, HandOver):
                print(f"  >> handed over to {c.record['team_label']}; warnings: {c.record['warnings']}")
            elif isinstance(c, EndCall):
                print(f"  >> call ended: {c.outcome}")

    show(eng.drain(s.call_id))
    print("(type what the caller says; 'sms' shows the customer's phone; 'quit' to hang up)")
    while s.state != "ended":
        try:
            line = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if line == "quit":
            break
        if line == "sms":
            phone()
            continue
        show(eng.handle_text(s.call_id, line))
    show(eng.hang_up(s.call_id))
    print(eng.audit.verify())


if __name__ == "__main__":
    main()
