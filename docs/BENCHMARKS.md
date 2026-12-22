# Phase 4 market benchmark · 2026-12-21

Run `make setup` and `make benchmark` from the project root. These results
come from the Apple M2, 16 GiB, macOS arm64, CPython 3.13.5, Python reference
kernel. The [benchmark](../services/exchange/benchmark.py) starts one fresh
process per population. Each process runs seven complete seed 941 Flash
crash sessions without waiting for playback or rendering.

| Agents | Commands | Fills | Commands/s | Submit p50 | Submit p95 | Peak RSS |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 8 | 548 | 241 | 4,564 | 209 µs | 360 µs | 34.1 MiB |
| 16 | 575 | 274 | 4,067 | 235 µs | 406 µs | 34.2 MiB |
| 32 | 491 | 208 | 4,319 | 219 µs | 362 µs | 33.7 MiB |
| 48 | 504 | 216 | 3,906 | 245 µs | 391 µs | 34.2 MiB |
| 63 | 511 | 229 | 3,379 | 289 µs | 483 µs | 34.2 MiB |

Commands and fills are per session. Throughput is the median of the seven
accepted-command counts divided by each session's elapsed time. The timer
includes scenario construction, opening quotes, strategy execution, the
exchange transition, full reconciliation, event recording and incremental
analytics. Submit latency pools all seven runs of `Session.submit` and
excludes the preceding agent decision. RSS is the process high-water mark
reported by getrusage, including Python, imports and the timing samples.
The benchmark excludes the API, snapshot serialization, WebSocket,
browser and Linux proof subprocess.

The default 32 agents plus a visitor use 33 accounts. The exchange accepts
at most 64 accounts, so 63 agents is the maximum tested and supported.
The benchmark scales each role proportionally with a minimum of one and
assigns the balance to noise traders. Decision slots remain fixed. Changes
in mix and liquidity change the workload, including whether the halt fires.
The table measures these particular sessions. It cannot establish throughput
for a proportional increase in order arrivals.

Profiling the original default run showed reconciliation consuming 0.244 s
of a 0.303 s profiled run after opening. Deferring construction of diagnostic
field names until a check fails retained all checks. In successive unprofiled
runs the default median changed from 3,735 to 4,342 commands/s. The table
reports a separate final measurement. Full-history reconciliation still
makes later commands more expensive. Sessions stop at 1,024 accepted commands
or 4,096 distinct receipts even if simulated time remains.

## Phase 5 replay · 2026-12-22

Run `make replay-benchmark`. These are Python reference results on the
16 GiB Apple M2 with CPython 3.13.5, seed 941, 32 agents, 780 seconds,
14 checkpoints and no visitor commands. The benchmark uses perf_counter_ns
and nearest-rank p95, without HTTP, rendering, playback delays or Rattle.

| Operation | Samples | Median | p95 |
| --- | ---: | ---: | ---: |
| Create checkpoint at 660 | 30 | 5.01 ms | 5.26 ms |
| Restore at 660 | 30 | 9.17 ms | 9.50 ms |
| Seek and inspect across the session | 60 | 13.02 ms | 24.26 ms |
| Fork at 659, disable halt and simulate to close | 15 | 65.54 ms | 66.05 ms |
| Replay from opening checkpoint and check final digest | 15 | 121.86 ms | 122.60 ms |
| Load file without a cached session and validate close | 10 | 19.28 ms | 19.65 ms |

The 830 events after the opening checkpoint replayed at 6,811 events/s.
Seek samples use tick (137 × sample index) modulo 781. A cold application
cache can still benefit from the OS file cache. Process high-water RSS via
getrusage was 43.7 MiB. Compressed state occupied 80,115 bytes plus 106,496
bytes of shared generator words. The local file used 677,849 bytes and the
JSON export used 457,147 bytes. Repeated generator blocks had dominated
the first implementation at 2,126,539 bytes per local file, 71.3 MiB peak
process RSS and 6.97 ms median creation. Pooling immutable blocks cut file
size by 68% while preserving the canonical state digest.

The separate `make benchmark` rerun measured 4,259 commands/s for 32
agents and 3,528 for 63. Its peak RSS was at most 34.0 MiB. These results
cover the finite Phase 4 session. They do not measure a 30-minute run.
