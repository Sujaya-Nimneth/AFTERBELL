"""Incremental, read-only accounting over committed fills."""

from copy import copy
from dataclasses import dataclass
from math import log, sqrt

from agents import REFERENCE


@dataclass
class Position:
    cash: int
    shares: int
    cost: int
    peak: int
    realized: int = 0
    drawdown: float = 0

    def mark(self, price):
        value = self.cash + self.shares * price
        self.peak = max(value, self.peak)
        if self.peak:
            self.drawdown = max(self.drawdown, 1 - value / self.peak)
        return value

    def sell(self, qty, price):
        basis = (self.cost * qty + self.shares // 2) // self.shares
        self.cost -= basis
        self.shares -= qty
        self.cash += qty * price
        self.realized += qty * price - basis


class Analytics:
    def __init__(self, accounts):
        self.positions = {
            k: Position(
                b.freeCash,
                b.freeShares,
                b.freeShares * REFERENCE,
                b.freeCash + b.freeShares * REFERENCE,
            )
            for k, b in accounts.items()
        }
        self.bars = {}
        self.last = None
        self.peak = 0
        self.drawdown = self.variance = 0
        self.activity = {}

    def stage(self):
        # Marking a fill changes every position and at most the active bar.
        other = copy(self)
        other.positions = {k: Position(**vars(v)) for k, v in self.positions.items()}
        other.bars = {k: v.copy() for k, v in self.bars.items()}
        other.activity = self.activity.copy()
        return other

    def record(self, tick, fill, buyer, seller):
        p, q = fill["priceCents"], fill["qty"]
        t = tick // 60 * 60
        bar = self.bars.setdefault(
            t, {"tick": t, "open": p, "high": p, "low": p, "close": p, "volume": 0}
        )
        bar.update(
            high=max(p, bar["high"]),
            low=min(p, bar["low"]),
            close=p,
            volume=bar["volume"] + q,
        )
        if self.last:
            self.variance += log(p / self.last) ** 2
        self.last = p
        self.peak = max(p, self.peak)
        self.drawdown = max(self.drawdown, 1 - p / self.peak)
        b = self.positions[buyer]
        b.cash -= p * q
        b.cost += p * q
        b.shares += q
        self.positions[seller].sell(q, p)
        for account in self.positions.values():
            account.mark(p)
        for name in (buyer, seller):
            strategy = name.split("-")[0]
            self.activity[strategy] = self.activity.get(strategy, 0) + q

    def summary(self, state):
        ranks = []
        p = self.last or REFERENCE
        for name, pos in self.positions.items():
            b = state.accounts[name]
            value = b.freeCash + b.heldCash + (b.freeShares + b.heldShares) * p
            unrealized = pos.shares * p - pos.cost
            ranks.append(
                dict(
                    name=name,
                    value=value,
                    realized=pos.realized,
                    unrealized=unrealized,
                    pnl=pos.realized + unrealized,
                    drawdown=pos.drawdown,
                    **vars(b),
                )
            )
        ranks.sort(key=lambda r: (-r["pnl"], r["name"]))

        def levels(heap, reverse):
            depth = {}
            for _, _, key in heap:
                o = state.orders[key]
                price = o.limit.limitCents
                depth[price] = depth.get(price, 0) + o.remaining
            return sorted(depth.items(), reverse=reverse)

        bids, asks = levels(state.bids, True), levels(state.asks, False)
        spread = asks[0][0] - bids[0][0] if bids and asks else None
        bars = [bar.copy() for bar in self.bars.values()]
        return {
            "last": self.last,
            "ohlc": {
                "open": bars[0]["open"],
                "high": self.peak,
                "low": min(b["low"] for b in bars),
                "close": self.last,
            }
            if bars
            else None,
            "bars": bars,
            "volume": state.volume,
            "bids": bids,
            "asks": asks,
            "spread": spread,
            "activity": self.activity.copy(),
            "drawdown": self.drawdown,
            "volatility": sqrt(self.variance),
            "liquidity": sum(
                q for price, q in bids + asks if abs(price - p) * 100 <= p
            ),
            "ranks": ranks,
        }
