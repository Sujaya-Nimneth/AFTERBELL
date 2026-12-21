# AFTERBELL · Phase 4 · 2026-12-21

Stop here until the user explicitly approves Phase 5. Recommended reasoning
level **Extra High**. Read AFTERBELL_BUILD_PROMPT.md and this file in full.
Check the remote merge state and start on the existing testing-main branch.
The user's push and checked merge exception was for Phase 4 only.

## Run and reproduce

- At the repository root run `make setup`, then `make dev`. The frontend
  listens on http://127.0.0.1:3000 and the API on 127.0.0.1 port 8000.
  Ctrl+C stops both. Ten shares at / retains its independent $2,000 and
  ten shares. Reset, Run example and Cancel remainder give fills of 7
  and 3 and release B's remaining $404.
- Open http://127.0.0.1:3000/shock. Use Flash crash, seed 941, 32 agents,
  shock 660, quantity 400, threshold 700 bp, no extras or visitor orders.
  Choose New session, 20× and Play. Select the 09:41 candle and Trigger · t181.
  Four makers withdrew 73 bid shares. An 80-share IOC sold 64. Event 757
  delivered 16 to value-4 from institution-1 for $1,486.24 at $92.89.
  The fictional halt released 16 unfilled shares, allowed cancellations
  at 09:41:01 and reopened at 09:42:00. The low of $91.40 followed reopening.
  The [fixture](scenarios/flash-crash.json) gives 491 commands, 844 events,
  208 fills, 852 shares traded and $96.97 close. Normal session closed
  at $100.02 with 767 shares traded and no halt.

## Where to continue

[Market rules, API and accounting](docs/MARKET.md) · [Exchange](docs/MODEL.md)
· [Performance](docs/BENCHMARKS.md) · [Proof scope](docs/PROOFS.md)

In services/exchange, agents.py owns private seeded streams and decisions.
simulation.py sequences public news, funded orders, halt and reopening.
engine.py commits the triggering fill before releasing the remainder.
analytics.py marks portfolios at executions. live.py serializes commands
and integer ticks. apps/web/app/shock/feed.ts recovers WebSocket gaps via
HTTP. One market is shared in memory alongside Ten shares. Each owns its
kernel. Sessions stop at 780 seconds, 1,024 accepted commands or 4,096
receipts. Reproduction assumes the same runtime, inputs and command ticks.
The Phase 5 starting point after approval is Experiment A. Isolate the
pre-c3 fork from Ten shares and reject the faulty candidate before commit.
There is no persistent replay, branch editor or fault injection UI yet.

## Evidence

- Frozen setup, `make test` (170 Python tests and strict TypeScript),
  `make build`, Ruff and Prettier passed. With the app running, `make smoke`
  and `make market-smoke` passed in development and production Chrome,
  including gap recovery, trading, cancellation, the halt and control.
  The smokes reset shared state. Tests compared 1× and 20× events and
  ledgers with a tick-600 order, pause and step using a controlled clock.
  All 68 preset runs conserved $1,700,000 and 12,800 shares and reconciled
  P&L and inventory limits. No failing seed was found.
- `make benchmark` on the 16 GiB M2 measured 4,319 commands/s with 32
  agents and 3,379 at the 63-agent cap plus one visitor. Peak process
  RSS was at most 34.2 MiB. This excludes the API, rendering and Rattle.
- On macOS arm64, `make antt` passed 20 declarations with zero holes
  and caught the requested-quantity mutation. `make portable-kernel`
  reproduced the Linux differential results under rustc. It supplies
  conventional tests only. Mac Rattle preflight and verification exit 2
  as expected. The Mac uses Python and can display the archived reports.
- Linux x86-64 AVX2 Colab passed preflight, 170 tests, a clean Rattle build
  (640.269 s), exact rejection of the bad buyer credit (102.400 s) and
  differential checks (7.300 s). Python and the executable agreed on
  12,800 commands across ten seeds, 256 boundary groups, 12 malformed
  frames and the full shock. Reference, Compare and Rattle passed the
  780-step HTTP comparison and Ten shares retries. The production proof
  dialog was checked again after archiving. The VM was released.
- [Pinned Linux setup](verification/rattle/README.md) then
  `make rattle-preflight && make rattle-verify && make rattle-smoke`.
  On Colab, missing ensurepip required installing pinned uv into a temporary
  directory with pip. The manual GitHub workflow needs a trusted runner.
  Keep the two reviewed JSON reports under docs/evidence. Recheck them
  when inputs change. The ignored .tools/phase3/hbr-compiler-3237c14
  matches the recorded compiler hash. Logs and binaries stay private.
  Only P1–P4 are proved under the documented assumptions. The simulator,
  book orchestration and delivery have conventional regression coverage.
