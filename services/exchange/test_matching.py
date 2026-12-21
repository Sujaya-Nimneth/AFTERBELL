from copy import deepcopy
from dataclasses import replace

import pytest
from domain import (
    MAX_CASH,
    MAX_LIVE,
    MAX_PRICE,
    MAX_QTY,
    MAX_SEQUENCE,
    MAX_SHARES,
    Balance,
    Cancel,
    Limit,
    Market,
)
from engine import Failure, Reference, Rejected, State, reconcile, transition


def order(key, owner, side, qty, price, kind="limit", **kwargs):
    cls = Market if kind == "market" else Limit
    return cls(
        id="c" + key,
        order=key,
        owner=owner,
        side=side,
        qty=qty,
        limitCents=price,
        kind=kind,
        **kwargs,
    )


def cancel(key, owner):
    return Cancel(id="x" + key, order=key, owner=owner, kind="cancel")


def run(state, *commands):
    for cmd in commands:
        state = transition(state, cmd, Reference())
    return state


def rejects(state, cmd, code):
    before = deepcopy(state)
    with pytest.raises(Rejected) as exc:
        run(state, cmd)
    assert exc.value.code == code
    assert state == before


def asks():
    return run(
        State(
            {
                "B": Balance(80000),
                "S1": Balance(freeShares=4),
                "S2": Balance(freeShares=3),
                "S3": Balance(freeShares=5),
            }
        ),
        order("z", "S1", "sell", 4, 9990),
        order("a", "S2", "sell", 3, 9990),
        order("m", "S3", "sell", 5, 9980),
    )


def test_price_time_sweep_and_partial_priority():
    state = run(asks(), order("b", "B", "buy", 8, 10000))
    assert [(f["maker"], f["qty"], f["priceCents"]) for f in state.fills] == [
        ("m", 5, 9980),
        ("z", 3, 9990),
    ]
    assert state.accounts["B"] == Balance(130, 0, 8, 0)
    assert sum(state.accounts[s].freeCash for s in ("S1", "S2", "S3")) == 79870
    assert state.volume == 8
    assert [state.orders[o].remaining for o in "zam"] == [1, 3, 0]
    assert state.asks[0] == (9990, 1, "z")
    assert [r["order"] for r in state.ledger if r["trade"] == "t2"] == ["b", "z"]
    assert sum(r["freeCash"] for r in state.ledger if r["reason"] == "Buy") == 130


def test_sell_sweep_resting_bids_replacement_loses_priority():
    state = run(
        State({"A": Balance(1000), "B": Balance(1000), "S": Balance(freeShares=10)}),
        order("first", "A", "buy", 2, 110),
        order("b", "B", "buy", 3, 110),
        order("high", "A", "buy", 1, 120),
        cancel("first", "A"),
        order("replacement", "A", "buy", 2, 110),
        order("s", "S", "sell", 2, 100),
        order("s2", "S", "sell", 2, 110),
    )
    assert [(f["maker"], f["qty"]) for f in state.fills] == [
        ("high", 1),
        ("b", 1),
        ("b", 2),
    ]
    assert state.accounts == {
        "A": Balance(660, 220, 1),
        "B": Balance(670, 0, 3),
        "S": Balance(450, 0, 6),
    }
    assert state.orders["replacement"].arrival == 5
    assert state.orders["first"].cancelled == 2
    rejects(state, cancel("high", "A"), "CLOSED_ORDER")
    rejects(
        state,
        order("first", "A", "buy", 1, 110).model_copy(update={"id": "new"}),
        "ORDER_USED",
    )
    rejects(state, cancel("missing", "A"), "UNKNOWN_ORDER")
    rejects(state, cancel("replacement", "B"), "WRONG_OWNER")
    after = run(state, cancel("replacement", "A"))
    assert after.accounts["A"] == Balance(880, 0, 1)
    rejects(
        after,
        Cancel(id="again", kind="cancel", order="replacement", owner="A"),
        "CLOSED_ORDER",
    )


@pytest.mark.parametrize("options", [{"kind": "market"}, {"tif": "IOC"}])
@pytest.mark.parametrize("buying", [True, False])
def test_ioc_empty_book_and_protected_partial(options, buying):
    state = State({"A": Balance(1000, 0, 10), "B": Balance(1000, 0, 10)})
    side, contra, outside = ("buy", "sell", 101) if buying else ("sell", "buy", 99)
    state = run(state, order("empty", "A", side, 5, 100, **options))
    assert not state.bids and not state.asks and not state.fills
    assert state.accounts["A"] == Balance(1000, 0, 10)
    state = run(
        state,
        order("in", "B", contra, 2, 100),
        order("out", "B", contra, 2, outside),
        order("take", "A", side, 5, 100, **options),
    )
    assert state.accounts["A"] == (
        Balance(800, 0, 12) if buying else Balance(1200, 0, 8)
    )
    assert state.orders["out"].remaining == 2
    take = state.orders["take"]
    assert (take.filled, take.cancelled, take.remaining, take.closeReason) == (
        2,
        3,
        0,
        "IOC",
    )
    assert state.ledger[-1]["freeCash" if buying else "freeShares"] == (
        300 if buying else 3
    )
    rejects(state, cancel("take", "A"), "CLOSED_ORDER")


@pytest.mark.parametrize("prior", [0, 2])
def test_stop_at_self_preserving_earlier_fills(prior):
    state = State({"A": Balance(1000, 0, 5), "B": Balance(freeShares=5)})
    if prior:
        state = run(state, order("best", "B", "sell", prior, 90))
    state = run(
        state,
        order("own", "A", "sell", 1, 95),
        order("later", "B", "sell", 2, 99),
        order("bid", "A", "buy", 5, 100),
    )
    assert state.accounts["A"] == Balance(1000 - 90 * prior, 0, 4 + prior, 1)
    assert state.orders["bid"].closeReason == "SELF_MATCH"
    assert state.orders["bid"].cancelled == 5 - prior
    assert state.orders["own"].remaining == 1 and state.orders["later"].remaining == 2
    assert state.volume == prior


def test_interruption_on_second_settlement_drops_every_staged_event():
    class Interrupt(Reference):
        def settle(self, qty, price, limit, requested):
            if price == 9990:
                raise RuntimeError("interrupted")
            return super().settle(qty, price, limit, requested)

    state = asks()
    before = deepcopy(state)
    cmd = order("b", "B", "buy", 8, 10000)
    with pytest.raises(RuntimeError, match="interrupted"):
        transition(state, cmd, Interrupt())
    assert state == before
    assert run(state, cmd).volume == 8


@pytest.mark.parametrize("value", [True, 0, 6, 1.5])
def test_invalid_kernel_quantity_cannot_reach_settlement(value):
    class Broken(Reference):
        def fill(self, resting, incoming):
            return value

        def settle(self, *args):
            pytest.fail("out-of-domain settlement")

    with pytest.raises(Failure, match="fill.qty"):
        transition(asks(), order("b", "B", "buy", 8, 10000), Broken())


def test_boundaries_and_book_capacity():
    state = State({"A": Balance(MAX_CASH), "B": Balance(freeShares=MAX_SHARES)})
    full = run(
        state,
        order("max", "A", "buy", MAX_QTY, MAX_PRICE),
        order("s", "B", "sell", MAX_QTY, 1),
    )
    assert full.accounts["B"] == Balance(MAX_CASH, 0, MAX_SHARES - MAX_QTY)
    for i in range(MAX_LIVE):
        state = run(state, order(str(i), "A", "buy", 1, 1))
    rejects(state, order("extra", "A", "buy", 1, 1), "BOOK_FULL")
    assert run(state, order("sell", "B", "sell", 1, 1)).volume == 1
    assert (
        run(state, order("ioc", "A", "buy", 1, 1, tif="IOC")).accounts == state.accounts
    )


def test_sequence_limit():
    state = State({"A": Balance(1)})
    for i in range(MAX_SEQUENCE):
        cmd = order(str(i), "A", "buy", 1, 1, tif="IOC")
        state = run(state, cmd)
    assert run(state, cmd) is state
    rejects(state, order("extra", "A", "buy", 1, 1), "SEQUENCE_LIMIT")


@pytest.mark.parametrize(
    "bad",
    [
        Balance(-1),
        Balance(True),
        Balance(heldShares=1),
        Balance(MAX_CASH),
        Balance(freeShares=MAX_SHARES),
    ],
)
def test_invalid_endowment(bad):
    with pytest.raises(Failure):
        State({"A": Balance(1, 0, 1), "B": bad})


def test_invariants_diagnose_first_bad_field():
    state = asks()
    state.accounts["S1"] = Balance(0, 0, 1, 3)
    with pytest.raises(Failure) as exc:
        reconcile(state)
    assert exc.value.trace == {"field": "S1.heldShares", "expected": 4, "actual": 3}
    state = run(asks(), order("b", "B", "buy", 8, 10000))
    state.orders["z"] = replace(state.orders["z"], cancelled=1)
    with pytest.raises(Failure, match="z.original"):
        reconcile(state)
    state.fills[-1]["id"] = "t1"
    with pytest.raises(Failure, match="trade.id"):
        reconcile(state)


def test_release_only_the_unfilled_ask_and_keep_the_resting_self_bid():
    state = run(
        State({"A": Balance(1000, freeShares=6), "B": Balance(1000)}),
        order("a", "A", "sell", 4, 100),
        order("b", "B", "buy", 3, 105),
        cancel("a", "A"),
    )
    assert state.ledger[-1]["freeShares"] == 1
    assert state.accounts["A"] == Balance(1300, freeShares=3)
    state = run(
        state,
        order("own", "A", "buy", 1, 100),
        order("other", "B", "buy", 1, 110),
        order("sell", "A", "sell", 3, 90, kind="market"),
    )
    assert state.accounts["A"] == Balance(1310, 100, 2)
    assert state.orders["own"].remaining == 1
    assert state.orders["sell"].closeReason == "SELF_MATCH"
    assert state.orders["sell"].cancelled == 2
    assert state.ledger[-1]["freeShares"] == 2
    assert run(state, cancel("own", "A")).accounts["A"] == Balance(1410, freeShares=2)


def test_kernel_priority_and_release_disagreement_is_atomic():
    class Wrong(Reference):
        def first(self, *args):
            return not super().first(*args)

        def release(self, *args):
            return Balance(), 0

    state = asks()
    before = deepcopy(state)
    with pytest.raises(Failure, match="priority.first"):
        transition(state, order("bid", "B", "buy", 8, 10000), Wrong())
    with pytest.raises(Failure, match="release.freeShares"):
        transition(state, cancel("m", "S3"), Wrong())
    assert state == before


def test_requested_quantity_is_always_the_buyers_original_size():
    class Track(Reference):
        def settle(self, qty, price, limit, requested):
            calls.append((qty, requested))
            return super().settle(qty, price, limit, requested)

    calls = []
    state = transition(asks(), order("bid", "B", "buy", 8, 10000), Track())
    assert calls == [(5, 8), (3, 8)]
    state = run(state, order("bid2", "B", "buy", 10, 1))
    state = run(state, cancel("z", "S1"))
    transition(state, order("ask", "S1", "sell", 1, 1), Track())
    assert calls[-1] == (1, 10)
