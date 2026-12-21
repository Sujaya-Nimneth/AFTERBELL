"""Pure, single-symbol reference exchange. Units are cents and whole shares."""

from copy import deepcopy
from dataclasses import asdict, dataclass, field
from typing import Annotated, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

Identifier = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,48}$")]


class Command(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    id: Identifier
    order: Identifier
    owner: Literal["S", "A", "B"]


class Limit(Command):
    kind: Literal["limit"]
    side: Literal["buy", "sell"]
    qty: int = Field(gt=0, le=1000000)
    limitCents: int = Field(gt=0, le=100000000)


class Cancel(Command):
    kind: Literal["cancel"]


Action = Annotated[Limit | Cancel, Field(discriminator="kind")]


class Rejected(ValueError):
    pass


@dataclass
class Balance:
    freeCash: int = 0
    heldCash: int = 0
    freeShares: int = 0
    heldShares: int = 0


@dataclass
class Order:
    limit: Limit
    remaining: int
    cancelled: int = 0


@dataclass
class State:
    accounts: dict[str, Balance]
    orders: dict[str, Order] = field(default_factory=dict)
    commands: list[Command] = field(default_factory=list)
    fills: list[dict] = field(default_factory=list)
    ledger: list[dict] = field(default_factory=list)

    def totals(self):
        return (
            sum(a.freeCash + a.heldCash for a in self.accounts.values()),
            sum(a.freeShares + a.heldShares for a in self.accounts.values()),
        )

    def post(self, owner: str, delta: Balance, reason: str, trade: str | None = None):
        account = self.accounts[owner]
        for name, amount in asdict(delta).items():
            setattr(account, name, getattr(account, name) + amount)
        command = self.commands[-1]
        self.ledger.append(
            dict(
                command=command.id,
                order=command.order,
                owner=owner,
                reason=reason,
                trade=trade,
                **asdict(delta),
            )
        )


class Kernel(Protocol):
    def fill(self, resting: int, incoming: int) -> int: ...
    def settle(self, qty: int, price: int, limit: int) -> tuple[Balance, Balance]: ...


class Reference:
    def fill(self, resting, incoming):
        return min(resting, incoming)

    def settle(self, qty, price, limit):
        return (
            Balance(
                freeCash=qty * (limit - price), heldCash=-qty * limit, freeShares=qty
            ),
            Balance(freeCash=qty * price, heldShares=-qty),
        )


def reservation(limit: Limit, qty: int) -> Balance:
    if limit.side == "buy":
        amount = qty * limit.limitCents
        return Balance(freeCash=-amount, heldCash=amount)
    return Balance(freeShares=-qty, heldShares=qty)


def cancel(state: State, cmd: Cancel):
    order = state.orders.get(cmd.order)
    if not order or not order.remaining:
        raise Rejected("This order is not open.")
    if order.limit.owner != cmd.owner:
        raise Rejected("Only the order owner can cancel it.")
    state.post(cmd.owner, reservation(order.limit, -order.remaining), "Release")
    order.cancelled = order.remaining
    order.remaining = 0


def place(state: State, cmd: Limit, kernel: Kernel):
    if cmd.order in state.orders:
        raise Rejected("Order ID already used.")
    hold = reservation(cmd, cmd.qty)
    account = state.accounts[cmd.owner]
    if hold.heldCash > account.freeCash:
        raise Rejected("Insufficient free cash. Reduce the quantity or price.")
    if hold.heldShares > account.freeShares:
        raise Rejected(
            "Insufficient free shares. Reduce the quantity or switch accounts."
        )
    state.post(cmd.owner, hold, "Reserve")
    incoming = state.orders[cmd.order] = Order(cmd, cmd.qty)
    buying = cmd.side == "buy"
    opposite = (
        o for o in state.orders.values() if o.remaining and o.limit.side != cmd.side
    )
    # Stable sort preserves insertion priority at a given price.
    for maker in sorted(opposite, key=lambda o: o.limit.limitCents, reverse=not buying):
        price = maker.limit.limitCents
        if not incoming.remaining or (
            price > cmd.limitCents if buying else price < cmd.limitCents
        ):
            break
        if maker.limit.owner == cmd.owner:
            raise Rejected("This order would trade with your own account.")
        qty = kernel.fill(maker.remaining, incoming.remaining)
        buyer, seller = (cmd, maker.limit) if buying else (maker.limit, cmd)
        credit, debit = kernel.settle(qty, price, buyer.limitCents)
        trade = f"t{len(state.fills) + 1}"
        state.post(buyer.owner, credit, "Buy", trade)
        state.post(seller.owner, debit, "Sell", trade)
        maker.remaining -= qty
        incoming.remaining -= qty
        state.fills.append(
            {
                "id": trade,
                "tick": len(state.commands),
                "maker": maker.limit.order,
                "taker": cmd.order,
                "qty": qty,
                "priceCents": price,
                "side": cmd.side,
            }
        )


def transition(before: State, cmd: Action, kernel: Kernel) -> State:
    if any(c.id == cmd.id for c in before.commands):
        raise Rejected("Command ID already used. Refresh the snapshot.")
    state = deepcopy(before)
    state.commands.append(cmd)
    if isinstance(cmd, Cancel):
        cancel(state, cmd)
    else:
        place(state, cmd, kernel)
    if state.totals() != before.totals() or any(
        min(asdict(account).values()) < 0 for account in state.accounts.values()
    ):
        raise RuntimeError("Ledger failed to reconcile")
    return state
