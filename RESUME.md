# AFTERBELL · Phase 3 paused by user on 2026-12-21

**Resume Phase 3 only on testing-main. First inspect the existing
[Colab notebook](https://colab.research.google.com/drive/1IBOnea0gXFPSG7Vy8qyD_cFbxYE_asue)
in Chrome. Do not rerun all cells.** At 13:37 Colombo, cell 5 was waiting
on the official compiler bootstrap at Stage 0, about 12 minutes elapsed.
The notebook runs independently of Codex. High RAM CPU on the user's AI Pro
allowance showed 0.26 units/h, x86-64 Linux, AVX2, 8 CPUs, 50.99 GiB RAM
and 225 GiB initially free. Do not buy units or change runtime.

- Colab has the pinned public anthropics/rattle checkout at
  `/content/afterbell-tools/rattle` (RATTLE_HOME), revision
  `3237c1496bb7566637d2bacf51c67d8c984d4e56`, Rust nightly 2026-08-15,
  musl and Bazelisk with Bazel 9.3.1. Read `/content/afterbell-tools/bootstrap.log`
  and cell 5 output. Check `build.poll()` in the original Python session and
  `$RATTLE_HOME/rattle/build/rattle` after completion. The VM is temporary.
  No Drive mount, Git tokens, project bundle or AFTERBELL proof jobs in Colab.
- Only the compiler build is running. After success, transfer a reviewed
  subset of tracked files via the notebook's Files panel (Makefile,
  verification/rattle, services/exchange and contracts). Use a new directory,
  install uv 0.14.0 and sync frozen Python dependencies as in Makefile.
  Run `make rattle-preflight` and `make rattle-verify` with the notebook PATH
  and RATTLE_HOME. Debug the external Bazel program, its proofs and mutation
  diagnostic against the actual output. Preserve the report and reproducible
  failures from verification/rattle/.evidence before the VM goes away.
- **Rattle program, Rattle mutation and real differential all Unchecked.**
  The Mac preflight and Linux gate exit 2 here as intended. The standalone
  AnTT model passed (20 declarations, 0 holes) and the mutated copy failed
  buyer_credit and c3. See [actual model evidence](docs/evidence/model.json).
  Recheck with `make antt` using the locally built checker in the ignored
  `.tools/upstream/rattle/antt/target/release` (cargo +1.100.0 build
  --locked --release -j 2 -p antt from that checkout's antt directory).
  Regenerate the archived report after any digest input changes.
- Local checks passed during development, including 132 pytest tests, tsc,
  1280×800 dev Chrome smoke with the evidence dialog and ten-share trace,
  and `make portable-kernel` (rustc only, 12,800 commands, 256 boundary
  groups and 12 malformed frames). Local servers stopped. Rerun final checks.
- Still required: Linux checks and evidence, test real API modes, update
  docs/PROOFS.md and docs/MODEL.md (still Phase 2), Linux instructions,
  trusted runner workflow if supported, final setup/test/build/smoke,
  lint/format and RESUME. Private repo had zero self-hosted runners and
  standard hosted Linux has 8 GB RAM. No push, PR or merge yet.
  testing-main fast-forwarded to faacbfe before local commits. Follow
  the original Git instructions and preserve the branch. Never merge if
  required verification fails or remains blocked. No Phase 4 without approval.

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
