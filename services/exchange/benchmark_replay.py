"""Median and nearest-rank p95 for deterministic Python replay, without HTTP or rendering."""

import resource
import sys
from math import ceil
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from archive import Library, export
from checkpoint import Checkpoint, state_hash
from replay import Fork, Recipe, Recording, advance, inspect


def measure(label, fn, count=30):
    latencies = []
    for i in range(count):
        start = perf_counter_ns()
        fn(i)
        latencies.append((perf_counter_ns() - start) / 1e6)
    mid = median(latencies)
    print(
        f"{label} · n={count} · median {mid:.2f} ms · p95 {sorted(latencies)[ceil(count * 0.95) - 1]:.2f} ms"
    )
    return mid


if __name__ == "__main__":
    r = Recording.record(Recipe())
    s = r.seek(660)
    point = r.points[660]
    measure("Capture at 660", lambda _: Checkpoint.capture(s))
    measure("Restore at 660", lambda _: point.restore(r.log))
    measure("Seek + inspect", lambda i: inspect(r.seek((i * 137) % 781)), 60)
    measure(
        "Fork at 659 through close",
        lambda _: r.branch(Fork(tick=659, change="halt off")),
        15,
    )

    def replay(_):
        result = advance(r.recipe, r.points[0], r.log, r.end)
        assert state_hash(result) == r.points[r.end].sha

    ms = measure("Replay from opening checkpoint + verify", replay, 15)
    print(f"{(len(r.events) - len(r.seek(0).events)) * 1000 / ms:.0f} events/s")
    with TemporaryDirectory() as folder:
        path = Path(folder)
        db = Library(path)
        key = db.save(r)
        print(
            f"{len(r.points)} checkpoints · {sum(len(p.data) for p in r.points.values())} compressed bytes plus {sum(len(x) for x in {words for p in r.points.values() for _, words in p.streams})} shared RNG bytes · {(path / (key + '.json')).stat().st_size} bytes on disk · {len(export(r))} exported bytes"
        )
        measure("Cold load + validate", lambda _: Library(path).get(key), 10)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (
        1048576 if sys.platform == "darwin" else 1024
    )
    print(f"Peak process RSS {rss:.1f} MiB")
