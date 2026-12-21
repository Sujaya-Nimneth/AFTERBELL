import pytest
from domain import MAX_PRICE, MAX_QTY, Action, Limit, Market
from pydantic import TypeAdapter, ValidationError

parse = TypeAdapter(Action).validate_python
order = {
    "id": "c",
    "kind": "limit",
    "order": "o",
    "owner": "S1",
    "side": "buy",
    "qty": 1,
    "limitCents": 1,
}


def test_bounds_and_defaults():
    limit = parse(dict(order, id="z" * 48, qty=MAX_QTY, limitCents=MAX_PRICE))
    assert isinstance(limit, Limit) and limit.tif == "GTC"
    assert parse(dict(order, tif="IOC")).tif == "IOC"
    market = parse(dict(order, kind="market"))
    assert isinstance(market, Market) and market.tif == "IOC"


@pytest.mark.parametrize("field", ["qty", "limitCents"])
@pytest.mark.parametrize("value", [False, True, None, 0, -1, 1.0, "1", 2**53, [], {}])
def test_strict_positive_integers(field, value):
    with pytest.raises(ValidationError):
        parse({**order, field: value})


@pytest.mark.parametrize(
    "change",
    [
        {"id": ""},
        {"owner": "ø"},
        {"order": "a" * 49},
        {"owner": "S\n"},
        {"qty": MAX_QTY + 1},
        {"limitCents": MAX_PRICE + 1},
        {"tif": "DAY"},
        {"kind": "market", "tif": "GTC"},
        {"kind": "cancel"},
        {"side": "bid"},
        {"kind": "trade"},
        {"unknown": True},
    ],
)
def test_malformed(change):
    with pytest.raises(ValidationError):
        parse(order | change)


def test_market_requires_protection():
    payload = dict(order, kind="market")
    del payload["limitCents"]
    with pytest.raises(ValidationError):
        parse(payload)
