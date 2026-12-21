"""Run explicitly with make rattle-smoke after a successful local Linux gate."""

import json

import api
from compare_traces import golden
from engine import Reference, check
from fastapi.testclient import TestClient
from simulation import END


def exercise_session(client, mode, expected):
    client.post("/api/reset").raise_for_status()
    selected = client.post("/api/kernel", json={"mode": mode})
    if not selected.is_success:
        raise RuntimeError(selected.json())
    check("selected kernel", mode, selected.json()["mode"])
    child = api.process
    serial = child.serial if child else 0
    for command, snapshot in zip(api.fixture["commands"], expected, strict=True):
        response = client.post("/api/commands", json=command)
        response.raise_for_status()
        check(command["id"], snapshot, response.json())
    if mode != "reference":
        check("persistent kernel", True, child is not None and api.process is child)
        check("kernel decisions", True, child.serial > serial)
        serial = child.serial
    # After cancellation, retry every ID. The original fill must never run again.
    for command, snapshot in zip(api.fixture["commands"], expected, strict=True):
        retry = client.post("/api/commands", json=command)
        check("retry", "true", retry.headers.get("X-Command-Retry"))
        check("receipt", snapshot, retry.json())
    check("latest snapshot", expected[-1], client.get("/api/snapshot").json())
    check("no repeated decision", serial, child.serial if child else 0)
    check("active", None, client.get("/api/kernel").json()["frozen"])
    return {"mode": mode, "framesIncludingProbe": serial, "retries": len(expected)}


def exercise_market(client, mode):
    """Drive the public step route, including the halt and all 60 closed ticks."""
    response = client.post("/api/market", json={})
    response.raise_for_status()
    initial = response.json()
    check("market mode", mode, initial["mode"])
    sid = initial["sessionId"]
    child = api.market.child
    serial = child.serial if child else 0
    if mode != "reference":
        check("dedicated process", True, child is not None and child is not api.process)
    for tick in range(1, END + 1):
        step = client.post(f"/api/market/{sid}/control", json={"action": "step"})
        step.raise_for_status()
        check("market tick", tick, step.json()["tick"])
    frame = client.get("/api/market").json()
    check("market session", sid, frame.pop("sessionId"))
    check("terminal mode", mode, frame.pop("mode"))
    check("market frozen", None, frame["frozen"])
    check("market closed", True, frame["complete"])
    for event in frame["events"]:
        check("event session", sid, event.pop("sessionId"))
    check(
        "trigger",
        ["t181"],
        [e["trade"] for e in frame["events"] if e["kind"] == "halt"],
    )
    check(
        "reopened", [720], [e["tick"] for e in frame["events"] if e["kind"] == "reopen"]
    )
    if child:
        check(
            "market decisions",
            True,
            api.market.child is child and child.serial > serial,
        )
    print(
        json.dumps(
            {
                "mode": mode,
                "marketFrames": child.serial if child else 0,
                "marketEvents": frame["sequence"],
                "volume": frame["volume"],
            }
        )
    )
    return frame


if __name__ == "__main__":
    expected = golden(Reference())
    reference = None
    with TestClient(api.app) as client:
        for mode in ("reference", "compare", "rattle"):
            print(json.dumps(exercise_session(client, mode, expected)))
            frame = exercise_market(client, mode)
            if mode == "reference":
                reference = frame
            else:
                check("complete market snapshot", True, frame == reference)
            check(
                "independent ten-share book",
                expected[-1],
                client.get("/api/snapshot").json(),
            )
    print(json.dumps(expected[-1]["fills"]))
