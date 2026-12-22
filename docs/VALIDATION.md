# Phase 7 engineering and validation report

**Decision for the release candidate.** The local demo and the four bounded
kernel decisions have separate passing evidence. Remote merge eligibility
depends on the actual pull request checks and branch protections. This
report does not claim a public release or a production exchange.

## Audit trail

The audit started from `8ce02f8` on testing-main, synchronized with main.
Review included the tracked source, tests, contracts, fixtures, proof inputs,
archives, dependency locks, launch and CI configuration, plus the local
master specification and handoff. The clean baseline passed 210 Python
tests, TypeScript, production build and all four browser suites. Targeted
failure injection and measurement exposed issues outside that coverage.

| Phase and gateway | Evidence reviewed or executed |
| --- | --- |
| 1 · Ten shares | [Fixture](../contracts/ten-shares.json), [golden tests](../services/exchange/test_exchange.py) and [browser](../tests/smoke.mjs). Fills of 7 and 3 at $100. B retains four open with $404 held. Cancellation returns $404. Reload preserves $2,000 and ten shares |
| 2 · Matching and atomicity | [Matching](../services/exchange/test_matching.py), [API](../services/exchange/test_api.py) and [oracle](../services/exchange/test_differential.py). The eight-share sweep executes five at 9,980 then three at 9,990, costs 79,870 cents and refunds 130. Both sides, FIFO, partial fills, self-crosses, conflicting IDs, bounds, holds and interruptions covered |
| 3 · Verified decisions | [Proof matrix](PROOFS.md), [Linux execution](evidence/linux.log), [model](evidence/model.json) and [Rattle](evidence/rattle.json). Successful positive program, concrete mutation counterexample, actual subprocess trades, compare mode and exact retries |
| 4 · Market | [Crash](../scenarios/flash-crash.json), [simulation](../services/exchange/test_simulation.py), [live](../services/exchange/test_live.py), [breaker](../services/exchange/test_breaker.py) and [strategy](../services/exchange/test_agents.py) tests. 1× and 20× agree, $93.01 remains open and $93.00 triggers the rule. t181 halts, cancellations continue, matching resumes at tick 720. Normal control closes at $100.02 with 767 shares traded |
| 5 · Replay and faults | [Checkpoints](../services/exchange/test_checkpoint.py), [replay](../services/exchange/test_replay.py), [storage](../services/exchange/test_archive.py), [lab](../services/exchange/test_lab.py) and [browser](../tests/replay.mjs). No-change branches match, interventions preserve original prefixes, imports regenerate state, repeated isolated faults leave both writers healthy |
| 6 · Terminal | [Browser](../tests/terminal.mjs) checks synchronized trade, order and account selection, both postings, accessible chart choices, reduced motion, keys, live and branch trading, reconnect, empty book, mobile panels and experiments. Captures at 1440×900, 1280×800, 1470×956 and 390×844 |
| 7 · Packaging | [Performance](BENCHMARKS.md), [reproduction](REPRODUCE.md), [portable checks](../.github/workflows/portable.yml), [trusted manual job](../.github/workflows/rattle.yml), clean checkout and the release notes |

## Findings and fixes

| Observed problem | Correction and regression |
| --- | --- |
| A post-match analytics exception could leave a changed book or partial events | Staged accounting, indexed posting pairs and rollback at the writer boundary. Injected failure after an actual fill recovers the exact prior state |
| A session replacement could redirect rewind to another market | Check the terminal's session ID under the capture lock. The stale request fails and publishes no recording |
| Changed cached files, oversized inflation, interrupted writes and unbounded local archive growth | Recheck file metadata, cap decompression, reject linked or damaged targets, fsync and publish with no replacement. Test interruption, retry and library capacity |
| Permissive local requests and weak mutation classification | Enforce browser origin, host and streamed size limits. Require a failed buyer-credit goal with an explicit witness and original positive result. Tests reject generic failures, timeouts and stale evidence |
| Repeated socket polling and unnecessary chart and table work | Coalesce wake-ups per listener, memoize the plot, page rows after filtering and reuse currency formatting. Test two readers and disconnect cleanup. Restore the session after a malformed frame or gap |
| Static latest-minute selection, ambiguous strategy labels and poor recovery hints | Follow the current minute, name active strategies, reject malformed prices locally, mark the freeze time and test retry after busy workers |

## Actual tests and environments

- **Mac.** Apple M2, 16 GiB, macOS 27.3, Python 3.13.5, Node 24.13.1,
  pnpm 10.34.10, Chrome 159.0.8154.113. A disposable local Git clone at
  `ea3d8dd` installed both frozen lockfiles. Lint, 222 pytest cases
  (0 failed, 19.14 s), strict TypeScript, portable Rust and Next production
  build succeeded without tracked modifications. All four suites passed
  on the production pair. Ten shares and terminal suites also passed with
  the development launcher. Subsequent test additions cover failure
  notifications, external requests and recovery. The same 222 Python tests
  passed in the working checkout after the stress runner was added.
- **Conventional verification.** A sorted oracle checks 10 seeds × 10 books ×
  128 commands, plus a shrinking Hypothesis state machine configured for
  100 examples of up to 50 steps. The portable Rust comparison matched the
  complete Linux result. The Rust compiler warned about the unused requested
  parameter, which exists for the settlement contract and negative control.
- **Market stress.** `make stress` exercised seeds 0–15 and 941 in each of
  four presets. All 68 sessions reached tick 780 with reconciled books,
  account equity and inventory, totaling 34,573 accepted commands. Halt
  counts were 0 normal, 1 withdrawal, 17 institutional and 17 crash.
  Four separate seed tests rebuild cash, shares, OHLC, volume and marked
  P&L from fills. The lab test interleaves 18 fault runs and live steps,
  then compares the snapshot with an uninterrupted reference.
- **Linux.** [Expanded suite](evidence/linux-regression.log) passed 222 cases,
  zero failures in 22.94 s. The original proof export passed 213 in 21.59 s.
  These are successive runs, not additive counts. See the [source transfer
  record](REPRODUCE.md). Colab used the existing CPU allowance. The
  compiler was reused, output and executable were hashed locally, and the
  idle runtime was disconnected. The manual self-hosted CI workflow is
  distinct from this observed Colab run.
- **Visual QA.** Checked production screenshots and the running terminal,
  heatmap and proof dialog. Tested loading, a busy-worker response, keyboard
  navigation, reconnect, malformed transport, narrow layouts, scrollable
  audit pages, price validation and rapid seeks. The browser regression
  injects transport faults only in its own tab. The portfolio capture uses
  genuine server responses throughout. A first capture stopped at an
  ambiguous link. The corrected selector produced 59.96 seconds of 1440×900
  VP9 video at 25 fps. The video stays outside Git.
- **Performance.** [Before and after](BENCHMARKS.md) includes a 30-minute
  test recording, separate batch workloads, process RSS and CPU time,
  server and tab startup, rendering and replay. Capture and startup did
  not improve consistently. One fork p95 outlier remains unexplained.

## Security and release limits

The assessed application is a trusted, local, single-user simulator. Browser
origins are restricted to loopback on ports 3000 and 8000. The API also
accepts the test host for its in-process client. Requests without browser
Origin headers can originate from local programs. Ordinary POST bodies are
limited to 256 KiB. Import uses 6 MiB. The library uses 32 MiB files and
a 512 MiB total. Do not expose the service or give untrusted processes
write access to the project, data or toolchain. The proof runner uses fixed
argument lists and a private build root. Public dependencies are fetched
during installation and verification. The browser suite checks the terminal
journey for off-host HTTP and WebSocket destinations.

On 22 December 2026 pnpm audit and pip-audit against the frozen Python
export returned no known vulnerabilities. A redacted Gitleaks 8.28.0
history scan reported no findings. Scanners cannot rule out every secret
or vulnerability. No user account, production hardening, sandbox for a
malicious local compiler, independent formal audit, extended endurance
test or full accessibility certification is provided. Coverage is strongest
in Chrome. The formal guarantee excludes the whole book, scheduling, Python
runtime, storage, user interface and end-to-end delivery.

## Follow-up research

1. Record fork latency over a larger sample and correlate slow requests
   with allocation and garbage collection before changing the data model.
2. Extend pairwise priority to a verified bounded best-order scan. Prove
   how checked results compose with reservation updates and command identity.
3. Study distributions across multiple seeds with explicit assumptions
   about available liquidity. One trajectory cannot establish real policy.
4. A future PARALLAX experiment could import a versioned, read-only offline
   plan after inspecting a real export. Validate employer identity, units
   and timing. Compare an editable expectations shock against a no-event
   control. No adapter is included in v1.
