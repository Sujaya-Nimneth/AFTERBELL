# AFTERBELL · Phase 6 · 2026-12-22

Phase 6 implemented. Stop here until the user explicitly approves Phase 7.
The checked push and merge authorization covers Phase 6 only. Preserve
testing-main. The local master brief remains intentionally ignored by Git.

## Run and inspect

- Run `make setup`, then `make dev` at the root. Open http://127.0.0.1:3000/
  for the terminal. FastAPI listens on 127.0.0.1 port 8000. Ctrl+C stops both.
- The first screen loads a Python reference recording of seed 941 at
  09:40:59 without changing the shared market. Choose **Guided demo**,
  **First halt**, then **View ledger**. Trade t181 at #757 transfers 16
  shares at $92.89 for $1,486.24. Book #759 is the complete command,
  including the release. **Reopen** jumps to 09:42. See [the guide](docs/REPLAY.md).
- Candles use real simulated fills. The heatmap shows distinct observed
  prices on equally spaced rows. Replay samples five-second books and the
  cursor. Live samples start on connection and may have gaps. Inspecting
  live history captures a reference recording. The original clock can
  continue. Fork orders enter at complete ticks. Existing one-intervention
  and 128-added-command limits still apply.
- **Go live** opens the shared market. The menu links to /shock for scenario
  editing, /ten for Ten shares and engine settings, and /replay for
  recordings and comparisons. **Break the Exchange** explains the isolated
  experiments before navigation. In /lab, step to c3 for B's 3 vs 7 credit
  and 10 vs 14 shares. In /replay compare without halt for the #753
  divergence and 852 vs 857 volume. This is a fictional model.

## Evidence

- Frozen setup and the original Phase 5 suite passed before implementation.
  Final `make test` passed twice, 210 Python tests plus strict TypeScript.
  `make build`, Ruff checks and formatting, Prettier and Git whitespace
  passed. Initial Ruff findings were fixed. An injected faulty response
  intermittently failed at transport before the expected field assertion.
  Added a readiness byte to the test fixture only. The unchanged 500 ms
  deadline and all 28 adapter tests passed five consecutive runs.
- In an idle session run `make smoke market-smoke replay-smoke terminal-smoke`.
  These reset markets. All four suites passed in development and production
  Chrome. The terminal suite checks reduced motion, keyboard and chart
  selection, both ledger postings, replay, forks, live orders, validation,
  empty book, socket loss and recovery, and both experiments. Reviewed
  1440×900, 1280×800 and 390×844 renders. Fixed the mobile filter overlap
  and added an assertion. Local PNGs are in ignored test-results/terminal-*.png.
- `make benchmark` and `make replay-benchmark` passed on the 16 GiB M2.
  Median seek and inspection 14.09 ms, fork through close 68.34 ms on
  the existing 780-second fixture. These are engine measurements.
- `make antt` initially stopped on untracked Finder metadata. Preserved
  those files in ignored .tools/finder-backup-phase6 and verified the pinned
  checkout was clean. All 20 declarations passed with zero holes and the
  mutation was detected. `make portable-kernel` matched the full archived
  differential result including 12,800 commands and 844 shock events.
  Rust tests are conventional evidence.
- On this arm64 Mac `make rattle-preflight` and `make rattle-verify` exit 2.
  No fresh Linux proofs or Rattle-backed smoke run. The [archived Linux
  report](docs/evidence/rattle.json) matches unchanged digest 163c682e9f9a.
  Only bounded P1–P4 are covered. The simulation, replay and UI remain
  outside the proof. On a compatible trusted host follow the [pinned
  instructions](verification/rattle/README.md) and run
  `make rattle-preflight && make rattle-verify && make rattle-smoke`.

After explicit approval only, read AFTERBELL_BUILD_PROMPT.md and this file
in full, verify the Phase 6 merge and start Phase 7 with the clean-install
audit from the master brief.
