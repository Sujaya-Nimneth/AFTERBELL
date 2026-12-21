# AFTERBELL · Phase 3 verification in progress · 2026-12-21

Stay on testing-main. Check the live [Colab notebook](https://colab.research.google.com/drive/1IBOnea0gXFPSG7Vy8qyD_cFbxYE_asue)
in Chrome first. Do not restart the runtime or rerun all cells. At 18:15
Colombo the original bootstrap (PID 4366) was in Stage 2 after 4 h 50 min.
The High RAM CPU VM has 8 x86-64 CPUs, AVX2 and 50.99 GiB. Use the existing
allowance only. No Drive mount or Git credentials needed.

In Colab's Terminal check these paths. The terminal can work even while
the notebook says it is resuming execution.

```sh
export B=/content/afterbell-tools P=/content/hbr1
export RATTLE_HOME=$B/rattle PATH=$B/bin:$HOME/.cargo/bin:$PATH BAZELISK_HOME=$B/bazelisk
umask 077
cd "$P"
grep ^Stage "$B/bootstrap.log"
tail -c 600 "$B/bootstrap.log"
tail -c 600 "$B/gate.log"
```

- PID 286646 waits for the compiler and stage 4/5 equality, then copies
  the compiler to /content/hbr-compiler-3237c14 and runs make rattle-preflight,
  make rattle-verify and make rattle-smoke. Preserve the compiler privately
  if possible. Transfer only reviewed JSON evidence to docs/evidence and
  confirm source digests. No Linux proof verdict yet. See [workflow](verification/rattle/README.md)
  and [claims](docs/PROOFS.md). Debug any diagnostic against upstream source.
- The VM has the checked verification subset at bca48cd plus the two updated
  smoke test files at 699d12e with matching SHA-256, frozen Python deps,
  pinned Bazel and upstream source. Bazel analysis passed with no actions.
  Both Linux and Mac ran 132 passing pytest tests. Mac setup, tsc, build,
  Ruff, Prettier, actionlint and portable-kernel passed. The [AnTT model](docs/evidence/model.json)
  passed with zero holes and rejected the mutant. Mac Rattle preflight
  and API smoke correctly report incompatible hardware. Zero self-hosted
  runners available. The workflow is manual only.
- Still required before merge: actual Linux proof and comparison results,
  final validation including Chrome smoke, docs and handoff update, push,
  PR and check review. Do not merge on missing or failed verification.
  Preserve testing-main and wait for explicit permission before Phase 4.

## Phase 2 baseline

The HBR simulation now supports GTC and IOC limits, protected market orders,
price-time priority, self-match prevention and atomic settlement. See the
[exchange rules and caps](docs/MODEL.md) and [kernel contract](docs/PROOFS.md).

### Reproduce from the project root

```sh
make setup
make test
make build
make dev
```

Open http://127.0.0.1:3000. The API listens on 127.0.0.1 port 8000. In a second
terminal run `make smoke` with Chrome installed and an idle session. This resets
the shared book. Ctrl+C in the first terminal stops both processes.

Choose **Reset** and **Run example**, inspect the second fill, then **Cancel
remainder**. To compare automatic release, reset and step twice. Select Buyer B
and **Market · IOC**, then buy seven with a $101.00 cap. Three fill at $100.00
and the other four cancel immediately.

### Phase 2 evidence · 2026-12-21

- macOS arm64, Python 3.13.5, Node 24.13.1 and Chrome 159. Frozen setup,
  92 pytest tests, strict TypeScript, production build and Chrome smoke against
  development and production passed. Ruff and Prettier checks passed after
  correcting lint findings. The IOC ticket spacing was tightened and the full
  ledger rechecked at 1280×800. Both ports were free after shutdown.
- The [sorted-list oracle](services/exchange/test_differential.py) agreed on
  12,800 generated commands across ten fixed seeds. Hypothesis passed 100
  shrinking-enabled state-machine examples and 100 settlement examples.
  No failing seed or unresolved local check.
- The [sweep](services/exchange/test_matching.py) bought 5 from S3 at 9,980
  cents and 3 from S1 at 9,990. Cost was 79,870 cents, improvement 130. S1
  retained 1 and S2 retained 3. Interrupting settlement two left no trades,
  reservations or ledger entries from the bid. [API tests](services/exchange/test_api.py)
  verified original responses on retry and a single commit for 12 concurrent duplicates.
- The [browser regression](tests/smoke.mjs) verified the [golden fixture](contracts/ten-shares.json)
  on reload. Fills were 7 and 3 at $100.00. B held $404.00 for four open shares
  and recovered it on cancellation. System totals stayed at $2,000.00 and ten
  shares. Protected buys and sells, IOC expiry and exact decimal entry passed.
