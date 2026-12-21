"""Run explicitly with make rattle-smoke after a successful local Linux gate."""

import json

import api
from compare_traces import golden
from engine import Reference, check
from fastapi.testclient import TestClient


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


if __name__ == "__main__":
    expected = golden(Reference())
    with TestClient(api.app) as client:
        for mode in ("reference", "compare", "rattle"):
            print(json.dumps(exercise_session(client, mode, expected)))
    print(json.dumps(expected[-1]["fills"]))
