# AFTERBELL · Phase 7 release candidate · 2026-12-22

Local audit, implementation, evidence and portfolio preparation are in place.
The M2 demo and the Linux kernel gates passed independently. The authoritative
merge status and hosted check results are on the testing-main → main pull
request. Verify that record before declaring the workflow complete. Keep
testing-main. No release, deployment, license or PARALLAX integration was
authorized. The local master brief is intentionally ignored by Git.

## Work from here

- Read [the audit](docs/VALIDATION.md), [release notes](docs/RELEASE.md),
  [architecture](docs/ARCHITECTURE.md) and [reproduction](docs/REPRODUCE.md).
  Start with `git status -sb`, fetch and inspect both branch tips. Keep
  credentials, recording data, compiler binaries and caches out of Git.
- Mac with Python 3.13 and Node 24, from root, run `make setup`, then
  `make dev` or `make build && make start`. Open http://127.0.0.1:3000.
  The backend uses port 8000. Stop the process pair with Ctrl+C.
- Checks are `make lint test stress build`, optional `make portable-kernel`
  with Rust, and `make browser-test` from another terminal against an idle
  pair. Suites replace shared test markets. Run `node tests/demo.mjs` with
  the Playwright encoder installed. [README](README.md) has the timed script.
- Baseline `8ce02f8` passed 210 tests. Release checkout passed 222 tests,
  strict TypeScript, formatting, production build, all four Chrome suites
  and 68 complete market sessions. Tested 1440×900, 1280×800, 1470×956 and
  390×844. The video is local at `test-results/afterbell-demo.webm`.
  Dependency audits and redacted history scan found no issues.
- A fill analytics interruption used to leave partial state. Rollback now
  covers ledger, analytics, events, receipts and breaker state. Stream
  notifications replace polling. Captures check the live identity. The
  512 MiB archive cap, atomic publication, file checks and decompression
  limits protect normal local use. See [replay and lab](docs/REPLAY.md).
- [Measurements](docs/BENCHMARKS.md) on the M2 with 16 GiB gave 4,271 →
  5,624 commands/s at 32 agents, 60.1 fps and 33.39 ms p95 seek for the
  benchmark-only 30-minute recording. A fork p95 outlier needs a larger
  sample. 63 agents plus visitor is the single-book ceiling. The larger
  populations used independent markets.
- AnTT passed 20 declarations with zero holes. The mutation failed as
  intended. Apple Silicon cannot run the Linux Rattle verifier. Colab
  verified `e05b6a8` with the existing trusted compiler and repeated Linux
  tests on `b365f52` at the same digest. Positive build, buyer-credit
  counterexample, 12,800 differential commands and three-mode HTTP smoke
  passed. Linux regression passed 222 tests. Reports and logs are in
  [docs/evidence](docs/evidence). The High RAM runtime was disconnected.
  Private backup and compiler remain under ignored .tools/phase7/linux and
  .tools/phase3 on the original Mac. Never assume another host has them.
- [Proof boundaries](docs/PROOFS.md) apply to P1–P4 only. Any changed
  verification input requires a fresh report. Use the pinned toolchain
  and recompute both digests. An unverified, stale or failed report cannot
  enable the kernel. The manual trusted runner is separate from portable CI.

No unresolved positive kernel obligation was observed. The main remaining
engineering questions are fork tail latency, longer single-book sessions and
extending the pairwise proof to book selection. Stop at this phase unless
the owner explicitly approves new work.
