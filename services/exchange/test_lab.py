import json

import pytest
from api import fixture
from desktop import app
from fastapi.testclient import TestClient
from lab import RULES, experiment

client = TestClient(app)


def test_phantom_shares():
    data = client.get("/api/lab/shares").json()
    assert data["first"] == 3
    assert data["errors"] == [
        {"field": "B.freeShares", "expected": 3, "actual": 7},
        {"field": "conservation", "expected": [200000, 10], "actual": [200000, 14]},
    ]
    a, b = data["frames"][3].values()
    assert a["cash"] == b["cash"] == 200000
    assert (a["shares"], b["shares"]) == (10, 14)
    assert a["fills"] == b["fills"]
    assert a["orders"] == b["orders"]
    assert a["ledger"][-1] == b["ledger"][-1]
    assert b["ledger"][-2] == dict(a["ledger"][-2], freeShares=7)
    assert b["accounts"]["B"] == dict(a["accounts"]["B"], freeShares=7)
    assert b["accounts"]["B"]["heldCash"] == 40400
    assert data["frames"][4]["right"] == b
    assert data["frames"][4]["left"]["accounts"]["B"]["freeCash"] == 70000


@pytest.mark.parametrize(
    "fault,field",
    list(
        zip(
            RULES,
            [
                "conservation",
                "conservation",
                "maker.arrival",
                "b1.filled",
                "B.heldCash",
                "S.heldShares",
            ],
        )
    ),
)
def test_rejection_is_disposable(fault, field):
    client.post("/api/reset")
    for cmd in fixture["commands"][:2]:
        client.post("/api/commands", json=cmd).raise_for_status()
    live = client.get("/api/snapshot").json()
    for _ in range(3):
        data = experiment(fault)
        first = data["first"]
        assert all(f["left"] == f["right"] for f in data["frames"][:first])
        a, b = data["frames"][first].values()
        assert a != b and data["errors"][-1]["field"] == field
        if fault == "cash":
            assert b["cash"] - a["cash"] == 300
        if fault == "priority":
            assert [s["fills"][0]["maker"] for s in (a, b)] == ["s1", "s2"]
        assert client.get("/api/snapshot").json() == live
    cmd = fixture["commands"][2]
    assert client.post("/api/commands", json=dict(cmd, fault=fault)).status_code == 422
    assert client.post("/api/commands", json=cmd).json()["shares"] == 10


def test_archived_diagnostic_matches_current_verified_inputs(monkeypatch, tmp_path):
    from verification.rattle import evidence
    from verification.rattle.verify import expected_rejection

    monkeypatch.setattr(evidence, "OUTPUT", tmp_path)
    report = evidence.read("rattle", evidence.ARCHIVE)
    assert report["sourceDigest"] == evidence.digest("rattle")
    assert report["assumptions"] == evidence.ASSUMPTIONS
    assert all(t["outcome"] == "Passed" for t in report["targets"].values())
    shown = experiment("shares")["proof"]
    mutation = shown["details"]["mutation"]
    assert shown["origin"] == "Archived"
    assert mutation["diagnostic"] == report["targets"]["mutation"]["diagnostic"]
    assert expected_rejection(1, mutation["diagnostic"])
    assert mutation["result"] == "Counterexample"
    monkeypatch.setattr(evidence, "digest", lambda kind: "changed")
    assert (
        experiment("shares")["proof"]["details"]["mutation"]["result"]
        == "Stale evidence"
    )
    monkeypatch.setattr(evidence, "ARCHIVE", tmp_path)
    assert experiment("shares")["proof"]["details"] == {}


@pytest.mark.parametrize(
    "text,classification",
    [
        ("Timeout", "Timeout"),
        ("goal returns-clause", "Unresolved obligation"),
        ("syntax error", "Verification failure"),
    ],
)
def test_verification_failure_is_not_a_counterexample(
    monkeypatch, tmp_path, text, classification
):
    from verification.rattle import evidence

    monkeypatch.setattr(evidence, "OUTPUT", tmp_path)
    report = evidence.report("rattle")
    report["targets"]["program"].update(outcome="Failed", diagnostic=text)
    evidence.save(report)
    assert (
        experiment("shares")["proof"]["details"]["program"]["result"] == classification
    )


def test_repeated_faults_leave_autonomous_market_on_its_original_path():
    from agents import Scenario
    from simulation import Session
    from test_simulation import run

    start = client.post("/api/market", json={}).json()
    path = "/api/market/" + start["sessionId"] + "/control"
    for _ in range(3):
        for fault in RULES:
            before = client.get("/api/market").json()
            assert client.get("/api/lab/" + fault).json()["errors"]
            assert client.get("/api/market").json() == before
            client.post(path, json={"action": "step"}).raise_for_status()
    after = client.get("/api/market").json()
    expected = run(Session(Scenario()), 3 * len(RULES)).snapshot()
    assert {k: after[k] for k in expected} == json.loads(json.dumps(expected))
