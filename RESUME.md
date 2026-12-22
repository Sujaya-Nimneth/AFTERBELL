# AFTERBELL · Phase 7 paused by request · 2026-12-22

Resume Phase 7 only. Read the local master brief, original Phase 7 request and
handoff below. The Phase 6 stop instruction below is historical. The user
authorized Phase 7 including PR and conditional merge, then paused for quota.
No push, PR, merge, deployment or release yet. Both branches started clean
at 8ce02f8 after fetch and fast-forward checks. Work on testing-main.

**Check Colab first.** User explicitly approved existing High RAM CPU allowance
and asked to leave it running while paused. No purchases. Chrome's AFTERBELL
Rattle preflight notebook ran the host and inventory cells on a new x86-64
AVX2 CPU backend with 8 CPUs, 50.99 GiB RAM and 225 GiB free. No prior tools
or source there. Phase 7 cell 2 started private setup in /content/p7 (upstream,
bin/bazel, uvpkg/bin/uv, setup.log) and files.upload of the local compiler
listed below. Last observed at 22%. Check for 'P7 compiler ready' and verify
setup before continuing. No Phase 7 source transfer or Linux verification
yet. Runtime may expire. Do not run the entire historical notebook. Transfer
the reviewed Git archive, check revision, archive SHA and evidence.digest,
run locked setup, preflight, proof, smoke and Linux tests. Retrieve evidence
and disconnect after completion if no unrelated work. Never count old output.
Changing engine, API or other digest inputs requires fresh Linux evidence.

**Baseline only.** Disposable clone /tmp/afterbell7.1BAm8Y/base, local servers
stopped. Saved logs in ignored .tools/phase7. M2 16 GiB, Python 3.13.5,
Node 24.13.1. Frozen make setup, test (210 passed and TypeScript), build,
all four production browser suites passed. pnpm audit and pip-audit reported
no known vulnerabilities. make benchmark 32 agents 4271 cmd/s, p50/p95
221/364 µs. Replay seek 12.50/22.58 ms. cProfile on benchmark.py 32 showed
1.646 s in reconcile out of 2.202 s. Keep full invariant coverage.
New benchmark_release.py and tests/render.mjs measured the unmodified base.
Use extra-base for the corrected microbenchmark (first release-base line had
a units error), remaining release-base lines for population. 100/1000/10000
are independent 50-agent markets, never one book. Extended 1800s recording
uses benchmark-only horizon and slower maker refresh. render-base recorded
60.1 rAF/s and 101.9 ms median step to socket. No optimizations yet.

Continue the audit and fixes. Review atomicity if analytics fails after book
assignment, mutation gate specificity, browser origin and request limits,
archive corruption/decompression and disk limits, terminal table windowing,
chart hover work and websocket polling. Complete all Phase 7 validation,
CI, portfolio captures, documentation, evidence, final handoff and Git gates.
No Phase 7 acceptance claim.

---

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
