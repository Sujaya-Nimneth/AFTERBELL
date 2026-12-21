import pytest
from domain import Balance, Limit
from engine import Breaker, Reference, State, transition, reconcile

rule = Breaker(10000, 700)


@pytest.mark.parametrize("side", ["buy", "sell"])
def test_breaker_after_fill_before_next_match(side):
    assert not rule.trips(9301)
    assert rule.trips(9300)
    book = State({k: Balance(freeCash=100000, freeShares=10) for k in "ABCD"})

    def submit(key, side, price, size):
        return transition(
            book,
            Limit(
                id=key,
                order=key,
                owner=key,
                kind="limit",
                side=side,
                limitCents=price,
                qty=size,
            ),
            Reference(),
            breaker=rule,
        )

    for key, price in zip("ABC", [9301, 9300, 9300]):
        book = submit(key, "sell" if side == "buy" else "buy", price, 1)
    book = submit("D", side, 10000 if side == "buy" else 9000, 5)
    assert [f["priceCents"] for f in book.fills] == (
        [9300] if side == "buy" else [9301, 9300]
    )
    assert book.orders["C"].remaining == 1
    order = book.orders["D"]
    assert order.closeReason == "HALT" and order.cancelled == 5 - book.volume
    assert book.accounts["D"].heldCash == book.accounts["D"].heldShares == 0
    assert book.ledger[-1]["reason"] == "Release"
    reconcile(book)
