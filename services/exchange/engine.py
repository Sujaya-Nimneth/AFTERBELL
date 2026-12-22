"""Pure single-symbol transitions. All amounts are cents or whole shares."""

import heapq
from copy import copy
from dataclasses import dataclass, field, replace
from typing import Protocol

from domain import (
    MAX_ACCOUNTS,
    MAX_CASH,
    MAX_LIVE,
    MAX_PRICE,
    MAX_QTY,
    MAX_SEQUENCE,
    MAX_SHARES,
    MAX_VOLUME,
    Action,
    Balance,
    Cancel,
    Limit,
    Market,
    identifier,
)


class Rejected(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def diagnostic(value):
    """Keep invalid kernel outputs safe for JSON and JavaScript consumers."""
    if type(value) is int:
        return value if abs(value) < 2**53 else str(value)
    if isinstance(value, (str, bool, tuple)):
        return value
    return type(value).__name__


class Failure(RuntimeError):
    """First failed internal check. Never expose the staged candidate."""

    def __init__(self, field: str, expected, actual):
        expected, actual = diagnostic(expected), diagnostic(actual)
        super().__init__(f"{field}: expected {expected}, got {actual}")
        self.trace = {"field": field, "expected": expected, "actual": actual}


def check(field: str, expected, actual, owner: str = ""):
    if type(expected) is not type(actual) or expected != actual:
        raise Failure(f"{owner}.{field}" if owner else field, expected, actual)


def bounded(
    field: str, value: int, maximum: int, minimum: int = 0, owner: str = ""
) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise Failure(
            f"{owner}.{field}" if owner else field,
            f"integer in [{minimum}, {maximum}]",
            value,
        )
    return value


def amount(qty: int, price: int) -> int:
    bounded("quantity", qty, MAX_QTY, 1)
    bounded("price", price, MAX_PRICE, 1)
    return bounded("notional", qty * price, MAX_CASH)


def updated(owner: str, account: Balance, delta: Balance) -> Balance:
    values = {}
    for name, change in vars(delta).items():
        cap = MAX_CASH if name.endswith("Cash") else MAX_SHARES
        field = f"{owner}.{name}"
        bounded(field + ".delta", change, cap, -cap)
        values[name] = bounded(field, getattr(account, name) + change, cap)
    return Balance(**values)


@dataclass(frozen=True)
class Order:
    limit: Limit | Market
    arrival: int
    remaining: int
    filled: int = 0
    cancelled: int = 0
    closeReason: str | None = None

    def priority(self) -> tuple[int, int, str]:
        price = self.limit.limitCents
        return (
            -price if self.limit.side == "buy" else price,
            self.arrival,
            self.limit.order,
        )

    def fill(self, qty: int):
        return replace(self, remaining=self.remaining - qty, filled=self.filled + qty)


@dataclass
class State:
    accounts: dict[str, Balance]
    orders: dict[str, Order] = field(default_factory=dict, init=False)
    commands: list[Action] = field(default_factory=list, init=False)
    fills: list[dict] = field(default_factory=list, init=False)
    ledger: list[dict] = field(default_factory=list, init=False)
    bids: list[tuple[int, int, str]] = field(default_factory=list, init=False)
    asks: list[tuple[int, int, str]] = field(default_factory=list, init=False)
    volume: int = field(default=0, init=False)
    opening: tuple[int, int] = field(init=False)

    def __post_init__(self):
        bounded("accounts", len(self.accounts), MAX_ACCOUNTS, 1)
        self.accounts = self.accounts.copy()
        for owner, balance in self.accounts.items():
            identifier.validate_python(owner, strict=True)
            check(f"{owner}.heldCash", 0, balance.heldCash)
            check(f"{owner}.heldShares", 0, balance.heldShares)
        self.opening = self.totals()

    @property
    def sequence(self):
        return len(self.commands)

    def totals(self):
        cash = shares = 0
        for owner, a in self.accounts.items():
            bounded("freeCash", a.freeCash, MAX_CASH, 0, owner)
            bounded("heldCash", a.heldCash, MAX_CASH, 0, owner)
            bounded("freeShares", a.freeShares, MAX_SHARES, 0, owner)
            bounded("heldShares", a.heldShares, MAX_SHARES, 0, owner)
            cash = bounded("cash", cash + a.freeCash + a.heldCash, MAX_CASH)
            shares = bounded("shares", shares + a.freeShares + a.heldShares, MAX_SHARES)
        return cash, shares

    def stage(self, cmd: Action):
        # Account and order records are immutable. Prior event rows are append-only.
        state = copy(self)
        state.accounts = self.accounts.copy()
        state.orders = self.orders.copy()
        state.commands = [*self.commands, cmd]
        state.fills = self.fills.copy()
        state.ledger = self.ledger.copy()
        state.bids = self.bids.copy()
        state.asks = self.asks.copy()
        return state

    def post(self, order: str, delta: Balance, reason: str, trade: str | None = None):
        owner = self.orders[order].limit.owner
        self.accounts[owner] = updated(owner, self.accounts[owner], delta)
        self.ledger.append(
            dict(
                command=self.commands[-1].id,
                order=order,
                owner=owner,
                reason=reason,
                trade=trade,
                **vars(delta),
            )
        )


class Kernel(Protocol):
    def fill(self, resting: int, incoming: int) -> int: ...
    def settle(
        self, qty: int, price: int, limit: int, requested: int
    ) -> tuple[Balance, Balance]: ...
    def first(self, buying: bool, a: int, t: int, b: int, u: int) -> bool: ...
    def release(self, bid: bool, qty: int, limit: int) -> tuple[Balance, int]: ...


class Reference:
    def fill(self, resting, incoming):
        return min(
            bounded("resting", resting, MAX_QTY, 1),
            bounded("incoming", incoming, MAX_QTY, 1),
        )

    def settle(self, qty, price, limit, requested):
        bounded("buyer request", requested, MAX_QTY, qty)
        held = amount(qty, limit)
        cost = amount(qty, price)
        bounded("execution price", price, limit, 1)
        return Balance(held - cost, -held, qty), Balance(freeCash=cost, heldShares=-qty)

    def first(self, buying, a, t, b, u):
        return (a if buying else -a, t) < (b if buying else -b, u)

    def release(self, bid, qty, limit):
        if not qty:
            return Balance(), 0
        if bid:
            cash = amount(qty, limit)
            return Balance(cash, -cash), 0
        return Balance(0, 0, qty, -qty), 0


def reservation(limit: Limit | Market, qty: int, *, release=False) -> Balance:
    sign = -1 if release else 1
    if limit.side == "buy":
        cash = sign * amount(qty, limit.limitCents)
        return Balance(freeCash=-cash, heldCash=cash)
    shares = sign * bounded("quantity", qty, MAX_QTY, 1)
    return Balance(freeShares=-shares, heldShares=shares)


def release(state: State, order: Order, reason: str, kernel: Kernel):
    key = order.limit.order
    expected = reservation(order.limit, order.remaining, release=True)
    updated(order.limit.owner, state.accounts[order.limit.owner], expected)
    delta, remaining = kernel.release(
        order.limit.side == "buy", order.remaining, order.limit.limitCents
    )
    for name, value in vars(expected).items():
        check(f"release.{name}", value, getattr(delta, name))
    check("release.remaining", 0, remaining)
    state.post(key, delta, "Release")
    state.orders[key] = replace(
        order, cancelled=order.remaining, remaining=remaining, closeReason=reason
    )


def cancel(state: State, cmd: Cancel, kernel: Kernel):
    order = state.orders.get(cmd.order)
    if order is None:
        raise Rejected("UNKNOWN_ORDER", "Unknown order ID.")
    if not order.remaining:
        raise Rejected("CLOSED_ORDER", "This order is already closed.")
    if order.limit.owner != cmd.owner:
        raise Rejected("WRONG_OWNER", "Only the order owner can cancel it.")
    book = state.bids if order.limit.side == "buy" else state.asks
    book.remove(order.priority())
    heapq.heapify(book)
    release(state, order, "CANCEL", kernel)


def settle(state: State, maker: Order, incoming: Order, kernel: Kernel):
    # Validate operands before either call, including all possible balance changes.
    buyer, seller = (
        (incoming.limit, maker.limit)
        if incoming.limit.side == "buy"
        else (maker.limit, incoming.limit)
    )
    price = maker.limit.limitCents
    bounded("execution price", price, buyer.limitCents, seller.limitCents)
    resting = bounded("resting", maker.remaining, MAX_QTY, 1)
    taking = bounded("incoming", incoming.remaining, MAX_QTY, 1)
    if len(state.fills) >= MAX_SEQUENCE:
        raise Failure("trades", f"< {MAX_SEQUENCE}", len(state.fills))
    qty = kernel.fill(resting, taking)
    check("fill.qty", min(resting, taking), qty)
    cost, held = amount(qty, price), amount(qty, buyer.limitCents)
    buy = Balance(held - cost, -held, qty)
    sell = Balance(freeCash=cost, heldShares=-qty)
    updated(buyer.owner, state.accounts[buyer.owner], buy)
    updated(seller.owner, state.accounts[seller.owner], sell)
    volume = bounded("volume", state.volume + qty, MAX_VOLUME)
    deltas = kernel.settle(qty, price, buyer.limitCents, buyer.qty)
    for party, expected, actual in zip(
        ("buyer", "seller"), (buy, sell), deltas, strict=True
    ):
        for name, value in vars(expected).items():
            check(f"{party}.{name}", value, getattr(actual, name))

    trade = f"t{len(state.fills) + 1}"
    state.post(buyer.order, deltas[0], "Buy", trade)
    state.post(seller.order, deltas[1], "Sell", trade)
    state.orders[maker.limit.order] = maker.fill(qty)
    state.orders[incoming.limit.order] = incoming.fill(qty)
    state.volume = volume
    state.fills.append(
        {
            "id": trade,
            "tick": state.sequence,
            "maker": maker.limit.order,
            "taker": incoming.limit.order,
            "qty": qty,
            "priceCents": price,
            "side": incoming.limit.side,
        }
    )


def best_pair(state: State, opposite, cmd: Limit | Market, kernel: Kernel):
    """Python narrows the heap to its best two. Only compare eligible candidates."""
    best = state.orders[opposite[0][2]]
    if len(opposite) < 2:
        return best
    second = state.orders[min(opposite[1:3])[2]]
    buying = cmd.side == "buy"
    if (buying and second.limit.limitCents > cmd.limitCents) or (
        not buying and second.limit.limitCents < cmd.limitCents
    ):
        return best
    # Order arguments independently of price-time rank.
    left, right = sorted((best, second), key=lambda o: o.limit.order)
    choose_left = kernel.first(
        buying,
        left.limit.limitCents,
        left.arrival,
        right.limit.limitCents,
        right.arrival,
    )
    check("priority.first", left is best, choose_left)
    return left if choose_left else right


@dataclass(frozen=True)
class Breaker:
    reference: int
    drop_bps: int

    def trips(self, price: int) -> bool:
        return price * 10_000 <= self.reference * (10_000 - self.drop_bps)


def place(
    state: State, cmd: Limit | Market, kernel: Kernel, breaker: Breaker | None = None
):
    if cmd.order in state.orders:
        raise Rejected("ORDER_USED", "Order ID already used.")
    hold = reservation(cmd, cmd.qty)
    account = state.accounts[cmd.owner]
    if hold.heldCash > account.freeCash:
        raise Rejected(
            "INSUFFICIENT_CASH", "Insufficient free cash. Reduce the quantity or price."
        )
    if hold.heldShares > account.freeShares:
        raise Rejected(
            "INSUFFICIENT_SHARES",
            "Insufficient free shares. Reduce the quantity or switch accounts.",
        )
    incoming = state.orders[cmd.order] = Order(cmd, state.sequence, cmd.qty)
    state.post(cmd.order, hold, "Reserve")
    buying = cmd.side == "buy"
    opposite = state.asks if buying else state.bids
    while opposite and incoming.remaining:
        maker = best_pair(state, opposite, cmd, kernel)
        price = maker.limit.limitCents
        if (buying and price > cmd.limitCents) or (
            not buying and price < cmd.limitCents
        ):
            break
        if maker.limit.owner == cmd.owner:
            release(state, incoming, "SELF_MATCH", kernel)
            return
        settle(state, maker, incoming, kernel)
        if not state.orders[maker.limit.order].remaining:
            heapq.heappop(opposite)
        incoming = state.orders[cmd.order]
        if breaker and breaker.trips(price):
            if incoming.remaining:
                release(state, incoming, "HALT", kernel)
            return
    if not incoming.remaining:
        return
    if cmd.tif == "IOC":
        release(state, incoming, "IOC", kernel)
    elif len(state.bids) + len(state.asks) >= MAX_LIVE:
        raise Rejected("BOOK_FULL", "Live order limit reached. Cancel an open order.")
    else:
        heapq.heappush(state.bids if buying else state.asks, incoming.priority())


TRADE_IDS = tuple(f"t{i+1}" for i in range(MAX_SEQUENCE))


def reconcile(state: State):
    check("conservation", state.opening, state.totals())
    bounded("sequence", state.sequence, MAX_SEQUENCE)
    bounded("live", len(state.bids) + len(state.asks), MAX_LIVE)
    volume = 0
    filled = dict.fromkeys(state.orders, 0)
    bounded("trades", len(state.fills), MAX_SEQUENCE)
    for number, trade in enumerate(state.fills):
        check("trade.id", TRADE_IDS[number], trade["id"])
        qty = bounded("trade.qty", trade["qty"], MAX_QTY, 1)
        # Each increment is strictly positive. Check the aggregate bounds
        # once below, before using any total. Python integers cannot wrap.
        volume += qty
        filled[trade["maker"]] += qty
        filled[trade["taker"]] += qty
    bounded("volume", volume, MAX_VOLUME)
    check("volume", volume, state.volume)
    cash = dict.fromkeys(state.accounts, 0)
    shares = dict.fromkeys(state.accounts, 0)
    bids, asks = set(), set()
    for key, order in state.orders.items():
        limit = order.limit
        executed = filled[key]
        remaining, cancelled = order.remaining, order.cancelled
        # Keep the full historical scan. Only construct diagnostics on failure.
        if executed > MAX_QTY:
            raise Failure(f"{key}.filled", f"at most {MAX_QTY}", executed)
        if type(order.filled) is not int or executed != order.filled:
            raise Failure(f"{key}.filled", executed, order.filled)
        if type(remaining) is not int or not 0 <= remaining <= MAX_QTY:
            bounded("open", remaining, MAX_QTY, 0, key)
        if type(cancelled) is not int or not 0 <= cancelled <= MAX_QTY:
            bounded("cancelled", cancelled, MAX_QTY, 0, key)
        original = executed + cancelled + remaining
        if type(limit.qty) is not int or limit.qty != original:
            raise Failure(f"{key}.original", limit.qty, original)
        if not remaining:
            continue
        check(f"{key}.tif", "GTC", limit.tif)
        owner = limit.owner
        if limit.side == "buy":
            bids.add(order.priority())
            cash[owner] = bounded(
                "bid holds", cash[owner] + amount(remaining, limit.limitCents), MAX_CASH
            )
        else:
            asks.add(order.priority())
            shares[owner] = bounded("ask holds", shares[owner] + remaining, MAX_SHARES)
    for name, index, expected in (
        ("bids", state.bids, bids),
        ("asks", state.asks, asks),
    ):
        check(name + ".size", len(expected), len(index))
        check(name + ".orders", True, set(index) == expected)
        if index:
            check(name + ".best", min(expected), index[0])
    if bids and asks:
        check("uncrossed", True, -state.bids[0][0] < state.asks[0][0])
    for owner, a in state.accounts.items():
        check("heldCash", cash[owner], a.heldCash, owner)
        check("heldShares", shares[owner], a.heldShares, owner)


def transition(
    before: State, cmd: Action, kernel: Kernel, *, breaker: Breaker | None = None
) -> State:
    for prior in before.commands:
        if prior.id == cmd.id:
            if prior == cmd:
                return before
            raise Rejected(
                "COMMAND_CONFLICT", "Command ID already used for a different request."
            )
    if before.sequence >= MAX_SEQUENCE:
        raise Rejected("SEQUENCE_LIMIT", "Session complete. Reset to start again.")
    if cmd.owner not in before.accounts:
        raise Rejected("UNKNOWN_OWNER", "Unknown account.")
    state = before.stage(cmd)
    if isinstance(cmd, Cancel):
        cancel(state, cmd, kernel)
    else:
        place(state, cmd, kernel, breaker)
    reconcile(state)
    return state
