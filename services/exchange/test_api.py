from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import api
import pytest
from engine import Reference
from fastapi.testclient import TestClient

client = TestClient(api.app)
ask, buy, bid, cancel = api.fixture["commands"]


@pytest.fixture(autouse=True)
def reset():
    client.post("/api/reset")


def post(command):
    return client.post("/api/commands", json=command)


def read():
    return client.get("/api/snapshot").json()


def test_original_result_after_later_commands_and_reset():
    first = post(ask).json()
    latest = post(buy).json()
    retry = post(dict(ask, tif="GTC"))
    assert retry.headers["X-Command-Retry"] == "true"
    assert retry.json() == first
    assert latest["sequence"] == 2 and latest["volume"] == 7
    assert latest["orders"]["s1"]["arrival"] == 1
    assert post(dict(ask, qty=1)).json()["code"] == "COMMAND_CONFLICT"
    assert read() == latest
    assert post(bid).status_code == 200
    done = post(cancel).json()
    assert post(cancel).json() == done
    assert read() == done
    client.post("/api/reset")
    assert post(dict(ask, qty=1)).status_code == 200


def test_rejected_id_is_stable_even_when_order_becomes_cancellable():
    refused = post(cancel)
    assert refused.status_code == 409
    assert refused.json()["code"] == "UNKNOWN_ORDER"
    resting = post(bid).json()
    assert post(cancel).json() == refused.json()
    assert post(dict(cancel, owner="A")).json()["code"] == "COMMAND_CONFLICT"
    assert read() == resting
    assert post(dict(cancel, id="other")).status_code == 200


def test_concurrent_duplicate_submissions_commit_once():
    with ThreadPoolExecutor(max_workers=6) as pool:
        responses = list(pool.map(post, [ask] * 12))
    assert all(
        r.status_code == 200 and r.json() == responses[0].json() for r in responses
    )
    assert read()["commands"] == [ask]


def test_id_cap_allows_retries(monkeypatch):
    monkeypatch.setattr(api, "MAX_IDS", 2)
    first = post(ask).json()
    post(cancel)
    assert post(buy).json()["code"] == "ID_LIMIT"
    assert post(ask).json() == first
    assert read() == first


@pytest.mark.parametrize(
    "payload",
    [
        None,
        [],
        {},
        dict(ask, qty=1.0),
        dict(ask, qty=True),
        dict(ask, limitCents=0),
        dict(ask, limitCents="100.00"),
        dict(ask, kind="market", tif="GTC"),
        dict(cancel, qty=1),
        dict(ask, owner=False),
        dict(ask, symbol="HBR"),
    ],
)
def test_invalid_request_does_not_consume_id(payload):
    initial = read()
    res = post(payload)
    assert res.status_code == 422
    assert res.json()["code"] == "INVALID_COMMAND"
    assert read() == initial
    assert post(ask).status_code == 200


@pytest.mark.parametrize("broken", [True, False])
def test_first_failure_trace_and_clean_retry(monkeypatch, broken):
    class Fault(Reference):
        def settle(self, *args):
            if broken:
                buyer, seller = super().settle(*args)
                return replace(buyer, freeCash=0), seller
            raise RuntimeError("private implementation detail")

    before = post(ask).json()
    with monkeypatch.context() as patch:
        patch.setattr(api, "kernel", Fault())
        res = post(buy)
    assert res.status_code == 500
    assert res.json()["code"] == ("INVARIANT_FAILED" if broken else "INTERRUPTED")
    trace = res.json()["trace"]
    assert trace["command"] == "c2" and trace["sequence"] == 2
    if broken:
        assert (trace["field"], trace["expected"], trace["actual"]) == (
            "buyer.freeCash",
            700,
            0,
        )
    else:
        assert "private" not in res.text
    assert read() == before
    assert post(buy).json()["volume"] == 7


def test_out_of_range_kernel_diagnostic_is_exact_on_the_wire(monkeypatch):
    class Oversize(Reference):
        def fill(self, resting, incoming):
            return 2**53 + 1

    before = post(ask).json()
    monkeypatch.setattr(api, "kernel", Oversize())
    result = post(buy)
    assert result.status_code == 500
    assert result.json()["trace"]["actual"] == "9007199254740993"
    assert read() == before


def test_unknown_account_cannot_acquire_an_order_id():
    before = read()
    result = post(dict(ask, owner="Z"))
    assert result.status_code == 409
    assert result.json()["code"] == "UNKNOWN_OWNER"
    assert read() == before
    assert post(dict(ask, id="fresh")).json()["orders"]["s1"]["arrival"] == 1


def test_modes_are_explicit_and_never_accept_a_binary_path(monkeypatch):
    monkeypatch.setattr(api.evidence, "unavailable", lambda: "Unsupported host")
    info = client.get("/api/kernel").json()
    assert info["mode"] == "reference" and info["unavailable"] == "Unsupported host"
    for mode in ("compare", "rattle"):
        response = client.post("/api/kernel", json={"mode": mode})
        assert response.status_code == 503
        assert "Unsupported host" in response.json()["detail"]
        assert client.get("/api/kernel").json()["mode"] == "reference"
    response = client.post("/api/kernel", json={"mode": "rattle", "binary": "/tmp/foo"})
    assert response.status_code == 422
    assert post(ask).status_code == 200
    assert client.post("/api/kernel", json={"mode": "reference"}).status_code == 409


def test_compare_freeze_survives_reads_and_aborts_later_commands(monkeypatch):
    class Wrong(Reference):
        def settle(self, qty, price, limit, requested):
            buyer, seller = super().settle(qty, price, limit, requested)
            return replace(buyer, freeShares=requested), seller

    monkeypatch.setattr(api, "mode", "compare")
    monkeypatch.setattr(api, "kernel", api.Compare(Wrong()))
    monkeypatch.setattr(api, "frozen", None)
    monkeypatch.setattr(api.evidence, "unavailable", lambda: "Unavailable")
    first = post(ask).json()
    before = post(buy).json()
    failed = post(bid)
    assert failed.status_code == 503
    trace = failed.json()["trace"]
    assert (trace["field"], trace["expected"], trace["actual"]) == (
        "buyer.freeShares",
        3,
        7,
    )
    assert client.get("/api/kernel").json()["frozen"] == trace
    assert post(ask).json() == first
    assert post(cancel).json()["code"] == "KERNEL_FROZEN"
    assert read() == before
    client.post("/api/reset")
    assert post(ask).status_code == 503
    assert client.get("/api/kernel").json()["mode"] == "compare"
    assert (
        client.post("/api/kernel", json={"mode": "reference"}).json()["frozen"] is None
    )
    assert post(ask).status_code == 200


def test_browser_boundaries_and_streamed_body_limit():
    from local_only import MAX_REQUEST
    from starlette.websockets import WebSocketDisconnect

    before = post(ask).json()
    foreign = {"origin": "https://example.invalid"}
    assert client.post("/api/reset", headers=foreign).status_code == 403
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect("/api/market/x/stream", headers=foreign),
    ):
        pytest.fail("foreign socket accepted")
    assert (
        client.get("/api/snapshot", headers={"host": "example.invalid"}).status_code
        == 400
    )
    assert (
        client.post("/api/reset", content=iter([b"x" * MAX_REQUEST, b"y"])).status_code
        == 413
    )
    assert read() == before
    assert (
        client.post(
            "/api/reset", headers={"origin": "http://127.0.0.1:3000"}
        ).status_code
        == 200
    )
