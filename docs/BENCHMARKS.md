# Release measurements · 22 December 2026

On the **16 GiB Apple M2**, the 32-agent simulation went from 4,271 to
5,624 commands/s (+31.7%). Six seconds of 1× replay yielded 60.1 browser
animation callbacks/s. All 61 seeks in the extended recording finished in
under 500 ms. [Measured samples](evidence/benchmarks.json) include the slower
results and full hashes. These are local observations, with no service guarantee.

## Reproduce on macOS

The Mac ran macOS 27.3 arm64, CPython 3.13.5, Node 24.13.1, Next 16.5.3
and headless Chrome 159.0.8154.113. Use `make setup`, then run the following
sequentially with other workloads idle.

```sh
make benchmark replay-benchmark release-benchmark
make build
make start
# In a second terminal, with the local market idle
make render-benchmark
```

The baseline is the clean `8ce02f8` application with the measurement scripts
from `914c8ae`. The optimized backend was measured at `b365f52`, with the
terminal changes in `a4a014f`. Run each version in its own checkout.
For the earlier revision copy the two scripts into the same paths and invoke
`services/exchange/.venv/bin/python services/exchange/benchmark_release.py`
with no argument, then once per size, and `node tests/render.mjs`.
The initial microbenchmark used a wrong time conversion. The corrected run
uses microseconds and a factor of 1,000,000 on both sides.

## Exchange and simulation without rendering

[Microbenchmark](../services/exchange/benchmark_release.py) times 5,000
independent seven-share bids crossing a ten-share ask in an immutable
two-account book. The transition includes checks and instrumentation.
Matching here measures candidate selection alone. Settlement includes
ledger application. Nested timings are not additive.

| Operation | Before | After |
| --- | ---: | ---: |
| One-fill orders/s | 26,811 | 32,055 |
| Transition µs p50 / p95 | 36.167 / 39.250 | 30.708 / 32.584 |
| Candidate µs p50 / p95 | 0.125 / 0.167 | 0.125 / 0.167 |
| Settlement µs p50 / p95 | 21.417 / 22.750 | 18.542 / 19.208 |

[Simulation benchmark](../services/exchange/benchmark.py) runs seven complete
seed 941 sessions per population in fresh processes per size. Median rates
include construction, random decisions, matching, full reconciliation,
analytics and event publication. Submit times pool all seven runs and
exclude strategy computation. Times use perf_counter_ns and RSS uses
getrusage. The reference implementation needs no HTTP, browser or Rattle.

| Agents | Commands / fills | Before → after cmd/s | Before p50 / p95 µs | After p50 / p95 µs | Peak MiB before → after |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | 548 / 241 | 4,581 → 6,390 | 210 / 360 | 147 / 249 | 34.1 → 33.8 |
| 16 | 575 / 274 | 4,056 → 5,643 | 235 / 413 | 166 / 281 | 34.2 → 34.1 |
| 32 | 491 / 208 | 4,271 → 5,624 | 221 / 364 | 164 / 268 | 33.8 → 33.9 |
| 48 | 504 / 216 | 3,883 → 4,958 | 245 / 393 | 191 / 301 | 34.1 → 34.0 |
| 63 | 511 / 229 | 3,515 → 4,393 | 273 / 421 | 215 / 332 | 34.0 → 33.8 |

cProfile on `benchmark.py 32` attributed 1.646 of 2.202 s to reconciliation,
then 0.866 of 1.420 s. We retained the scan of all fills and orders. Quantities
are positive and Python sums cannot wrap, so the same upper bounds can be
checked once per aggregate. Reusing trade IDs, indexing only new postings,
avoiding deep copies of scalar deltas and creating error details on failure
also cut work. Later commands still cost more as history grows.

### Population stress

One visitor leaves **63 autonomous accounts per book**. All single-book
samples completed 780 ticks. The larger tests run separate 50-agent books,
retained concurrently and stepped sequentially in one process. They share
neither orders nor liquidity. Each run checks closing totals. Scheduling is
fixed per book. These rates cannot predict a single 10,000-agent exchange.

| Agents / books | Commands | Wall s before → after | Aggregate cmd/s before → after | Peak MiB before → after |
| ---: | ---: | ---: | ---: | ---: |
| 32 / 1 | 491 | 0.118 → 0.089 | 4,144 → 5,501 | 40.1 → 40.1 |
| 63 / 1 | 511 | 0.148 → 0.117 | 3,445 → 4,386 | 40.2 → 40.1 |
| 100 / 2 | 1,008 | 0.275 → 0.210 | 3,671 → 4,797 | 41.9 → 41.8 |
| 1,000 / 20 | 10,080 | 2.785 → 2.132 | 3,620 → 4,729 | 71.5 → 72.6 |
| 10,000 / 200 | 100,800 | 31.446 → 25.975 | 3,206 → 3,881 | 376.1 → 375.0 |

Process CPU time divided by wall time was 99.7–100.0% of one core.
The largest batch advanced 30 common simulated ticks per elapsed second.
Long-running multi-user service capacity and memory over days remain unmeasured.

## Checkpoints and replay

[Replay benchmark](../services/exchange/benchmark_replay.py) uses the default
32 agents, 780 simulated seconds and seed 941. Times below are median / nearest
rank p95, in ms. Seek ticks use 137 × index modulo 781.

| Operation | Samples | Before | After |
| --- | ---: | ---: | ---: |
| Capture at 660 | 30 | 5.01 / 5.20 | 5.03 / 5.16 |
| Restore at 660 | 30 | 9.05 / 9.62 | 8.95 / 9.16 |
| Seek and inspect | 60 | 12.50 / 22.58 | 12.03 / 21.25 |
| Disable halt at 659 and simulate to close | 15 | 65.34 / 65.71 | 56.52 / 166.08 |
| Replay from opening checkpoint and verify hash | 15 | 129.36 / 131.24 | 96.09 / 117.10 |
| Cold application cache load with validation | 10 | 19.94 / 49.68 | 19.96 / 20.50 |
| Extended recording seek | 61 | 21.147 / 40.124 | 18.734 / 33.386 |

The slow fork sample counts. With 15 runs p95 is the maximum. Three repeats
gave 56.04, 55.56 and 67.61 ms. Its cause is unresolved. The 830 events after
opening replayed at 6,416 → 8,638 events/s. Peak RSS was 45.0 → 44.3 MiB.
Storage was unchanged at 14 checkpoints, 80,115 compressed bytes plus 106,496
shared RNG bytes, 677,849 bytes on disk and 457,147 exported bytes.

The benchmark-only **30-minute** recording sets the two horizon constants to
1,800 inside the process and uses 80-second refresh intervals for four
makers to stay within the unchanged command limit. Both recordings had
837 commands, 1,534 events and the same closing state hash. The slowest
seek was 54.34 → 41.02 ms. The interactive session remains 13 minutes.

## Browser and loopback

[Browser instrument](../tests/render.mjs) uses a fresh 1440×900 production
tab, same seed and agent mix. It measures navigation to a connected graph
with the server already started, then a 60-step pointer sweep per chart.
CDP TaskDuration includes all main-thread work during the sweep. It
does not isolate GPU time. The sweep took about one second in both builds.

| Measure | Before | After |
| --- | ---: | ---: |
| Navigation to usable graph | 878 ms | 890 ms |
| Next production process ready | 83 ms | 85 ms |
| Candle sweep, 267 graph nodes | 241 ms | 212 ms |
| Heatmap sweep, 1,948 graph nodes | 327 ms | 232 ms |
| Six seconds of 1× replay | 60.11 fps | 60.09 fps |
| Frame interval p95 | 16.7 ms | 16.8 ms |
| Estimated missed intervals | 0 | 0 |
| JS heap sample after replay | 14.33 MiB | 8.38 MiB |
| Control to WebSocket p50 / p95 | 101.9 / 103.6 ms | 1.7 / 3.0 ms |

The browser counted 361 requestAnimationFrame callbacks per run. Misses are
rounded multiples of the median interval minus one, floored at zero. Physical
display presentation was not measured. HTTP step dispatch to receipt of the
matching WebSocket tick used 20 sequential samples through Next. Change
notifications replaced 100 ms polling. The terminal reuses its SVG layer on
hover, formats only 64 audit rows at a time and computes depth when needed.
Heap snapshots depend on GC. One startup sample cannot establish a speedup.

## Separate Linux results

[Colab CPU log](evidence/linux.log) records Linux x86-64, eight CPUs, 50.99 GiB,
CPython 3.13.18. The Python reference achieved 3,352 commands/s at 32 agents,
275 / 451 µs submit, 30.9 MiB peak. Seek was 19.44 / 34.97 ms and replay
5,012 events/s. The actual Rattle subprocess ran separately for differential
and integration tests. These throughput figures do not measure that subprocess.
