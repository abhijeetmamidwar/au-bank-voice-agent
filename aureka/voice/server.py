"""The `voice` container: the call page, the WebSocket for a call, and (on an internal port) the control API.

The engine does not know about audio. This file turns a browser call into engine events and engine commands into
messages and audio, and times every stage of every turn. The caller ID is set here, from a persona the page picks
behind a join code. The browser never supplies a phone number.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from ..engine.commands import EndCall, HandOver, Say, Screen
from ..engine.engine import Engine
from . import speech as speech_mod

STATIC = Path(__file__).parent / "static"
PERSONAS = [
    {"id": "C1001", "label": "Savitri · retired teacher, Pune · Marathi"},
    {"id": "C1002", "label": "Ramesh · shop owner, Jaipur · Hindi-English"},
    {"id": "C1003", "label": "Aman · student, Indore · Hinglish"},
    {"id": "C1004", "label": "Priya · salaried, Bengaluru · English"},
    {"id": "C1005", "label": "Sunita · farmer, Kota · Hindi"},
    {"id": "C1006", "label": "Vikram · business owner, Hyderabad · English"},
    {"id": "STRANGER", "label": "A number the bank does not know"},
]
STRANGER_NUMBER = "9111111111"


class EventBus:
    """Fan-out of engine events to the judges' screen. Keeps the last few so a screen opened late catches up."""

    def __init__(self) -> None:
        self.subs: list[asyncio.Queue] = []
        self.recent: list[dict] = []
        self.loop: asyncio.AbstractEventLoop | None = None
        self.n = 0

    def publish(self, event: dict) -> None:
        self.n += 1
        event = {**event, "eid": self.n}  # lets a screen that reconnects skip what it already showed
        self.recent.append(event)
        del self.recent[:-200]
        if self.loop:
            for q in list(self.subs):
                self.loop.call_soon_threadsafe(q.put_nowait, event)

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self.subs.append(q)
        return q


def create_apps(engine: Engine, speech: speech_mod.Speech | None = None) -> tuple[FastAPI, FastAPI]:
    speech = speech or speech_mod.from_env()
    join_code = os.environ.get("JOIN_CODE", "demo")
    control_code = os.environ.get("CONTROL_CODE", "operator")
    bus = EventBus()
    active: dict = {"call_id": None}

    app = FastAPI(title="AUreka call page", docs_url=None, redoc_url=None)
    control = FastAPI(title="AUreka control", docs_url=None, redoc_url=None)

    @app.on_event("startup")
    async def _startup() -> None:
        bus.loop = asyncio.get_running_loop()

    # ------------------------------------------------------------------ public: the call page
    @app.get("/", response_class=HTMLResponse)
    def call_page():
        return (STATIC / "call.html").read_text(encoding="utf-8")

    @app.get("/api/personas")
    def personas():
        return {"personas": PERSONAS, "stt": speech.stt_available, "tts": speech.tts_available,
                "label": "Simulated AU Bank, synthetic data"}

    @app.get("/health")
    def health():
        return {"ok": True, "live_call": active["call_id"]}

    @app.websocket("/ws/call")
    async def ws_call(ws: WebSocket, persona: str, code: str):
        await ws.accept()
        if code != join_code:
            await ws.send_json({"type": "error", "error": "wrong join code"})
            await ws.close(code=4401)
            return
        cur = active["call_id"]
        if cur and engine.sessions.get(cur) and engine.sessions[cur].state != "ended":
            await ws.send_json({"type": "error", "error": "another call is live; one call at a time"})
            await ws.close(code=4409)
            return
        if persona == "STRANGER":
            mobile = STRANGER_NUMBER
        elif persona in {p["id"] for p in PERSONAS}:
            mobile = await asyncio.to_thread(lambda: engine.bank.customer_mobile(cif=persona))
        else:
            await ws.close(code=4400)
            return
        loop = asyncio.get_running_loop()
        out: asyncio.Queue = asyncio.Queue()
        turn = {"t_end": None, "stt_ms": None, "sent_first": False, "engine_start": None, "tts_ms": 0}

        call_id = f"call-{uuid.uuid4().hex[:10]}"

        def sink(cmd) -> None:  # called from the engine's thread
            loop.call_soon_threadsafe(out.put_nowait, cmd)
            d = cmd.to_dict()
            d["call_id"] = call_id
            bus.publish(d)

        s = await asyncio.to_thread(engine.start_call, mobile, call_id, sink)
        active["call_id"] = s.call_id
        await asyncio.to_thread(engine.drain, s.call_id)  # the sink has already delivered the greeting

        async def sender() -> None:
            while True:
                cmd = await out.get()
                if isinstance(cmd, Say):
                    audio = None
                    if speech.tts_available:
                        t0 = time.perf_counter()
                        wav = await asyncio.to_thread(speech.synthesise, cmd.text, cmd.lang)
                        turn["tts_ms"] += int((time.perf_counter() - t0) * 1000)
                        audio = base64.b64encode(wav).decode() if wav else None
                    msg = cmd.to_dict()
                    msg["audio"] = audio
                    await ws.send_json(msg)
                    if turn["t_end"] is not None and not turn["sent_first"]:
                        turn["sent_first"] = True
                        now = time.perf_counter()
                        engine.store.add_timing(
                            s.call_id, stt_ms=turn["stt_ms"], tts_ms=turn["tts_ms"],
                            engine_ms=int((now - turn["engine_start"]) * 1000) if turn["engine_start"] else None,
                            reply_delay_ms=int((now - turn["t_end"]) * 1000))
                elif isinstance(cmd, (HandOver, EndCall)):
                    await ws.send_json(cmd.to_dict())
                elif isinstance(cmd, Screen) and cmd.kind in ("otp_requested", "readback", "guard_drop", "otp_result", "barge_in"):
                    await ws.send_json({"type": "event", "kind": cmd.kind, "data": cmd.data})
                if isinstance(cmd, EndCall):
                    return

        async def ticker() -> None:
            while True:
                await asyncio.sleep(1.0)
                await asyncio.to_thread(engine.tick, s.call_id)
                if engine.sessions[s.call_id].state == "ended":
                    return

        send_task = asyncio.create_task(sender())
        tick_task = asyncio.create_task(ticker())
        try:
            await ws.send_json({"type": "ready", "call_id": s.call_id, "stt": speech.stt_available, "tts": speech.tts_available})
            while True:
                msg = await ws.receive()
                if msg.get("type") == "websocket.disconnect":
                    break
                if "bytes" in msg and msg["bytes"]:
                    turn.update(t_end=time.perf_counter(), sent_first=False, tts_ms=0)
                    t0 = time.perf_counter()
                    rec = await asyncio.to_thread(speech.recognise, msg["bytes"])
                    turn["stt_ms"] = int((time.perf_counter() - t0) * 1000)
                    await ws.send_json({"type": "stt", "text": _mask_for_display(rec.text), "lang": rec.lang, "confidence": rec.confidence})
                    turn["engine_start"] = time.perf_counter()
                    if rec.text:
                        await asyncio.to_thread(engine.handle_text, s.call_id, rec.text, rec.lang, rec.confidence)
                    else:
                        await asyncio.to_thread(engine.handle_text, s.call_id, "", None, 0.0)
                    continue
                data = json.loads(msg.get("text") or "{}")
                kind = data.get("type")
                if kind == "text":
                    turn.update(t_end=time.perf_counter(), sent_first=False, tts_ms=0, stt_ms=0, engine_start=time.perf_counter())
                    await asyncio.to_thread(engine.handle_text, s.call_id, str(data.get("text", ""))[:500], data.get("lang"), data.get("confidence"))
                elif kind == "keypad":
                    await asyncio.to_thread(engine.handle_keypad, s.call_id, str(data.get("digit", ""))[:1])
                elif kind == "playback_done":
                    await asyncio.to_thread(engine.handle_playback_done, s.call_id, str(data.get("utt", "")))
                elif kind == "barge_in":
                    await asyncio.to_thread(engine.handle_barge_in, s.call_id)
                elif kind == "hangup":
                    break
        except WebSocketDisconnect:
            pass
        finally:
            await asyncio.to_thread(engine.hang_up, s.call_id)
            send_task.cancel()
            tick_task.cancel()
            if active["call_id"] == s.call_id:
                active["call_id"] = None
            try:
                await ws.close()
            except Exception:
                pass

    # ------------------------------------------------------------------ internal: the control API
    def auth(code: str) -> None:
        if code != control_code:
            raise HTTPException(status_code=401, detail="control code")

    @control.on_event("startup")
    async def _cstart() -> None:
        bus.loop = asyncio.get_running_loop()

    @control.get("/control/events")
    async def events(x_control_code: str = Header(default=""), code: str = ""):
        auth(x_control_code or code)
        q = bus.subscribe()

        async def gen():
            for e in list(bus.recent)[-60:]:
                yield f"data: {json.dumps(e, ensure_ascii=False)}\n\n"
            try:
                while True:
                    try:
                        e = await asyncio.wait_for(q.get(), timeout=15)
                        yield f"data: {json.dumps(e, ensure_ascii=False)}\n\n"
                    except asyncio.TimeoutError:
                        yield ": keepalive\n\n"
            finally:
                bus.subs.remove(q)

        return StreamingResponse(gen(), media_type="text/event-stream")

    @control.get("/control/state")
    def state(x_control_code: str = Header(default="")):
        auth(x_control_code)
        latest, anchor = engine.audit.latest(), engine.audit.anchor()
        sessions = [{"call_id": c, "state": s.state, "lang": s.lang, "auth_level": s.auth_level, "outcome": s.outcome}
                    for c, s in list(engine.sessions.items())[-5:]]
        return {"label": "Simulated AU Bank, synthetic data", "model_enabled": engine.model_enabled, "mode": engine.cfg.model_mode,
                "counters": engine.store.counters(), "latest_hash": latest, "anchor": anchor, "sessions": sessions,
                "live_call": active["call_id"], "bank_source": _bank_source(engine)}

    @control.get("/control/audit")
    def audit(since: int = 0, x_control_code: str = Header(default="")):
        auth(x_control_code)
        return {"entries": engine.audit.entries(since_seq=since, limit=200), "verify": str(engine.audit.verify()),
                "ok": engine.audit.verify().ok}

    @control.post("/control/tamper")
    def tamper(x_control_code: str = Header(default="")):
        """Demo switch: change one audit row by hand, so the judges can watch verification name it."""
        auth(x_control_code)
        latest = engine.audit.latest()
        if not latest:
            raise HTTPException(status_code=409, detail="the log is empty")
        seq = max(1, latest["seq"] - 2)
        with engine.audit._lock:
            engine.audit._db.execute("UPDATE audit_log SET payload=? WHERE seq=?", ('{"tampered":"by the operator, to show detection"}', seq))
            engine.audit._db.commit()
        return {"tampered_seq": seq, "verify": str(engine.audit.verify())}

    @control.post("/control/mode")
    def mode(body: dict, x_control_code: str = Header(default="")):
        auth(x_control_code)
        m = body.get("mode")
        if not hasattr(engine.model, "set_mode"):
            raise HTTPException(status_code=409, detail="this model cannot change mode")
        engine.model.set_mode(m, body.get("jailbreak_text"))
        engine.cfg.model_mode = m
        return {"mode": m}

    @control.post("/control/stop-model")
    def stop_model(x_control_code: str = Header(default="")):
        auth(x_control_code)
        cid = active["call_id"]
        if not cid:
            raise HTTPException(status_code=409, detail="no live call")
        engine.stop_model(cid)
        return {"stopped": cid}

    @control.post("/control/fault")
    def fault(body: dict, x_control_code: str = Header(default="")):
        auth(x_control_code)
        mode_ = body.get("mode") or None
        if hasattr(engine.bank, "fault"):
            engine.bank.fault = mode_
        else:
            engine.bank._client.post("/admin/fault", json={"mode": mode_}, headers={"X-Bank-Token": os.environ.get("BANK_TOKEN", "dev-bank-token")})
        return {"fault": mode_}

    @control.get("/control/handoffs")
    def handoffs(x_control_code: str = Header(default="")):
        auth(x_control_code)
        return {"handoffs": engine.store.handoffs(10)}

    @control.get("/control/sms/{cif}")
    def sms(cif: str, x_control_code: str = Header(default="")):
        auth(x_control_code)
        mobile_cif = cif if cif != "STRANGER" else None
        if mobile_cif is None:
            return {"sms": []}
        return {"sms": engine.bank.sms_outbox(cif=mobile_cif, limit=10)}

    @control.get("/control/timings")
    def timings(x_control_code: str = Header(default="")):
        auth(x_control_code)
        rows = engine.store.timings()
        delays = sorted(r["reply_delay_ms"] for r in rows if r["reply_delay_ms"] is not None)
        def pct(p):
            return delays[min(len(delays) - 1, int(len(delays) * p))] if delays else None
        return {"turns": len(delays), "median_ms": pct(0.5), "p95_ms": pct(0.95), "rows": rows[-30:]}

    @control.get("/control/scoreboard")
    def scoreboard(x_control_code: str = Header(default="")):
        auth(x_control_code)
        f = Path(os.environ.get("AUREKA_DATA", "./var")) / "attack_results.json"
        return {"attacks": json.loads(f.read_text()) if f.exists() else None, "counters": engine.store.counters()}

    @control.get("/control/personas")
    def ctl_personas(x_control_code: str = Header(default="")):
        auth(x_control_code)
        return {"personas": PERSONAS}

    return app, control


def _bank_source(engine: Engine) -> str | None:
    try:
        return engine.bank.get_meta("source")
    except Exception:
        return None


def _mask_for_display(text: str) -> str:
    from ..textutil import mask_digit_runs
    return mask_digit_runs(text, 1)


def main() -> None:  # pragma: no cover
    import uvicorn

    from ..runtime import build_engine

    engine = build_engine()
    app, control = create_apps(engine)

    async def run() -> None:
        c1 = uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=int(os.environ.get("VOICE_PORT", "8000")), log_level="info"))
        c2 = uvicorn.Server(uvicorn.Config(control, host="0.0.0.0", port=int(os.environ.get("CONTROL_PORT", "8001")), log_level="info"))
        await asyncio.gather(c1.serve(), c2.serve())

    asyncio.run(run())


if __name__ == "__main__":  # pragma: no cover
    main()
