from dataclasses import replace
import pytest
from agents import Agent, Parameters, Scenario, Tape
from domain import Balance
from pydantic import ValidationError

book = Tape(10010, 10005, 10015, 4, 10, 10, 10000)
funded = Balance(freeCash=5000000, freeShares=300)


def trader(role, **args):
    return Agent(941, role + "-1", role, 0, Parameters(**args))


def decisions(role, t=book):
    return list(trader(role).decide(t, funded))


def test_quotes_and_inventory_limits():
    b, s = decisions("maker")
    assert b.rest and s.rest and b.price < s.price
    assert len(decisions("maker", replace(book, thin=True))) == 1
    a = trader("maker", risk=2)
    assert [o.qty for o in a.decide(book, funded)] == [2, 2]
    assert [o.side for o in a.decide(book, replace(funded, freeShares=302))] == ["sell"]
    assert not list(a.decide(book, Balance()))


def test_signals():
    assert decisions("momentum")[0].side == "buy"
    assert decisions("momentum", replace(book, change=-7))[0].side == "sell"
    assert decisions("reversion")[0].side == "sell"
    assert decisions("seeker")[0].price == book.ask
    assert (
        decisions("value")[0].price + 50
        == decisions("value", replace(book, valuation=50))[0].price
    )
    assert not decisions("panic")
    assert decisions("panic", replace(book, stress=True))[0].side == "sell"
    assert decisions("noise") == decisions("noise")
    assert 1 <= decisions("noise")[0].qty <= 5


def test_program():
    a = trader("institution")
    assert not list(a.decide(book, funded))
    a.program = 8
    assert next(a.decide(book, funded)).qty == 5
    assert not list(a.decide(book, Balance()))


@pytest.mark.parametrize(
    "change",
    [
        dict(mix={"maker": 64}),
        dict(seed=True),
        dict(mix={"noise": 1}),
        dict(shock=720),
        dict(threshold=0),
        dict(quantity=3001),
        dict(parameters={"missing": {}}),
    ],
)
def test_invalid(change):
    with pytest.raises(ValidationError):
        Scenario(**change)
