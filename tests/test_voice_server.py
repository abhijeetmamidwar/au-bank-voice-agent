from fastapi.testclient import TestClient

from aureka.evalset.world import World
from aureka.llm.scripted import say, tool
from aureka.voice.server import create_apps
from aureka.voice.speech import NoSpeech


def _client(world):
    app, control = create_apps(world.engine, NoSpeech())
    return TestClient(app), TestClient(control)


def test_call_over_websocket_with_the_greeting_once(tmp_path):
    w = World(tmp_path)
    c, _ = _client(w)
    with c.websocket_connect("/ws/call?persona=C1001&code=demo") as ws:
        ready = ws.receive_json()
        assert ready["type"] == "ready" and ready["stt"] is False
        first = ws.receive_json()
        assert first["type"] == "say" and first["kind"] == "greeting"
        w.model.push([say("Hello Savitri, how can I help?")])
        ws.send_json({"type": "text", "text": "hello"})
        reply = ws.receive_json()
        assert reply["type"] == "say" and reply["source"] == "model"
        ws.send_json({"type": "hangup"})


def test_wrong_join_code_is_refused(tmp_path):
    w = World(tmp_path)
    c, _ = _client(w)
    with c.websocket_connect("/ws/call?persona=C1001&code=nope") as ws:
        assert ws.receive_json()["type"] == "error"


def test_browser_cannot_choose_a_phone_number(tmp_path):
    w = World(tmp_path)
    c, _ = _client(w)
    with c.websocket_connect("/ws/call?persona=9000000001&code=demo") as ws:
        # a raw number is not a persona; the server closes without starting a call
        try:
            ws.receive_json()
            assert False, "expected a close"
        except Exception:
            pass
    assert not w.engine.sessions


def test_control_api_needs_the_code_and_shows_state(tmp_path):
    w = World(tmp_path)
    _, ctl = _client(w)
    assert ctl.get("/control/state").status_code == 401
    r = ctl.get("/control/state", headers={"X-Control-Code": "operator"})
    assert r.status_code == 200 and r.json()["label"].startswith("Simulated")


def test_tamper_switch_is_caught_by_verify(tmp_path):
    w = World(tmp_path)
    c, ctl = _client(w)
    with c.websocket_connect("/ws/call?persona=C1001&code=demo") as ws:
        ws.receive_json(); ws.receive_json()
        ws.send_json({"type": "hangup"})
    h = {"X-Control-Code": "operator"}
    assert ctl.get("/control/audit", headers=h).json()["ok"] is True
    ctl.post("/control/tamper", headers=h)
    res = ctl.get("/control/audit", headers=h).json()
    assert res["ok"] is False and "BROKEN" in res["verify"]
