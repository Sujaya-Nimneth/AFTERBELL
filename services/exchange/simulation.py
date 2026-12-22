"""A finite single-writer HBR session. One tick is one whole simulated second."""

from dataclasses import asdict

from agents import REFERENCE, Agent, Event, Scenario, Tape
from analytics import Analytics
from domain import MAX_IDS, MAX_SEQUENCE, Action, Balance, Cancel, Limit
from engine import Breaker, Reference, Rejected, State, transition

END = 780
MOVES = {
    "rates up": -1,
    "rates down": 1,
    "earnings beat": 1,
    "earnings miss": -1,
    "recession": -1,
    "corporate news": 1,
    "bubble": 1,
    "panic": -1,
}


class Session:
    def __init__(self, config: Scenario, kernel=None):
        self.config = config
        self.kernel = kernel or Reference()
        self.agents = {
            n: Agent(config.seed, n, r, i, p) for n, r, i, p in config.population()
        }
        accounts = {
            n: Balance(freeCash=a.p.cash, freeShares=a.p.shares)
            for n, a in self.agents.items()
        }
        accounts["visitor"] = Balance(freeCash=10000000, freeShares=500)
        self.opening = accounts
        self.book = State(accounts)
        self.stats = Analytics(accounts)
        self.tick = self.halt_until = self.thin_until = self.stress_until = 0
        self.valuation = 0
        self.breaker = Breaker(REFERENCE, config.threshold)
        self.armed = True
        self.events = []
        self.receipts = {}
        self.frozen = None
        self.running = False
        self.speed = 1
        self.schedule = list(config.events)
        if config.preset in ("Liquidity withdrawal", "Flash crash"):
            self.schedule.append(Event(tick=config.shock, kind="shortage"))
        if config.preset in ("Institutional sell-off", "Flash crash"):
            self.schedule.append(Event(tick=config.shock, kind="sell-off"))
        self.makers = [a for a in self.agents.values() if a.role == "maker"]
        self.flow = [
            a for a in self.agents.values() if a.role not in ("maker", "institution")
        ]
        self.emit("open")
        for a in self.agents.values():
            if a.role in ("maker", "value"):
                self.act(a)

    @property
    def halted(self):
        return self.tick < self.halt_until

    @property
    def complete(self):
        return (
            self.tick >= END
            or self.book.sequence >= MAX_SEQUENCE
            or len(self.receipts) >= MAX_IDS
        )

    def emit(self, kind, command=None, **data):
        event = dict(
            sequence=len(self.events) + 1,
            tick=self.tick,
            kind=kind,
            commandId=command,
            **data,
        )
        self.events.append(event)
        return event

    def submit(self, c: Action):
        if c.id in self.receipts:
            old, result = self.receipts[c.id]
            if c != old:
                raise Rejected("COMMAND_CONFLICT", "Command ID already used.")
            return result
        if self.frozen or self.complete:
            raise Rejected("CLOSED", "Session ended. Create a new session.")
        # The writer publishes only on return. Roll back the event suffix and
        # staged accounting together if any post-match operation fails.
        before, stats = self.book, self.stats
        armed, until, running = self.armed, self.halt_until, self.running
        start = len(self.events)
        try:
            return self._commit(c, before)
        except BaseException:
            self.book, self.stats = before, stats
            self.armed, self.halt_until, self.running = armed, until, running
            del self.events[start:]
            self.receipts.pop(c.id, None)
            raise

    def _commit(self, c, before):
        try:
            if self.halted and not isinstance(c, Cancel):
                raise Rejected("HALTED", "Only cancellations during the halt.")
            self.book = transition(
                before, c, self.kernel, breaker=self.breaker if self.armed else None
            )
        except Rejected as e:
            result = self.emit(
                "rejected",
                c.id,
                code=e.code,
                detail=str(e),
                **c.model_dump(exclude={"kind", "id"}),
            )
        else:
            order = self.book.orders[c.order]
            result = self.emit(
                c.kind,
                c.id,
                **c.model_dump(exclude={"kind", "id"}),
                remaining=order.remaining,
                cancelled=order.cancelled,
                reason=order.closeReason,
                sideOfOrder=order.limit.side,
            )
            fills = self.book.fills[len(before.fills) :]
            if fills:
                self.stats = self.stats.stage()
                postings = {}
                for row in self.book.ledger[len(before.ledger) :]:
                    if row["trade"]:
                        postings.setdefault(row["trade"], []).append(row)
            for fill in fills:
                buyer, seller = c.owner, self.book.orders[fill["maker"]].limit.owner
                if fill["side"] == "sell":
                    buyer, seller = seller, buyer
                self.stats.record(self.tick, fill, buyer, seller)
                self.emit(
                    "fill",
                    c.id,
                    fill=fill,
                    buyer=buyer,
                    seller=seller,
                    postings=postings[fill["id"]],
                )
                if self.armed and self.breaker.trips(fill["priceCents"]):
                    self.armed = False
                    self.halt_until = self.tick + 60
                    self.emit("halt", c.id, trade=fill["id"], until=self.halt_until)
            if order.cancelled:
                self.emit(
                    "release",
                    c.id,
                    owner=c.owner,
                    order=c.order,
                    reason=order.closeReason,
                    posting=self.book.ledger[-1],
                )
        if self.complete or len(self.receipts) + 1 == MAX_IDS:
            self.running = False
        self.receipts[c.id] = (c, result)
        return result

    def tape(self):
        b = self.book

        def best(heap):
            if not heap:
                return None, 0
            p = heap[0][0]
            return abs(p), sum(
                b.orders[key].remaining for price, _, key in heap if price == p
            )

        bid, bq = best(b.bids)
        ask, aq = best(b.asks)
        prices = [f["priceCents"] for f in b.fills[-8:]] or [REFERENCE]
        return Tape(
            prices[-1],
            bid,
            ask,
            bq,
            aq,
            prices[-1] - prices[0],
            sum(prices) // len(prices),
            self.valuation,
            self.tick < self.stress_until,
            self.tick < self.thin_until,
        )

    def live(self, a):
        return [
            key
            for _, _, key in self.book.bids + self.book.asks
            if self.book.orders[key].limit.owner == a.name
        ]

    def cancel(self, a, key):
        if not self.complete:
            event = self.submit(
                Cancel(
                    id=f"bot{len(self.receipts)}",
                    kind="cancel",
                    order=key,
                    owner=a.name,
                )
            )
            a.history.append(event["sequence"])

    def act(self, a):
        if self.halted or self.complete or self.tick < a.due:
            return
        a.due = self.tick + a.p.interval
        if a.role == "maker":
            for key in self.live(a):
                self.cancel(a, key)
        elif a.role == "value" and self.live(a):
            return
        for intent in a.decide(self.tape(), self.book.accounts[a.name]):
            if self.halted or self.complete:
                break
            key = f"bot{len(self.receipts)}"
            result = self.submit(
                Limit(
                    kind="limit",
                    id=key,
                    order=key,
                    owner=a.name,
                    side=intent.side,
                    qty=intent.qty,
                    limitCents=intent.price,
                    tif="GTC" if intent.rest else "IOC",
                )
            )
            a.history.append(result["sequence"])
            if a.role == "institution" and result["kind"] == "limit":
                a.program -= intent.qty

    def announce(self, event):
        kind = event.kind
        self.valuation += MOVES.get(kind, 0) * event.magnitude
        self.emit(
            "news", news=kind, magnitude=event.magnitude, valuation=self.valuation
        )
        if kind in MOVES:
            # Reassess stale private limits only once the announcement is public.
            for a in self.agents.values():
                if a.role == "value" and a.p.sensitivity:
                    for key in self.live(a):
                        self.cancel(a, key)
        if kind == "shortage":
            self.thin_until = self.tick + 60
            for a in self.makers:
                for key in self.live(a):
                    if self.book.orders[key].limit.side == "buy":
                        self.cancel(a, key)
        if kind == "sell-off":
            for name, qty in self.config.allocations().items():
                a = self.agents[name]
                a.program += qty
                a.due = self.tick
        if kind in ("panic", "recession"):
            self.stress_until = self.tick + 60

    def step(self):
        if self.complete or self.frozen:
            return
        self.tick += 1
        if self.tick == self.halt_until:
            self.emit("reopen")
        for event in self.schedule:
            if event.tick == self.tick:
                self.announce(event)
        for a in self.agents.values():
            if a.program:
                self.act(a)
        if self.halted:
            if self.tick == self.halt_until - 59:
                for a in self.makers:
                    for key in self.live(a):
                        self.cancel(a, key)
        else:
            if self.makers and self.tick % 10 == 0:
                self.act(self.makers[(self.tick // 10 - 1) % len(self.makers)])
            if self.flow and self.tick % 2 == 0:
                self.act(self.flow[(self.tick // 2 - 1) % len(self.flow)])
        if self.complete:
            self.running = False
            self.emit("close")

    def snapshot(self):
        return dict(
            tick=self.tick,
            sequence=len(self.events),
            config=self.config.model_dump(),
            opening={k: asdict(v) for k, v in self.opening.items()},
            running=self.running,
            speed=self.speed,
            halted=self.halted,
            haltUntil=self.halt_until,
            complete=self.complete,
            frozen=self.frozen,
            visitorOrders=[
                {
                    "id": key,
                    "side": o.limit.side,
                    "remaining": o.remaining,
                    "price": o.limit.limitCents,
                }
                for _, _, key in self.book.bids + self.book.asks
                if (o := self.book.orders[key]).limit.owner == "visitor"
            ],
            **self.stats.summary(self.book),
        )
