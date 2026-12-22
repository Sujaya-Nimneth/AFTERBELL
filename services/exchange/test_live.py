import pytest
from api import app
from fastapi import HTTPException
from fastapi.testclient import TestClient
from live import Control, Market
from test_simulation import order


def playback(speed):
    m = Market()
    now = 0
    m.control(Control(action="play", speed=speed), now)
    while m.session.tick < 600:
        now += 1_000_000_000
        m.advance(now)
    m.session.submit(order("manual", "buy", 1))
    m.control(Control(action="pause"), now)
    now += 100_000_000_000
    m.advance(now)
    assert m.session.tick == 600
    m.control(Control(action="step"), now)
    assert m.session.tick == 601
    m.control(Control(action="play"), now)
    while m.session.running:
        now += 1_000_000_000
        m.advance(now)
    return m.session


def test_wall_speed_is_not_economic_time():
    slow, fast = playback(1), playback(20)
    assert slow.tick == fast.tick == 780
    assert slow.events == fast.events
    assert slow.book == fast.book


def test_lifecycle():
    with TestClient(app) as client:
        assert client.post("/api/market", json={"seed": False}).status_code == 422
        snap = client.post("/api/market", json={}).json()
        base = "/api/market/" + snap["sessionId"]
        assert client.get("/api/market").json() == snap
        with client.websocket_connect(
            base + "/stream?after=" + str(snap["sequence"])
        ) as ws:
            assert ws.receive_json()["events"] == []
            cmd = order("mine", "buy", 10000).model_dump()
            assert (
                client.post(
                    base + "/orders", json={**cmd, "owner": "maker-1"}
                ).status_code
                == 403
            )
            receipt = client.post(base + "/orders", json=cmd).json()
            packet = ws.receive_json()
            assert packet["events"][0]["sequence"] == snap["sequence"] + 1
            assert packet["events"][0]["commandId"] == "mine"
            assert client.post(base + "/orders", json=cmd).json() == receipt
            assert (
                client.get(base + "/events?after=" + str(snap["sequence"])).json()
                == packet["events"]
            )
            assert client.post(base + "/control", json={"action": "step"}).json() == {
                "tick": 1
            }
            assert ws.receive_json()["tick"] == 1
            client.post("/api/market", json={})
            assert ws.receive_json() == {"resync": True}
        assert client.post(base + "/orders", json=cmd).status_code == 409


def test_freeze():
    m = Market()

    def broken():
        raise RuntimeError()

    m.guard(broken)
    assert m.session.frozen
    with pytest.raises(HTTPException, match="Session over"):
        m.control(Control(action="play"), 0)


def test_two_listeners_rapid_steps_then_disconnect():
    from live import market

    with TestClient(app) as client:
        snap = client.post("/api/market", json={}).json()
        base = "/api/market/" + snap["sessionId"]
        for invalid in (True, 1.0, "1"):
            assert (
                client.post(
                    base + "/control", json={"action": "speed", "speed": invalid}
                ).status_code
                == 422
            )
        with (
            client.websocket_connect(base + "/stream") as a,
            client.websocket_connect(base + "/stream") as b,
        ):
            assert a.receive_json() == b.receive_json() == snap
            for _ in range(12):
                client.post(
                    base + "/control", json={"action": "step"}
                ).raise_for_status()
            expected = client.get("/api/market").json()
            for ws in (a, b):
                events = snap["events"].copy()
                while True:
                    frame = ws.receive_json()
                    events.extend(frame["events"])
                    if frame["tick"] == 12:
                        break
                assert events == expected["events"]
    assert not market.listeners
