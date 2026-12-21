"""Small-book differential tests. The oracle tracks net ownership, never postings."""

from dataclasses import dataclass
from random import Random

import pytest
from domain import Action, Balance
from engine import Reference, Rejected, State, transition
from hypothesis import settings
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, rule
from pydantic import TypeAdapter

OWNERS = ("A", "B", "C", "D")
SEEDS = (7, 29, 53, 97, 101, 429, 2026, 4099, 9973, 65537)
parse = TypeAdapter(Action).validate_python


@dataclass
class Row:
    owner: str
    side: str
    price: int
    open: int
    arrival: int
    filled: int = 0
    cancelled: int = 0
    reason: str | None = None

    def close(self, reason):
        self.reason = reason
        self.cancelled = self.open
        self.open = 0


class Oracle:
    """Sort all eligible rows anew. Derive holds by scanning open commitments."""

    def __init__(self):
        self.cash = dict.fromkeys(OWNERS, 3000)
        self.shares = dict.fromkeys(OWNERS, 30)
        self.orders = {}
        self.commands = {}
        self.trades = []

    def balances(self):
        held_cash = dict.fromkeys(OWNERS, 0)
        held_shares = dict.fromkeys(OWNERS, 0)
        for row in self.orders.values():
            if row.side == "buy":
                held_cash[row.owner] += row.price * row.open
            else:
                held_shares[row.owner] += row.open
        return {
            k: (
                self.cash[k] - held_cash[k],
                held_cash[k],
                self.shares[k] - held_shares[k],
                held_shares[k],
            )
            for k in OWNERS
        }

    def apply(self, cmd):
        key, owner, cid = cmd["order"], cmd["owner"], cmd["id"]
        if cid in self.commands:
            return None if cmd == self.commands[cid] else "COMMAND_CONFLICT"
        if cmd["kind"] == "cancel":
            if key not in self.orders:
                return "UNKNOWN_ORDER"
            row = self.orders[key]
            if not row.open:
                return "CLOSED_ORDER"
            if owner != row.owner:
                return "WRONG_OWNER"
            row.close("CANCEL")
            self.commands[cid] = cmd
            return None

        if key in self.orders:
            return "ORDER_USED"
        price, size = cmd["limitCents"], cmd["qty"]
        cash, _, shares, _ = self.balances()[owner]
        buying = cmd["side"] == "buy"
        if buying and price * size > cash:
            return "INSUFFICIENT_CASH"
        if not buying and size > shares:
            return "INSUFFICIENT_SHARES"

        self.commands[cid] = cmd
        tick = len(self.commands)
        new = Row(owner, cmd["side"], price, size, tick)
        # Python's stable list sort preserves original insertion order at ties.
        candidates = [
            (name, r)
            for name, r in self.orders.items()
            if r.open
            and (
                (buying and r.side == "sell" and r.price <= price)
                or (not buying and r.side == "buy" and r.price >= price)
            )
        ]
        candidates.sort(key=lambda pair: pair[1].price, reverse=not buying)
        for name, old in candidates:
            if old.owner == owner:
                new.close("SELF_MATCH")
                break
            size = min(new.open, old.open)
            old.open -= size
            old.filled += size
            new.open -= size
            new.filled += size
            signed = size if buying else -size
            self.cash[owner] -= signed * old.price
            self.cash[old.owner] += signed * old.price
            self.shares[owner] += signed
            self.shares[old.owner] -= signed
            self.trades.append((tick, name, key, size, old.price))
            if new.open == 0:
                break
        if new.open and (cmd["kind"] == "market" or cmd.get("tif") == "IOC"):
            new.close("IOC")
        self.orders[key] = new
        return None


class Comparison:
    def __init__(self):
        self.oracle = Oracle()
        self.actual = State({o: Balance(3000, freeShares=30) for o in OWNERS})
        self.step = 0

    def submit(self, cmd):
        self.step += 1
        expected = self.oracle.apply(cmd)
        try:
            self.actual = transition(self.actual, parse(cmd), Reference())
            code = None
        except Rejected as exc:
            code = exc.code
        assert code == expected
        state = self.actual
        assert [c.id for c in state.commands] == list(self.oracle.commands)
        assert {
            o: (b.freeCash, b.heldCash, b.freeShares, b.heldShares)
            for o, b in state.accounts.items()
        } == self.oracle.balances()
        assert {
            k: (o.arrival, o.remaining, o.filled, o.cancelled, o.closeReason)
            for k, o in state.orders.items()
        } == {
            k: (o.arrival, o.open, o.filled, o.cancelled, o.reason)
            for k, o in self.oracle.orders.items()
        }
        assert [
            (t["tick"], t["maker"], t["taker"], t["qty"], t["priceCents"])
            for t in state.fills
        ] == self.oracle.trades
        assert state.volume == sum(t[3] for t in self.oracle.trades)
        return code

    def generate(self, intent, index, owner, side, size, price, mode):
        orders = self.oracle.orders
        key = f"o{self.step}"
        cid = f"c{self.step}"
        if intent < 10 and self.oracle.commands:
            previous = list(self.oracle.commands.values())
            prior = previous[index % len(previous)]
            return prior if intent < 5 else dict(prior, order=key)
        if intent < 32:
            live = [k for k, row in orders.items() if row.open]
            pool = live if live and intent < 27 else list(orders)
            if pool:
                key = pool[index % len(pool)]
                if intent < 23:
                    owner = orders[key].owner
            return {"id": cid, "order": key, "owner": owner, "kind": "cancel"}
        if intent < 35 and orders:
            key = list(orders)[index % len(orders)]
        return {
            "id": cid,
            "order": key,
            "owner": owner,
            "kind": "market" if mode == "market" else "limit",
            "tif": "GTC" if mode == "GTC" else "IOC",
            "side": side,
            "qty": size,
            "limitCents": price,
        }


def histories(seed):
    rng = Random(seed)
    for book in range(10):
        comparison = Comparison()
        for _ in range(128):
            cmd = comparison.generate(
                rng.randrange(100),
                rng.randrange(128),
                rng.choice(OWNERS),
                rng.choice(["buy", "sell"]),
                rng.randint(1, 14),
                rng.randint(95, 105),
                rng.choice(["GTC", "GTC", "GTC", "IOC", "market"]),
            )
            before = comparison.actual
            try:
                code = comparison.submit(cmd)
            except Exception as exc:
                exc.add_note(
                    f"seed={seed} book={book} step={comparison.step} command={cmd}"
                )
                raise
            yield book, comparison.step, cmd, before, comparison.actual, code


@pytest.mark.parametrize("seed", SEEDS)
def test_fixed_seed(seed):
    assert sum(1 for _ in histories(seed)) == 1280


class BookMachine(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.comparison = Comparison()

    @rule(
        intent=st.integers(0, 99),
        index=st.integers(0, 127),
        owner=st.sampled_from(OWNERS),
        side=st.sampled_from(["buy", "sell"]),
        size=st.integers(1, 35),
        price=st.integers(98, 102),
        mode=st.sampled_from(["GTC", "IOC", "market"]),
    )
    def submit(self, **args):
        self.comparison.submit(self.comparison.generate(**args))


TestBook = BookMachine.TestCase
TestBook.settings = settings(max_examples=100, stateful_step_count=50, deadline=None)
