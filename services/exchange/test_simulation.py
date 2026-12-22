import json
from math import log
from pathlib import Path

import pytest
from agents import Event, Scenario
from domain import MAX_SEQUENCE, Balance, Cancel, Limit
from engine import Reference, Rejected, reconcile
from rattle import Compare
from simulation import Session

fixture = json.loads(
    (Path(__file__).resolve().parents[2] / "scenarios/flash-crash.json").read_text()
)


def run(s, end=780):
    while s.tick < end and not s.complete:
        s.step()
    return s


def test_fixture_control_and_ledger():
    s = run(Session(Scenario(**fixture["config"]), Compare(Reference())))
    e = fixture["expected"]
    assert all(s.kernel.calls.values())
    assert s.events == run(Session(Scenario())).events
    (halt,) = [v for v in s.events if v["kind"] == "halt"]
    assert (halt["tick"], halt["trade"], halt["until"]) == (
        e["tick"],
        e["trade"],
        e["reopen"],
    )
    trigger = s.events[halt["sequence"] - 2]["fill"]
    assert trigger["id"] == e["trade"]
    for key in ("qty", "priceCents", "maker", "taker"):
        assert trigger[key] == e[key]
    assert s.events[halt["sequence"]]["posting"]["freeShares"] == e["release"]
    assert [v["tick"] for v in s.events if v["kind"] == "reopen"] == [720]
    assert any(v["kind"] == "cancel" and v["tick"] == 661 for v in s.events)
    assert not any(660 < v["tick"] < 720 and v["kind"] == "fill" for v in s.events)
    assert s.stats.last == e["close"] and s.book.volume == e["volume"]
    assert s.book.totals() == s.book.opening == (170000000, 12800)
    assert sum(b["volume"] for b in s.stats.bars.values()) == s.book.volume
    assert sum(s.stats.activity.values()) == 2 * s.book.volume
    assert len({f["id"] for f in s.book.fills}) == len(s.book.fills)
    assert not [v for v in s.events if v["kind"] == "rejected"]
    reconcile(s.book)
    for row in s.snapshot()["ranks"]:
        b = s.opening[row["name"]]
        assert row["pnl"] == row["value"] - b.freeCash - 10000 * b.freeShares
    normal = run(Session(Scenario(preset="Normal session")))
    assert not normal.halt_until
    assert [v for v in normal.events if v["tick"] < 660] == [
        v for v in s.events if v["tick"] < 660
    ]


def order(key, side, price, qty=1, owner="visitor"):
    return Limit(
        id=key,
        order=key,
        owner=owner,
        kind="limit",
        side=side,
        limitCents=price,
        qty=qty,
    )


def test_halt_permissions_and_retries():
    s = run(Session(Scenario()), 659)
    s.submit(order("reserve", "buy", 5))
    s.step()
    assert s.halted
    c = order("blocked", "sell", 10000)
    refusal = s.submit(c)
    assert refusal["code"] == "HALTED"
    s.submit(Cancel(kind="cancel", owner="visitor", id="c", order="reserve"))
    assert not s.book.accounts["visitor"].heldCash
    run(s, 719)
    assert s.halted
    s.step()
    assert not s.halted
    assert s.submit(c) == refusal
    with pytest.raises(Rejected):
        s.submit(order("blocked", "buy", 5))
    assert s.submit(order("new", "buy", 5))["kind"] == "limit"


def test_statistics_and_partial_execution():
    s = Session(Scenario(preset="Normal session", mix={"noise": 1}))
    assert s.snapshot()["last"] is None and not s.snapshot()["bars"]
    s.submit(order("b", "buy", 9998, 5))
    s.submit(order("a", "sell", 10007, 3, "noise-1"))
    d = s.snapshot()
    assert d["spread"] == 9 and d["liquidity"] == 8
    s.submit(order("buy", "buy", 10010, 2))
    assert s.book.orders["a"].remaining == 1
    s.submit(order("sell", "sell", 9998, 1, "noise-1"))
    d = s.snapshot()
    assert d["bars"] == [
        {
            "tick": 0,
            "open": 10007,
            "high": 10007,
            "low": 9998,
            "close": 9998,
            "volume": 3,
        }
    ]
    assert d["volatility"] == pytest.approx(abs(log(9998 / 10007)))
    assert d["drawdown"] == pytest.approx(9 / 10007)
    seller, buyer = d["ranks"]
    assert seller["realized"] == 12 and seller["unrealized"] == -594
    assert buyer["pnl"] == -1018
    assert buyer["value"] == 15000000 - 1018
    assert d["bids"] == [(9998, 4)] and d["asks"] == [(10007, 1)]


@pytest.mark.parametrize(
    "kind,sign",
    [
        ("rates up", -1),
        ("rates down", 1),
        ("earnings beat", 1),
        ("earnings miss", -1),
        ("recession", -1),
        ("bubble", 1),
        ("panic", -1),
        ("corporate news", 1),
    ],
)
def test_announcements_never_set_price(kind, sign):
    s = Session(Scenario(events=[Event(tick=1, kind=kind)]))
    s.step()
    assert s.tape().valuation == sign * 100 and s.stats.last is None
    assert s.tape().stress == (kind in ("recession", "panic"))
    assert s.agents["maker-1"].signal(s.tape()) == sign * 100


@pytest.mark.parametrize(
    "preset,kind",
    [("Institutional sell-off", "sell-off"), ("Liquidity withdrawal", "shortage")],
)
def test_single_intervention(preset, kind):
    s = run(Session(Scenario(preset=preset, shock=10)), 10)
    assert [e["news"] for e in s.events if e["kind"] == "news"] == [kind]
    assert s.tape().thin == (kind == "shortage")
    assert bool(s.agents["institution-1"].program) == (kind == "sell-off")


def test_funding_and_capacity():
    s = Session(Scenario(preset="Normal session", mix={"noise": 1}))
    assert s.submit(order("bad", "buy", 100000, 101))["code"] == "INSUFFICIENT_CASH"
    assert s.submit(order("bad2", "sell", 100, 501))["code"] == "INSUFFICIENT_SHARES"
    for i in range(MAX_SEQUENCE):
        s.submit(order(str(i), "buy", 1).model_copy(update={"tif": "IOC"}))
    assert s.complete and s.book.accounts["visitor"] == Balance(
        freeCash=10000000, freeShares=500
    )
    assert s.book.sequence == MAX_SEQUENCE


def test_parent_quantity_split_and_scheduled_again():
    cfg = Scenario(
        preset="Institutional sell-off",
        mix={"institution": 2, "maker": 2},
        shock=1,
        quantity=163,
    )
    s = run(Session(cfg), 6)
    assert [
        e["qty"]
        for e in s.events
        if e.get("owner", "").startswith("institution") and e["kind"] == "limit"
    ] == [80, 80, 2, 1]


def test_information_boundary_and_independent_streams():
    news = Scenario(preset="Normal session", events=[Event(tick=100, kind="rates up")])
    a = run(Session(news), 99)
    b = run(Session(Scenario(preset="Normal session")), 99)
    assert a.events == b.events
    assert a.book == b.book
    a.step()
    assert a.tape().valuation == -100
    assert not a.live(a.agents["value-1"])
    a.agents["maker-1"].random.random()
    assert (
        a.agents["noise-1"].random.getstate() == b.agents["noise-1"].random.getstate()
    )


def test_non_default_seed_and_empty_intervals():
    s = run(Session(Scenario(seed=942, preset="Normal session")), 100)
    assert s.events != run(Session(Scenario(preset="Normal session")), 100).events
    assert s.snapshot()["ohlc"]["high"] == max(f["priceCents"] for f in s.book.fills)
    idle = run(Session(Scenario(preset="Normal session", mix={"value": 1})))
    assert idle.snapshot()["bars"] == [] and idle.snapshot()["ohlc"] is None


def test_interrupted_analytics_cannot_publish_a_partial_trade(monkeypatch):
    from analytics import Analytics
    from checkpoint import state_hash

    s = Session(Scenario(preset="Normal session", mix={"noise": 1}))
    s.submit(order("offer", "sell", 9300, 3, "noise-1"))
    before = state_hash(s)
    command = order("trigger", "buy", 10000, 5)
    original = Analytics.record

    def interrupted(self, *args):
        original(self, *args)
        raise InterruptedError("after recording")

    with monkeypatch.context() as patch:
        patch.setattr(Analytics, "record", interrupted)
        with pytest.raises(InterruptedError):
            s.submit(command)
    assert state_hash(s) == before
    s.submit(command)
    assert s.halted and s.book.volume == 3 and len(s.stats.bars) == 1
    assert [e["kind"] for e in s.events[-4:]] == ["limit", "fill", "halt", "release"]


@pytest.mark.parametrize("seed", [7, 29, 53, 97])
def test_reprice_every_account_and_minute_from_fills(seed):
    s = run(Session(Scenario(seed=seed)))
    balances = {name: [b.freeCash, b.freeShares] for name, b in s.opening.items()}
    bars = {}
    trades = [e for e in s.events if e["kind"] == "fill"]
    assert [e["fill"] for e in trades] == s.book.fills
    for event in trades:
        fill = event["fill"]
        price, qty = fill["priceCents"], fill["qty"]
        for side, sign in [("buyer", 1), ("seller", -1)]:
            b = balances[event[side]]
            b[0] -= sign * price * qty
            b[1] += sign * qty
        bars.setdefault(event["tick"] // 60 * 60, []).append((price, qty))
    report = s.snapshot()
    for row in report["ranks"]:
        name = row["name"]
        cash, shares = balances[name]
        assert cash == row["freeCash"] + row["heldCash"]
        assert shares == row["freeShares"] + row["heldShares"]
        assert row["value"] == cash + shares * report["last"]
        opening = s.opening[name]
        pnl = row["value"] - opening.freeCash - opening.freeShares * 10000
        assert pnl == row["pnl"] == row["realized"] + row["unrealized"]
    assert report["volume"] == sum(t["fill"]["qty"] for t in trades)
    assert len(report["bars"]) == len(bars)
    for bar in report["bars"]:
        prices, sizes = zip(*bars[bar["tick"]])
        assert bar == {
            "tick": bar["tick"],
            "open": prices[0],
            "high": max(prices),
            "low": min(prices),
            "close": prices[-1],
            "volume": sum(sizes),
        }
