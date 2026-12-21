"""Exercise an actual local executable through the same process as the exchange."""

import hashlib
import json
import subprocess
from contextlib import closing
from pathlib import Path
from random import Random

from agents import Scenario
from api import fixture, initial, snapshot
from domain import MAX_PRICE, MAX_QTY, MAX_SEQUENCE
from engine import Reference, Rejected, check, transition
from rattle import REQUEST, Compare, Process, Rattle
from simulation import Session
from test_differential import SEEDS, histories, parse


def step(state, command, kernel):
    try:
        return transition(state, parse(command), kernel), None
    except Rejected as exc:
        return state, exc.code


def golden(kernel):
    state = initial()
    trace = []
    for i, command in enumerate(fixture["commands"], 1):
        state = transition(state, parse(command), kernel)
        row = snapshot(state)
        trace.append(row)
        if i in (3, 4):
            check(
                "accounts",
                fixture[f"afterC{i}"],
                {
                    owner: [a[k] for k in fixture["accountFields"]]
                    for owner, a in row["accounts"].items()
                },
            )
        check("totals", (200000, 10), state.totals())
    check(
        "fills",
        fixture["expectedFills"],
        [
            {key: f[key] for key in ("maker", "taker", "qty", "priceCents")}
            for f in state.fills
        ],
    )
    return trace


def boundaries(kernel):
    rng = Random(817)
    for i in range(256):
        q, p = (
            rng.choice([1, MAX_QTY, rng.randint(1, MAX_QTY)]),
            rng.choice([1, MAX_PRICE, rng.randint(1, MAX_PRICE)]),
        )
        incoming = rng.choice([1, q, MAX_QTY])
        f = kernel.fill(q, incoming)
        kernel.settle(f, p, rng.choice([p, MAX_PRICE]), incoming)
        kernel.first(bool(i % 2), p, 1, rng.choice([1, p, MAX_PRICE]), MAX_SEQUENCE)
        kernel.release(bool(i % 2), q if i % 3 else 0, p)


def invalid_frames(binary):
    # Broken version, operation, serial, quantities, price, tie, side and padding.
    bad = [
        (2, 1, 1, 1, 1, 0, 0, 0),
        (1, 5, 1, 1, 1, 0, 0, 0),
        (1, 1, 0, 1, 1, 0, 0, 0),
        (1, 1, 1, 0, 1, 0, 0, 0),
        (1, 1, 1, 2**32 - 1, 1, 0, 0, 0),
        (1, 2, 1, 7, 3, 1, 1, 0),
        (1, 2, 1, 1, 1, 2, 1, 0),
        (1, 2, 1, 1, 1, 1, MAX_PRICE + 1, 0),
        (1, 3, 1, 1, 1, 2, 1, 2),
        (1, 4, 1, 2, 1, 1, 0, 0),
        (1, 4, 1, 1, 1, 1, 0, 1),
    ]
    for request in [REQUEST.pack(*v) for v in bad] + [b"truncated"]:
        reply = subprocess.run(
            [binary], input=request, capture_output=True, timeout=3, env={}, check=True
        )
        check("bad request", b"", reply.stdout)
    return len(bad) + 1


def exercise(binary: Path, failure: Path, versions):
    context = {"versions": versions, "case": "ten-shares"}
    try:
        with closing(Process(binary)) as process:
            actual = Rattle(process)
            compare = Compare(actual)
            expected = golden(Reference())
            check("direct trace", expected, golden(actual))
            check("compare trace", expected, golden(compare))
            context.update(case="boundaries", seed=817)
            boundaries(compare)
            count = 0
            for seed in SEEDS:
                for book, number, cmd, before, python, code in histories(seed):
                    if number == 1:
                        candidate = before
                    context.update(
                        case="orders",
                        seed=seed,
                        book=book,
                        step=number,
                        command=cmd,
                    )
                    candidate, other = step(candidate, cmd, compare)
                    check("rejection", code, other)
                    check("economic trace", True, python == candidate)
                    count += 1
            context.update(case="flash crash", seed=941)
            control = Session(Scenario())
            market = Session(Scenario(), compare)
            while not control.complete:
                context.update(tick=control.tick + 1)
                control.step()
                market.step()
                check("event count", len(control.events), len(market.events))
            check("market ledger", True, control.book == market.book)
            check("market events", True, control.events == market.events)
            check("market reopening", 720, market.halt_until)
            context.update(case="invalid frames")
            invalid = invalid_frames(binary)
            return {
                "commands": count,
                "market": {
                    "commands": market.book.sequence,
                    "fills": len(market.book.fills),
                    "events": len(market.events),
                    "volume": market.book.volume,
                },
                "seeds": SEEDS,
                "decisions": compare.calls,
                "boundaryGroups": 256,
                "invalidFrames": invalid,
                "traceSha256": hashlib.sha256(
                    json.dumps(expected, sort_keys=True).encode()
                ).hexdigest(),
                "fills": expected[-1]["fills"],
                "accounts": expected[-1]["accounts"],
            }
    except Exception as exc:
        # Any kernel divergence is reproducible with one pure call, no book required.
        context["failure"] = getattr(exc, "trace", str(exc))
        failure.write_text(json.dumps(context, indent=2, default=str) + "\n")
        raise
