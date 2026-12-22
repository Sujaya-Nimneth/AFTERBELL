"""Replay the documented preset sweep against the release candidate."""

from typing import get_args

from agents import Scenario
from engine import reconcile
from simulation import END, Session


def sweep():
    for preset in get_args(Scenario.model_fields["preset"].annotation):
        halts = commands = 0
        for seed in [*range(16), 941]:
            market = Session(Scenario(preset=preset, seed=seed))
            while not market.complete:
                market.step()
            assert market.tick == END, (preset, seed)
            reconcile(market.book)
            assert not any(e["kind"] == "rejected" for e in market.events)
            for row in market.snapshot()["ranks"]:
                name = row["name"]
                b = market.opening[name]
                assert row["pnl"] == row["value"] - b.freeCash - 10000 * b.freeShares
                if name in market.agents:
                    inventory = row["freeShares"] + row["heldShares"]
                    assert abs(inventory - b.freeShares) <= market.agents[name].p.risk
            commands += market.book.sequence
            halts += sum(e["kind"] == "halt" for e in market.events)
        print(f"{preset} · 17 sessions · {commands} commands · halts {halts}")


if __name__ == "__main__":
    sweep()
