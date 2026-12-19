"""Start the whole demo (bank, engine, call page, control API, console) in one process on free ports.

    python -m demo.serve            -> writes demo/ports.json and prints the addresses

Free ports are taken from the 27830 block upward, so nothing that is already running is disturbed."""

from __future__ import annotations

import asyncio
import json
import socket
import tempfile
from pathlib import Path

import uvicorn

from aureka.console.server import create_app
from aureka.evalset.world import World
from aureka.voice.server import create_apps
from demo.macvoice import MacSpeech
from demo.model import DemoModel

import datetime
import os


def free_ports(n: int, start: int = 27830) -> list[int]:
    got: list[int] = []
    p = start
    while len(got) < n and p < 27870:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", p)) != 0:
                got.append(p)
        p += 1
    if len(got) < n:
        raise SystemExit("no free ports in 27830-27869")
    return got


async def main() -> None:
    call_port, control_port, console_port = free_ports(3)
    work = Path(tempfile.mkdtemp(prefix="aureka-demo-"))
    w = World(work)
    w.engine.model = DemoModel()
    now = lambda: datetime.datetime.now(datetime.timezone.utc)  # a real clock, so timers behave
    w.engine.clock = now
    for part in (w.audit, w.store, w.bank):
        part._clock = now
    w.engine.otp.store = w.store
    os.environ["JOIN_CODE"] = "demo"
    os.environ["CONTROL_CODE"] = "operator"
    app, control = create_apps(w.engine, MacSpeech())
    console = create_app(f"http://127.0.0.1:{control_port}")
    Path(__file__).with_name("ports.json").write_text(json.dumps({"call": call_port, "control": control_port, "console": console_port, "work": str(work)}))
    print(f"call page    http://127.0.0.1:{call_port}   (join code: demo)")
    print(f"control room http://127.0.0.1:{console_port}   (operator code: operator)")
    servers = [uvicorn.Server(uvicorn.Config(a, host="127.0.0.1", port=p, log_level="warning")) for a, p in ((app, call_port), (control, control_port), (console, console_port))]
    await asyncio.gather(*(s.serve() for s in servers))


if __name__ == "__main__":
    asyncio.run(main())
