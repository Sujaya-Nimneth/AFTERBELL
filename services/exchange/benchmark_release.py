"""Additional release measurements. Each market retains all production limits."""

import json
import resource
import sys
from statistics import median
from time import perf_counter_ns as ns
from time import process_time_ns
from unittest.mock import patch

import engine
import replay
import simulation
from agents import DEFAULT_MIX, Parameters, Scenario
from domain import Balance, Limit
from engine import Reference, State, transition


def distribution(values):
    ordered = sorted(values)
    return {
        "p50": round(median(values), 3),
        "p95": round(ordered[(95 * len(values) - 1) // 100], 3),
    }


def exchange():
    # Independent one-fill commands against the same immutable best ask.
    kernel = Reference()
    ask = Limit(
        kind="limit",
        id="s",
        order="s",
        owner="S",
        side="sell",
        qty=10,
        limitCents=10000,
    )
    bid = Limit(
        kind="limit", id="b", order="b", owner="B", side="buy", qty=7, limitCents=10100
    )
    initial = transition(
        State({"S": Balance(freeShares=10), "B": Balance(freeCash=100000)}), ask, kernel
    )
    elapsed, match, settlement = [], [], []

    def timed(fn, samples):
        def call(*args):
            start = ns()
            result = fn(*args)
            samples.append((ns() - start) / 1000)
            return result

        return call

    with (
        patch.object(engine, "best_pair", timed(engine.best_pair, match)),
        patch.object(engine, "settle", timed(engine.settle, settlement)),
    ):
        for _ in range(5000):
            t = ns()
            final = transition(initial, bid, kernel)
            elapsed.append((ns() - t) / 1000)
            assert final.volume == 7 and final.accounts["B"].freeCash == 30000
    return {
        "ordersPerSecond": round(len(elapsed) * 1e6 / sum(elapsed)),
        "transitionUs": distribution(elapsed),
        "candidateUs": distribution(match),
        "settleUs": distribution(settlement),
    }


def extended():
    # Change the horizon only in this process. Slow maker refresh so the book
    # fits the same 1,024-command proof domain over a longer recording.
    config = Scenario(
        parameters={
            f"maker-{i}": Parameters(size=22, edge=5, interval=80) for i in range(1, 5)
        }
    )
    with patch.object(simulation, "END", 1800), patch.object(replay, "END", 1800):
        run = replay.Recording.record(replay.Recipe(config=config))
        assert run.end == 1800
        times = []
        for i in range(61):
            t = ns()
            view = replay.inspect(run.seek((i * 137) % 1801 if i < 60 else 1800))
            times.append((ns() - t) / 1e6)
        return {
            "commands": len(run.log["commands"]),
            "events": len(run.events),
            "seekMs": distribution(times),
            "maxMs": round(max(times), 2),
            "sha": view["sha"],
        }


def population(n):
    size = min(n, 50) if n > 63 else n
    mix = {k: max(1, v * size // 32) for k, v in DEFAULT_MIX.items()}
    mix["noise"] += size - sum(mix.values())
    assert n % size == 0
    config = Scenario(mix=mix)
    t, c = ns(), process_time_ns()
    markets = [simulation.Session(config) for _ in range(n // size)]
    for _ in range(simulation.END):
        for m in markets:
            m.step()
    elapsed = (ns() - t) / 1e9
    count = sum(m.book.sequence for m in markets)
    assert all(m.tick == 780 and m.book.totals() == m.book.opening for m in markets)
    return {
        "agents": n,
        "books": len(markets),
        "commands": count,
        "seconds": round(elapsed, 3),
        "cmdPerSec": round(count / elapsed),
        "ticksPerSec": round(780 / elapsed, 1),
        "cpuPercent": round((process_time_ns() - c) / 1e7 / elapsed, 1),
    }


if __name__ == "__main__":
    result = (
        population(int(sys.argv[1]))
        if len(sys.argv) > 1
        else {"exchange": exchange(), "extended": extended()}
    )
    result["peakMiB"] = round(
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        / (1048576 if sys.platform == "darwin" else 1024),
        1,
    )
    print(json.dumps(result))
