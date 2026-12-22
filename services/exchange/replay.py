"""Immutable recordings, deterministic command boundaries and disposable continuations."""

from dataclasses import dataclass
from typing import Literal

from agents import Event, Scenario, Strict
from checkpoint import MODEL, Checkpoint, journal, state_hash
from domain import MAX_IDS, Action
from pydantic import Field, model_validator
from simulation import END, Session

Change = Literal[
    "unchanged",
    "halt off",
    "halt on",
    "prevent sales",
    "remove shock",
    "maker size",
    "risk",
    "rates up",
    "earnings beat",
    "earnings miss",
    "corporate news",
]


class Input(Strict):
    tick: int = Field(ge=0, lt=END)
    command: Action

    @model_validator(mode="after")
    def visitor(self):
        c = self.command
        if c.owner != "visitor" or c.id.startswith("bot") or c.order.startswith("bot"):
            raise ValueError("Only visitor commands are accepted")
        return self


class Fork(Strict):
    tick: int = Field(ge=0, le=END)
    # Zero means end of tick. Otherwise the last sequence of an atomic group.
    after: int = Field(default=0, ge=0, le=20000)
    change: Change = "unchanged"
    amount: int = Field(default=100, ge=1, le=1000)

    def apply(self, s):
        kind = self.change
        if kind == "unchanged":
            return
        if kind.startswith("halt "):
            # Preserve the once-per-session rearming rule.
            s.armed = kind == "halt on" and not s.halt_until
        elif kind in ("prevent sales", "remove shock"):
            if kind == "prevent sales":
                s.schedule = [
                    e
                    for e in s.schedule
                    if not (e.tick > s.tick and e.kind == "sell-off")
                ]
                for a in s.agents.values():
                    a.program = 0
            else:
                if s.tick >= s.config.shock:
                    raise ValueError("Fork before the scheduled shock")
                s.schedule = [e for e in s.schedule if e.tick != s.config.shock]
        elif kind in ("maker size", "risk"):
            for a in s.agents.values():
                if kind == "maker size" and a.role == "maker":
                    a.p = a.p.model_copy(update={"size": self.amount})
                if kind == "risk":
                    a.p = a.p.model_copy(update={"risk": self.amount})
        else:
            if s.tick >= 719:
                raise ValueError("News must arrive by tick 719")
            s.schedule.insert(
                0, Event(tick=s.tick + 1, kind=kind, magnitude=self.amount)
            )


class Recipe(Strict):
    model: Literal["hbr-5.1"] = MODEL
    journalVersion: Literal[1] = 1
    eventVersion: Literal[1] = 1
    config: Scenario = Scenario()
    interval: int = Field(default=60, ge=15, le=390)
    inputs: list[Input] = Field(default=[], max_length=MAX_IDS)
    fork: Fork | None = None
    orders: list[Input] = Field(default=[], max_length=128)

    @model_validator(mode="after")
    def validate_recipe(self):
        if self.orders and (
            not self.fork or any(o.tick < self.fork.tick for o in self.orders)
        ):
            raise ValueError("Create a fork before entering orders")
        commands = self.inputs + self.orders
        if len({c.command.id for c in commands}) != len(commands):
            raise ValueError("Duplicate command ID")
        return self


def boundary(events, index):
    if not 1 <= index <= len(events):
        raise ValueError("Unknown event")
    cmd = events[index - 1]["commandId"]
    while cmd and index < len(events) and events[index]["commandId"] == cmd:
        index += 1
    return index


class AtCursor(Exception):
    """Unwind an inspection only. Continuations always restart from a complete tick."""


class Playback(Session):
    cursor = 0
    fork = None
    applied = False

    def observe(self):
        n = len(self.events)
        if (
            self.fork
            and self.fork.after == n
            and self.tick == self.fork.tick
            and not self.applied
        ):
            self.fork.apply(self)
            self.applied = True
        if self.cursor == n:
            raise AtCursor

    def announce(self, event):
        # The original step may already be iterating this tick's news when
        # the fork is taken (e.g. just after the shortage is published).
        if (
            self.applied
            and self.fork.change == "prevent sales"
            and event.kind == "sell-off"
        ):
            return
        super().announce(event)
        if (
            self.applied
            and self.fork.change == "prevent sales"
            and event.kind == "sell-off"
        ):
            # Forked on the announcement itself, before allocations were made.
            for agent in self.agents.values():
                agent.program = 0

    def emit(self, kind, command=None, **data):
        event = super().emit(kind, command, **data)
        if command is None:
            self.observe()
        return event

    def submit(self, c):
        result = super().submit(c)
        self.observe()
        return result


def advance(
    recipe, point, log, end, *, cursor=0, save=None, progress=None, observe=None
):
    """Only external commands are resubmitted. The agents regenerate their own orders."""
    pool = {v: v for _, v in point.streams} if point else {}
    actions = {}
    for item in recipe.inputs:
        actions.setdefault(item.tick, []).append(item.command)
    orders = {}
    for item in recipe.orders:
        orders.setdefault(item.tick, []).append(item.command)
    s = point.restore(log, Playback) if point else Playback.__new__(Playback)
    s.cursor = cursor
    s.fork = recipe.fork
    s.applied = bool(point and s.fork and point.tick >= s.fork.tick)
    try:
        if not point:
            s.__init__(recipe.config.model_copy(deep=True))
        while True:
            if not point or s.tick != point.tick:
                for command in actions.get(s.tick, []):
                    s.submit(command)
                if s.fork and s.tick == s.fork.tick and not s.applied:
                    if s.fork.after:
                        raise ValueError("Invalid fork command boundary")
                    s.fork.apply(s)
                    s.applied = True
                for command in orders.get(s.tick, []):
                    s.submit(command)
                if save is not None and (s.tick % recipe.interval == 0 or s.complete):
                    save[s.tick] = Checkpoint.capture(s, pool)
            if observe:
                observe(s)
            if progress and s.tick % 10 == 0:
                progress(s.tick)
            if s.tick >= end or s.complete:
                break
            s.step()
        if cursor:
            raise ValueError("Cursor not reached")
    except AtCursor:
        pass
    return s


@dataclass(frozen=True)
class Recording:
    recipe: Recipe
    points: dict[int, Checkpoint]
    log: dict
    parent: str | None = None

    @property
    def end(self):
        return max(self.points)

    @property
    def events(self):
        return self.log["events"]

    @classmethod
    def record(cls, recipe, progress=None, base=None):
        recipe = recipe.model_copy(deep=True)
        points = {}
        start = None
        if base and recipe.fork:
            # Immutable bytes can be shared. A checkpoint at the fork may already
            # contain later commands at that tick, so only reuse earlier points.
            points = {t: p for t, p in base.points.items() if t < recipe.fork.tick}
            if points:
                start = points[max(points)]
        s = advance(
            recipe,
            start,
            base.log if start else None,
            END,
            save=points,
            progress=progress,
        )
        if recipe.fork and not s.applied:
            raise ValueError("Fork outside session")
        if any(
            item.command.id not in s.receipts for item in recipe.inputs + recipe.orders
        ):
            raise ValueError("Order outside session")
        return cls(recipe, points, journal(s))

    def seek(self, tick, event=0):
        if not 0 <= tick <= self.end:
            raise ValueError("Tick outside session")
        cursor = boundary(self.events, event) if event else 0
        if cursor and self.events[event - 1]["tick"] != tick:
            raise ValueError("Event belongs to another tick")
        start = max(
            (t for t in self.points if t < tick or (not cursor and t == tick)),
            default=None,
        )
        s = advance(self.recipe, self.points.get(start), self.log, tick, cursor=cursor)
        if (
            s.book.ledger != self.log["ledger"][: len(s.book.ledger)]
            or s.book.fills != self.log["fills"][: len(s.book.fills)]
        ):
            raise ValueError("Replay diverged from settlements")
        if s.events != self.events[: len(s.events)] or (
            not cursor
            and len(s.events) < len(self.events)
            and self.events[len(s.events)]["tick"] <= tick
        ):
            raise ValueError("Replay diverged from the event log")
        if (
            not cursor
            and tick in self.points
            and state_hash(s) != self.points[tick].sha
        ):
            raise ValueError("Replay diverged from checkpoint")
        return s

    def branch(self, fork, orders=(), progress=None):
        if self.recipe.fork:
            raise ValueError("Select the original recording to start a new alternative")
        if fork.after:
            fork = fork.model_copy(update={"after": boundary(self.events, fork.after)})
        recipe = Recipe(
            **{**self.recipe.model_dump(), "fork": fork, "orders": list(orders)}
        )
        other = Recording.record(recipe, progress, self)
        n = fork.after or sum(e["tick"] <= fork.tick for e in self.events)
        if self.events[:n] != other.events[:n]:
            raise ValueError("Branch prefix changed")
        return other

    def depth_history(self):
        """Sample complete books on replay, outside the archived economic state."""
        columns = []

        def sample(session):
            if session.tick % 5 and not session.complete:
                return
            frame = session.stats.summary(session.book)
            columns.append(
                {"tick": session.tick, "bids": frame["bids"], "asks": frame["asks"]}
            )

        end = advance(self.recipe, None, None, self.end, observe=sample)
        if end.events != self.events or state_hash(end) != self.points[self.end].sha:
            raise ValueError("Depth replay diverged from recording")
        return columns

    def describe(self):
        return {
            "parent": self.parent,
            "recipe": self.recipe.model_dump(),
            "end": self.end,
            "events": self.events,
            "checkpoints": {t: p.sha for t, p in self.points.items()},
        }


def inspect(s):
    b = s.book
    halts = [e for e in s.events if e["kind"] == "halt"]
    return {
        **s.snapshot(),
        "sha": state_hash(s),
        "armed": s.armed,
        "trades": len(b.fills),
        "halts": len(halts),
        "rejected": sum(e["kind"] == "rejected" for e in s.events),
        "haltSeconds": sum(min(e["until"], s.tick) - e["tick"] for e in halts),
        "totals": b.totals(),
        "resting": [
            {**o.limit.model_dump(), "remaining": o.remaining, "arrival": o.arrival}
            for _, _, key in sorted(b.bids) + sorted(b.asks)
            if (o := b.orders[key])
        ],
        "pending": [e.model_dump() for e in s.schedule if e.tick > s.tick],
        "postings": [
            row
            for row in b.ledger[-260:]
            if b.commands and row["command"] == b.commands[-1].id
        ],
    }
