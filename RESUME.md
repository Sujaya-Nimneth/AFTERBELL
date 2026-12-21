# AFTERBELL · Phase 4 paused by user · 2026-12-21

Resume Phase 4 only on testing-main. Read AFTERBELL_BUILD_PROMPT.md and
this file fully. The user explicitly authorized push, PR to main, checked
merge and sync, keeping testing-main. No push or PR yet. Do not merge
with failed or blocked required validation. No Phase 5 without approval.

Local commits through 2608938 implement the market. See docs/MARKET.md.
Frozen setup, 170 pytest tests, strict TS, production build, Ruff, Prettier,
both Chrome dev smokes including injected gap recovery, AnTT positive and
negative, and portable Rust comparison passed. Final empty-state CSS and
gap smoke added after build. Rerun make test, make build, make dev and in
another shell make smoke and make market-smoke. Both services stopped.
Seed 941, Flash crash, default mix, 20× on /shock gives t181 at $92.89
at 09:41 and reopening at 09:42. 844 events, 208 fills, 852 shares.
Normal session has no halt. 1× and 20× match in virtual clock tests.
M2 benchmark in .tools/p4bench.log, reproduce with make benchmark.

Outstanding Linux gate: Mac preflight and rattle-verify exit 2 as expected.
Archived Linux digest stale after integration changes. No proof inputs in
the kernel itself changed. User authorized signed-in Chrome Colab, no
compute purchases. Existing AFTERBELL preflight notebook has High RAM CPU.
New VM released on pause during environment preparation, before upload
or checks. Reconnect only when resuming. Private ignored .tools/phase4/
hbr-phase4.tgz contains phase4.tar.gz (Git archive) and pinned compiler.
Check source digest against verification.rattle.evidence.digest("rattle")
and compiler hash against Phase 3 report. Follow verification/rattle/README.md,
using the matching compiler backup on clean upstream. Run make rattle-preflight,
make rattle-verify, make rattle-smoke and Linux pytest. Save validated
report, release VM. Finish docs/MODEL.md, PROOFS.md, BENCHMARKS.md and
replace this interim handoff before final checks and Git workflow.

## Previous handoff (historical)

# AFTERBELL · Phase 3 · 2026-12-21

Only Phase 3 was requested. Wait for explicit approval before starting
Phase 4 (recommended reasoning level **High**). At the next session read
the local AFTERBELL_BUILD_PROMPT.md, this handoff and the relevant tests.
Keep the existing testing-main branch. Check the remote for merge status.

## Run and inspect

- From the root run `make setup`, `make test`, `make build`, then `make dev`.
  Open http://127.0.0.1:3000. One local API writer listens on 127.0.0.1 port
  8000. In another terminal `make smoke` resets the shared session and drives
  Chrome. Ctrl+C stops both services.
- Choose **Reset**, **Run example**, inspect fill two, then **Cancel remainder**.
  A and B each requested seven. They received seven and three at $100.00.
  B recovered $3.00 price improvement and released the remaining $404.00.
  Totals stayed at ten shares and $2,000.00.
- The header opens the mode and evidence dialog. The Mac runs Python by
  default and can inspect archived Linux evidence. Compare and Rattle
  require a current local Linux build. Reset before changing modes.
  A mismatch or subprocess failure freezes writes without fallback.
- See [exchange rules](docs/MODEL.md), [proof boundaries](docs/PROOFS.md)
  and [pinned setup](verification/rattle/README.md). After explicit Linux
  compiler setup run `make rattle-preflight && make rattle-verify && make rattle-smoke`.
  A private, non-executable compiler backup on this Mac is in
  `.tools/phase3/hbr-compiler-3237c14`. Check its SHA-256 against the Linux
  report before reuse on the identical clean upstream revision. Keep
  compiler binaries and caches out of Git.

## Evidence and limits

- [AnTT](docs/evidence/model.json) on macOS arm64 passed 20 declarations,
  zero holes, in 0.297 s. The faulty math copy was rejected in 0.290 s at
  `buyer_credit` and `c3`. Run `make antt` with the optional local checker.
- [Rattle](docs/evidence/rattle.json) used upstream
  `3237c1496bb7566637d2bacf51c67d8c984d4e56` on a temporary Linux x86-64
  Colab CPU runtime with AVX2, 8 CPUs, 50.99 GiB and Bazel 9.3.1.
  The bootstrap took 19,024 seconds. Stages 4 and 5 matched. The first build
  treated the model's `settle` name as a handwritten answer. Renaming it
  to `model_settle` fixed the conflict without weakening any contract.
  Clean verification passed in 629.084 s. The isolated mutation failed
  only `settle-returns-clause-buyer_credit` in 87.353 s, as required. The
  largest child RSS was 8.50 GiB, not a combined worker measurement.
  The diagnostic used 0 filled and 1 requested. The model and fault
  injection tests also demonstrate the valid 3-of-7 case.
- The verified executable and Python matched on 12,800 commands across
  ten seeds, 256 boundary groups and 12 invalid frames in 5.875 s. No
  failing seed. All three API modes produced identical snapshots with
  four retries per mode. The Linux modes used one child per session.
  A separate `make portable-kernel` run under rustc matched the trace.
- Frozen setup, 138 pytest tests on Mac and Linux, strict TypeScript,
  production build, Ruff, Prettier, actionlint and 1280×800 Chrome smoke
  in dev and production passed. Both Mac services stopped. Mac Rattle
  preflight and verification exited 2 as expected. GitHub Actions has
  no matching trusted runner. The manual workflow was linted only.
- The temporary Colab VM was released after saving the notebook and
  verifying both source digests, the compiler hash and the tested binary
  hash. Logs and binaries are private under ignored `.tools/phase3/`.
  Preserve the two small reports in `docs/evidence`. Rerun the applicable
  checks on input changes. A stale report cannot enable execution.

## Next session

P1–P4 cover minimum fill, five settlement deltas, funded conservation
and bounds, pairwise price-time priority and single-reservation release.
Repeat guarantees use the updated quantities. The complete book, identity,
delivery, parsing, retries and persistence are outside the formal claim.
No Phase 3 proof target remains open within this scope. Rattle remains
an unaudited research preview. With approval, start Phase 4 at the
market simulation section of the brief, preserving deterministic replay
and the existing injected kernel boundary.
