from dataclasses import asdict

import pytest
from api import app, fixture
from engine import Reference
from fastapi.testclient import TestClient
from hypothesis import given
from hypothesis import strategies as st

client = TestClient(app)


def send(action):
    response = client.post("/api/commands", json=action)
    assert response.status_code == 200, response.text
    return response.json()


def test_ten_shares():
    state = client.post("/api/reset").json()
    for key in ("schemaVersion", "symbol", "referenceCents"):
        assert state[key] == fixture[key]
    assert state["example"] == fixture["commands"]

    def check_balances(key):
        assert {
            k: [v[f] for f in fixture["accountFields"]]
            for k, v in state["accounts"].items()
        } == fixture[key]
        assert (state["cash"], state["shares"]) == (200000, 10)

    check_balances("initial")
    for command in fixture["commands"][:3]:
        state = send(command)
    check_balances("afterC3")
    assert [
        {k: f[k] for k in ("maker", "taker", "qty", "priceCents")}
        for f in state["fills"]
    ] == fixture["expectedFills"]
    bid = state["orders"]["b1"]
    assert (bid["remaining"], bid["limitCents"], bid["side"]) == (4, 10100, "buy")
    assert [p["owner"] for p in state["ledger"] if p["trade"] == "t2"] == ["B", "S"]
    state = send(fixture["commands"][3])
    check_balances("afterC4")
    assert state["orders"]["b1"]["remaining"] == 0
    assert state["ledger"][-1]["heldCash"] == -40400
    assert state["ledger"][-1]["freeCash"] == 40400
    assert client.get("/api/snapshot").json() == state


@pytest.mark.parametrize(
    "cmd,reason",
    [
        (dict(fixture["commands"][1], qty=11), "cash"),
        (dict(fixture["commands"][3], order="s1"), "owner"),
        (dict(fixture["commands"][0], order="s2", id="c2"), "shares"),
        (dict(fixture["commands"][1], qty=True), None),
    ],
)
def test_rejections(cmd, reason):
    client.post("/api/reset")
    before = send(fixture["commands"][0])
    response = client.post("/api/commands", json=cmd)
    assert response.status_code == (409 if reason else 422)
    if reason:
        assert reason in response.json()["detail"]
    assert client.get("/api/snapshot").json() == before


@given(st.integers(1, 10), st.integers(1, 10000), st.integers(0, 1000))
def test_reference_settlement(qty, price, improvement):
    buyer, seller = Reference().settle(qty, price, price + improvement, qty)
    assert list(asdict(buyer).values()) == [
        qty * improvement,
        -qty * (price + improvement),
        qty,
        0,
    ]
    assert list(asdict(seller).values()) == [qty * price, 0, 0, -qty]
