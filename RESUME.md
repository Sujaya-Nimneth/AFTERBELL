# AFTERBELL · Phase 1 complete

Local HBR simulation on macOS arm64. Tested with Node 24.13.1, Python 3.13.5 and Chrome. Setup uses npm's npx for pnpm 10.34.10 and installs uv 0.14.0 in a project virtual environment. Both dependency lockfiles are frozen during setup.

## Reproduce from the project root

```sh
make setup
make test
make build
make dev
```

Open http://127.0.0.1:3000. FastAPI listens on 127.0.0.1 port 8000. Ctrl+C stops both services. With both running, use a second terminal in the same directory for the browser check. It resets the shared session and uses installed Chrome on this Mac.

```sh
make smoke
```

Choose **Reset**, then **Run example** or **Step** three times. Select the three-share row in **Time & sales** to inspect s1 and b1. Choose **Cancel remainder** for c4. Manual orders use the same endpoint and switch the sequence to manual history. Reset to restart the example.

## Evidence · 2026-12-21

- Setup, strict TypeScript, six Python tests including fixture, rejection and generated settlement checks, production build and Chrome smoke passed. An initial TypeScript setter error and Ruff findings were corrected and rechecked. No remaining failed checks.
- At 1280×800 the opening sequence, ticket, depth, tape and balance totals fit together. Selecting either fill highlighted both IDs and the two signed ledger entries. Smoke also exercised manual sell and cancel, rejected an unfunded buy and matched the API on reload at c3 and c4. Ctrl+C freed both ports.
- Both fills executed at $100.00, first 7 for A and then 3 for B. At c3, b1 bid for 4 at $101.00. Cancellation released $404.00. Cash stayed at $2,000.00 and shares at 10. All held shares were zero at both checkpoints.

| Account | Free cash c3 | Held cash c3 | Free cash c4 | Held cash c4 | Shares at both |
| --- | ---: | ---: | ---: | ---: | ---: |
| S | $1,000.00 | $0.00 | $1,000.00 | $0.00 | 0 |
| A | $300.00 | $0.00 | $300.00 | $0.00 | 7 |
| B | $296.00 | $404.00 | $700.00 | $0.00 | 3 |

One in-memory session shared across tabs. Reload refreshes the snapshot. Restarting Python clears it. Only limit orders and cancellation are supported. Python reference · Rattle unchecked. No formal checks run. See [kernel contract](docs/PROOFS.md), [fixture](contracts/ten-shares.json), [API tests](services/exchange/test_exchange.py) and [browser test](tests/smoke.mjs).

**Next task** — Implement Phase 2 only from [the brief](AFTERBELL_BUILD_PROMPT.md). Recheck Phase 1, then write docs/MODEL.md and test bounded inputs, command retries and order lifecycle rules before extending the matcher.
