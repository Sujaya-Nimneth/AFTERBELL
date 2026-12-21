# AFTERBELL · Phase 2 complete

The HBR simulation now supports GTC and IOC limits, protected market orders,
price-time priority, self-match prevention and atomic settlement. See the
[exchange rules and caps](docs/MODEL.md) and [kernel contract](docs/PROOFS.md).

## Reproduce from the project root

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

## Evidence · 2026-12-21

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

## Limits and next task

One in-memory session is shared across tabs. Reset or Python restart clears it.
Limits are 128 live orders, 1,024 accepted commands and 4,096 distinct validated
command IDs. Retry receipts retain prior state for this bounded demo. Python
reference only. Rattle proofs, comparisons and mutation checks remain unchecked.

**Wait for explicit approval.** For Phase 3 use Astra **Extra High**. Recheck
Phase 2, then follow the Phase 3 brief starting with the upstream revision,
Linux toolchain preflight and the P1 fill and P2 settlement targets.
