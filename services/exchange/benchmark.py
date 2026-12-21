"""Run each size in a fresh process to isolate peak RSS."""

import resource
import sys
from statistics import median, quantiles
from time import perf_counter_ns

from agents import DEFAULT_MIX, Scenario
from simulation import Session


class Measured(Session):
    def submit(self, c):
        start = perf_counter_ns()
        result = super().submit(c)
        times.append((perf_counter_ns() - start) / 1000)
        return result


if __name__ == "__main__":
    n = int(sys.argv[1])
    mix = {k: max(1, v * n // 32) for k, v in DEFAULT_MIX.items()}
    mix["noise"] += n - sum(mix.values())
    times = []
    rates = []
    for _ in range(7):
        start = perf_counter_ns()
        session = Measured(Scenario(mix=mix))
        while not session.complete:
            session.step()
        rates.append(session.book.sequence * 1e9 / (perf_counter_ns() - start))
        count = session.book.sequence
        fills = len(session.book.fills)
        del session
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (
        1048576 if sys.platform == "darwin" else 1024
    )
    print(
        f"{n} agents · {count} commands · {fills} fills · {median(rates):.0f} cmd/s · submit p50 {median(times):.0f} µs p95 {quantiles(times, n=100)[94]:.0f} µs · peak {rss:.1f} MiB"
    )
