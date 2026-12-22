# AFTERBELL · Phase 5 · 2026-12-22

Phase 5 implemented and validated locally. Stop until the user explicitly
approves Phase 6. Recommended Astra **High**, then **Medium** for polish.
Read AFTERBELL_BUILD_PROMPT.md and this file in full. The master brief is
local and intentionally ignored by Git. Check the Phase 5 PR and remote
branches before continuing. The user's checked push and merge exception
is for Phase 5 only. Keep testing-main.

## Run and demonstrate

- From the repository root run `make setup`, then `make dev`. Open
  http://127.0.0.1:3000. FastAPI listens on 127.0.0.1 port 8000. Ctrl+C
  stops both. Ten shares at / and the live market at /shock are independent.
- At http://127.0.0.1:3000/lab choose **Step** from c2 or **Jump to
  first divergence**. Both sides fill 7 then 3 at $100. B receives 3
  versus 7 on t2. Total shares are 10 versus 14, both cash totals $2,000.
  b1 holds $404 for four remaining shares. Inspect **Why did this fail?**
  and expand the mutation evidence. Correct c4 releases $404. The rejected
  candidate stays frozen. Five other named faults are available.
- At http://127.0.0.1:3000/replay start at tick 659, use **Shock** and
  **Next event**, then **Trigger · t181** and **Reopen**. The 32-agent
  seed 941 market withdraws 73 bid shares. At 09:41 the 80-share program
  slice sells 64. Event 757 trades 16 at $92.89. The 7% halt lasts 60
  seconds and releases 16 shares. **Compare without halt** forks at
  09:40:59. The first differing receipt is #753, bot444. With and without
  the halt the lows are both $91.40, closes $96.97 and $97.81, volumes
  852 and 857, trade counts 208 and 215. One fictional run has no policy
  implication. See [the full guide](docs/REPLAY.md) for orders, intervention
  timing, accounting, API and storage limits.

## Architecture

dev.py starts desktop:app, which composes the existing api:app with lab.py
and timeline.py. The verified engine, Rattle sources, simulation, assumptions
and evidence inputs are unchanged. replay.py reuses Session, restores complete
ticks and regenerates private decisions with scheduled visitor commands.
The event inspector shows atomic command results, even within a sweep.
checkpoint.py stores versioned, hashed state with shared MT19937 words.
archive.py writes immutable local .afterbell/v1 files. Imports re-execute
bounded JSON journals and verify canonical hashes before saving. The four-run
cache and recent list of 40 do not remove older files. The UI is in
apps/web/app/lab and replay. Replay supports Python reference sessions,
one intervention per alternative and up to 128 additional visitor commands.
Live capture continues to the 780-second close assuming no new visitor input.

## Evidence and checks

- Frozen setup, `make test` (209 Python tests and strict TypeScript),
  `make build`, Ruff, Prettier and Git whitespace checks passed. With the
  app running in an idle session, `make smoke`, `make market-smoke` and
  `make replay-smoke` passed in development and production Chrome. The
  first two reset live markets. The third writes ignored test-results PNGs.
  Initial label and icon checks were fixed and rerun.
- A separate sweep matched all 781 state hashes and snapshots, then
  inspected 844 event boundaries. Default final SHA-256
  `f8493ea9913eb6acb96aeea3dd1e79876c5cc51f796d2616c0ff667d1f212b2b`.
  A three-cent visitor bid in the no-halt regression actually fills at
  tick 660. The later cancellation correctly returns CLOSED_ORDER.
- `make benchmark` and `make replay-benchmark` passed on the 16 GiB M2.
  Median seek and inspection 13.02 ms, fork through close 65.54 ms,
  6,811 events/s, 43.7 MiB peak benchmark RSS. [Measurements](docs/BENCHMARKS.md).
- `make antt` passed 20 declarations with zero holes and detected the
  requested-credit mutation. `make portable-kernel` matched the complete
  archived Linux differential result, including 12,800 commands and the
  844-event shock. Rust is conventional evidence. Mac `make rattle-preflight`
  and `make rattle-verify` exit 2 as expected on arm64. No fresh Linux run.
  The reviewed [report](docs/evidence/rattle.json) matches the unchanged
  input digest 163c682e9f9a. Retained compiler and binary hashes, the named
  counterexample and three-mode HTTP log were checked. Only bounded P1–P4
  are covered. Replay and Python ledger application are outside that proof.
  If inputs change, use the [pinned Linux setup](verification/rattle/README.md)
  and `make rattle-preflight && make rattle-verify && make rattle-smoke`.
  The previous Colab runtime was released. Keep private caches out of Git.

After approval only, start Phase 6 by checking the Phase 5 gate, then
integrate the market-first terminal and forensic replay at the specified
desktop and mobile widths. Preserve the independent Python and Linux claims.
