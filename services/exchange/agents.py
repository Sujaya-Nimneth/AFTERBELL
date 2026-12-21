"""Strategy inputs contain no book object, other accounts, clock schedule or future news."""

from dataclasses import dataclass
from random import Random
from typing import Literal

from domain import MAX_PRICE, Balance
from pydantic import BaseModel, ConfigDict, Field, model_validator

Role = Literal[
    "maker", "value", "momentum", "noise", "institution", "seeker", "panic", "reversion"
]
News = Literal[
    "rates up",
    "rates down",
    "earnings beat",
    "earnings miss",
    "recession",
    "corporate news",
    "sell-off",
    "shortage",
    "bubble",
    "panic",
]
REFERENCE = 10000


class Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)


class Parameters(Strict):
    cash: int = Field(default=5_000_000, ge=0, le=100_000_000)
    shares: int = Field(default=300, ge=0, le=100_000)
    risk: int = Field(default=200, ge=1, le=10000)
    interval: int = Field(default=10, ge=1, le=780)
    size: int = Field(default=5, ge=1, le=1000)
    sensitivity: int = Field(default=100, ge=0, le=300)
    edge: int = Field(default=3, ge=1, le=1500)


class Event(Strict):
    tick: int = Field(ge=1, le=719)
    kind: News
    magnitude: int = Field(default=100, ge=1, le=1000)


DEFAULT_MIX = {
    "maker": 4,
    "value": 5,
    "momentum": 5,
    "noise": 10,
    "institution": 1,
    "seeker": 3,
    "panic": 2,
    "reversion": 2,
}
DEFAULTS = {
    "maker": Parameters(size=22, edge=5),
    "value": Parameters(size=16, edge=170),
    "institution": Parameters(size=80, shares=3000, risk=3000, interval=5),
}


class Scenario(Strict):
    preset: Literal[
        "Normal session",
        "Liquidity withdrawal",
        "Institutional sell-off",
        "Flash crash",
    ] = "Flash crash"
    seed: int = Field(default=941, ge=0, le=2**32 - 1)
    mix: dict[Role, int] = DEFAULT_MIX
    shock: int = Field(default=660, ge=1, le=719)
    quantity: int = Field(default=400, ge=1, le=10000)
    threshold: int = Field(default=700, ge=1, le=5000)
    parameters: dict[str, Parameters] = {}
    events: list[Event] = Field(default=[], max_length=12)

    def population(self):
        for role in DEFAULT_MIX:
            for index in range(self.mix.get(role, 0)):
                name = f"{role}-{index + 1}"
                yield (
                    name,
                    role,
                    index,
                    self.parameters.get(name, DEFAULTS.get(role, Parameters())),
                )

    def allocations(self):
        count = self.mix.get("institution", 0)
        # Split a single parent quantity, in stable account order.
        return {
            f"institution-{i + 1}": self.quantity // count
            + int(i < self.quantity % count)
            for i in range(count)
        }

    @model_validator(mode="after")
    def validate_session(self):
        if (
            min(self.mix.values(), default=0) < 0
            or not 1 <= sum(self.mix.values()) <= 63
        ):
            raise ValueError("Choose 1–63 agents with nonnegative counts")
        population = {n: p for n, _, _, p in self.population()}
        if self.parameters.keys() - population.keys():
            raise ValueError("Parameters require an active agent")
        sales = int(self.preset in ("Flash crash", "Institutional sell-off")) + sum(
            e.kind == "sell-off" for e in self.events
        )
        if sales:
            allocations = self.allocations()
            if not allocations:
                raise ValueError("Sell programs require an institution")
            for name, qty in allocations.items():
                p = population[name]
                if min(p.risk, p.shares) < sales * qty:
                    raise ValueError(
                        f"Fund {name} and its risk allowance for {sales * qty} shares"
                    )
        return self


@dataclass(frozen=True)
class Tape:
    last: int = REFERENCE
    bid: int | None = None
    ask: int | None = None
    bid_size: int = 0
    ask_size: int = 0
    change: int = 0
    mean: int = REFERENCE
    valuation: int = 0
    stress: bool = False
    thin: bool = False


@dataclass(frozen=True)
class Intent:
    side: str
    price: int
    qty: int
    rest: bool = False


def maker(a, t):
    skew = (a.inventory - a.p.shares) // 5
    half = a.p.edge + a.random.randrange(4) + min(30, abs(t.change) // 5)
    center = (3 * t.last + REFERENCE + a.signal(t)) // 4 - skew
    if not t.thin:
        yield Intent(
            "buy", min(center - half, (t.ask or MAX_PRICE) - 1), a.p.size, True
        )
    yield Intent("sell", max(center + half, (t.bid or 0) + 1), a.p.size, True)


def value(a, t):
    fair = a.estimate + a.signal(t)
    # Patient demand at heterogeneous discounts. Leave these orders in FIFO.
    yield Intent("buy", fair - a.p.edge * (1 + a.index % 6), a.p.size, True)


def cross(a, t, buy, size=None):
    price = t.ask if buy else t.bid
    if price:
        yield Intent("buy" if buy else "sell", price, size or a.p.size)


def momentum(a, t):
    strength = t.change + a.signal(t) // 4
    if abs(strength) >= a.p.edge:
        yield from cross(a, t, strength > 0)


def reversion(a, t):
    gap = t.mean + a.signal(t) // 4 - t.last
    if abs(gap) >= a.p.edge:
        yield from cross(a, t, gap > 0)


def noise(a, t):
    buy = a.random.randrange(100) < 50 + max(-40, min(40, a.signal(t) // 3))
    yield from cross(a, t, buy, a.random.randint(1, a.p.size))


def seeker(a, t):
    buy = t.ask_size >= t.bid_size
    if max(t.bid_size, t.ask_size) >= a.p.edge:
        yield from cross(a, t, buy, min(a.p.size, max(t.bid_size, t.ask_size)))


def panic(a, t):
    if t.stress or t.change <= -a.p.edge * 10:
        yield Intent("sell", max(1, t.last * 90 // 100), a.p.size)


def institution(a, t):
    if a.program:
        yield Intent("sell", max(1, t.last * 80 // 100), min(a.p.size, a.program))


STRATEGIES = {
    f.__name__: f
    for f in (maker, value, momentum, reversion, noise, seeker, panic, institution)
}


class Agent:
    def __init__(self, seed, name, role, index, params):
        self.name, self.role, self.index, self.p = name, role, index, params
        self.random = Random(f"{seed}/{name}")
        self.estimate = REFERENCE + self.random.randint(-35, 35)
        self.inventory = params.shares
        self.program = 0
        self.due = 0
        self.history: list[int] = []

    def signal(self, tape):
        return tape.valuation * self.p.sensitivity // 100

    def decide(self, tape: Tape, own: Balance):
        self.inventory = own.freeShares + own.heldShares
        for proposal in STRATEGIES[self.role](self, tape):
            price = max(1, min(MAX_PRICE, proposal.price))
            if proposal.side == "buy":
                capacity = min(
                    own.freeCash // price, self.p.shares + self.p.risk - self.inventory
                )
            else:
                capacity = min(
                    own.freeShares, own.freeShares - self.p.shares + self.p.risk
                )
            qty = min(capacity, proposal.qty)
            if qty > 0:
                yield Intent(proposal.side, price, qty, proposal.rest)
