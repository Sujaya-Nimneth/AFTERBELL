"""Data-only checkpoints. Append-only rows live once in the session journal."""

import base64
import hashlib
import json
import struct
import zlib
from dataclasses import dataclass
from random import Random

from agents import REFERENCE, Agent, Event, Parameters, Scenario
from analytics import Analytics, Position
from domain import Action, Balance
from engine import Breaker, Order, Reference, State, reconcile
from pydantic import TypeAdapter
from simulation import Session

MODEL = "hbr-5.1"
CLOCK = ("tick", "halt_until", "thin_until", "stress_until", "valuation", "armed")
MEMORY = ("estimate", "inventory", "program", "due", "history")
COMMAND = TypeAdapter(Action)
MT = struct.Struct(">625I")


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def memory(a):
    version, words, gaussian = a.random.getstate()
    return {
        **{k: getattr(a, k) for k in MEMORY},
        "p": a.p.model_dump(),
        "random": [version, base64.b64encode(MT.pack(*words)).decode(), gaussian],
    }


def journal(s):
    return {
        "events": s.events,
        "commands": [[c.model_dump(), e["sequence"]] for c, e in s.receipts.values()],
        "ledger": s.book.ledger,
        "fills": s.book.fills,
    }


def economic(s, rows):
    b = s.book
    return {
        "checkpointVersion": 1,
        "model": MODEL,
        "config": s.config.model_dump(),
        "clock": {k: getattr(s, k) for k in CLOCK},
        "schedule": [e.model_dump() for e in s.schedule],
        "agents": {name: memory(a) for name, a in s.agents.items()},
        "opening": {k: vars(v) for k, v in s.opening.items()},
        "accounts": {k: vars(v) for k, v in b.accounts.items()},
        "orders": {
            k: [
                o.limit.id,
                o.arrival,
                o.remaining,
                o.filled,
                o.cancelled,
                o.closeReason,
            ]
            for k, o in b.orders.items()
        },
        "bids": b.bids,
        "asks": b.asks,
        "volume": b.volume,
        "stats": {
            **vars(s.stats),
            "positions": {k: vars(v) for k, v in s.stats.positions.items()},
        },
        "lengths": {k: len(v) for k, v in rows.items()},
        "history": digest(rows),
    }


def state_hash(s):
    return digest(economic(s, journal(s)))


@dataclass(frozen=True)
class Checkpoint:
    tick: int
    sha: str
    data: bytes
    # MT19937 retains 624 words between twists. Only the cursor usually changes.
    streams: tuple[tuple[str, str], ...] = ()

    @classmethod
    def capture(cls, s, pool=None):
        state = economic(s, journal(s))
        sha = digest(state)
        if pool is None:
            pool = {}
        streams = []
        # 624 four-byte words end exactly at a Base64 block boundary.
        split = (MT.size - 4) // 3 * 4
        for name, agent in state["agents"].items():
            packed = agent["random"][1]
            words = packed[:split]
            streams.append((name, pool.setdefault(words, words)))
            agent["random"][1] = packed[split:]
        return cls(s.tick, sha, zlib.compress(canonical(state), 1), tuple(streams))

    def restore(self, log, kind=Session):
        try:
            decoder = zlib.decompressobj()
            raw = decoder.decompress(self.data, 2 * 1024 * 1024)
            if not decoder.eof or decoder.unused_data:
                raise ValueError("Incomplete, oversized or trailing checkpoint data")
            data = json.loads(raw)
        except zlib.error as exc:
            raise ValueError("Damaged checkpoint compression") from exc
        for name, words in self.streams:
            random = data["agents"][name]["random"]
            random[1] = words + random[1]
        data["stats"]["bars"] = {int(k): v for k, v in data["stats"]["bars"].items()}
        if digest(data) != self.sha:
            raise ValueError("Checkpoint digest mismatch")
        if (
            data["checkpointVersion"] != 1
            or data["model"] != MODEL
            or data["clock"]["tick"] != self.tick
        ):
            raise ValueError("Incompatible checkpoint")
        rows = {k: log[k][:n] for k, n in data["lengths"].items()}
        # Copy the prefix once. Replaying the constructor would submit opening orders twice.
        encoded = canonical(rows)
        if hashlib.sha256(encoded).hexdigest() != data["history"]:
            raise ValueError("Journal digest mismatch")
        rows = json.loads(encoded)
        s = kind.__new__(kind)
        s.config = Scenario(**data["config"])
        s.opening = {k: Balance(**v) for k, v in data["opening"].items()}
        s.kernel = Reference()
        s.breaker = Breaker(REFERENCE, s.config.threshold)
        s.running, s.speed, s.frozen = False, 1, None
        vars(s).update(data["clock"])
        s.schedule = [Event(**row) for row in data["schedule"]]
        s.agents = {}
        # Preserve rotation by population order, never by sorted JSON key.
        for name, role, index, _ in s.config.population():
            m = data["agents"][name]
            a = Agent.__new__(Agent)
            a.name, a.role, a.index, a.p = name, role, index, Parameters(**m["p"])
            vars(a).update({k: m[k] for k in MEMORY})
            a.random = Random(0)
            version, words, gaussian = m["random"]
            a.random.setstate(
                (version, MT.unpack(base64.b64decode(words, validate=True)), gaussian)
            )
            s.agents[name] = a
        s.makers = [a for a in s.agents.values() if a.role == "maker"]
        s.flow = [
            a for a in s.agents.values() if a.role not in ("maker", "institution")
        ]
        s.stats = Analytics(s.opening)
        stats = data["stats"]
        vars(s.stats).update(stats)
        s.stats.positions = {k: Position(**v) for k, v in stats["positions"].items()}
        s.stats.bars = dict(sorted(stats["bars"].items()))
        b = s.book = State(s.opening)
        b.accounts = {k: Balance(**v) for k, v in data["accounts"].items()}
        b.bids, b.asks = [list(map(tuple, data[k])) for k in ("bids", "asks")]
        b.volume = data["volume"]
        s.events, b.fills, b.ledger = rows["events"], rows["fills"], rows["ledger"]
        s.receipts = {}
        for record, seq in rows["commands"]:
            cmd = COMMAND.validate_python(record)
            event = s.events[seq - 1]
            s.receipts[cmd.id] = (cmd, event)
            if event["kind"] != "rejected":
                b.commands.append(cmd)
        b.orders = {
            k: Order(s.receipts[cmd][0], *args)
            for k, (cmd, *args) in data["orders"].items()
        }
        reconcile(b)
        return s
