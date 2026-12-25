# AFTERBELL

**A local market simulator for investigating how a flash crash happens and how a settlement bug creates shares.** Step through the HBR order book, fork a recorded market and inspect which mathematical guarantees survive contact with an implementation.

![AFTERBELL trading terminal one second before the shock](docs/images/terminal-1440.png)

HBR is a fictional security. All balances are play money. This educational
and research project has no brokerage connection, live data feed, AI service
or login. Its default demo works locally after setup.

## Run on macOS

Install Git, make, Python 3.13 with venv, and Node.js 24 with npm. On macOS
use the Xcode Command Line Tools for Git and make. Run these commands in
Terminal. The Makefile installs uv and invokes a pinned pnpm using npx.
Both dependency installations use the committed lockfiles.

```sh
git clone https://github.com/Sujaya-Nimneth/AFTERBELL.git
cd AFTERBELL
make setup
make dev
```

Open [127.0.0.1:3000](http://127.0.0.1:3000). Leave ports 3000 and 8000 free.
Press Ctrl+C to stop both services. For the production build use
`make build && make start` after setup. Keep both services on loopback.
The Mac runs the Python reference engine. The shield shows evidence and
which implementation is active. Linux compilation is optional for the demo.

## The one-minute investigation

| Time | What to do | What to look for |
| --- | --- | --- |
| 0–10 s | Open the terminal at 09:40:59. Click **Shock** and step with → | Four makers withdraw 73 bid shares. The book thins |
| 10–20 s | Continue to the institutional sell order, then **First halt** and **View ledger** | Trade t181 sells 16 at $92.89. Both sides post $1,486.24. The halt releases 16 remaining shares |
| 20–30 s | **Break the Exchange** → **Compare the shock without a halt** → **Compare without halt** | The fork at 09:40:59 changes one rule. Volume closes at 852 versus 857. Inspect the first difference at #753 |
| 30–45 s | Choose **Break the Exchange**. Use **Reset lab** and **Step** through c1–c3 | A buys seven of ten. B requests seven and receives the three remaining shares |
| 45–55 s | **Back** → **Jump to first divergence** | B is credited seven in the rejected candidate. The total is 14 instead of 10. Cash remains $2,000 |
| 55–60 s | Expand **Why did this fail?** and the mutation diagnostic | Read the transfer equation, actual runtime discrepancy and failed Rattle buyer-credit obligation |

![Two candidate ledgers showing precisely four excess shares](docs/images/phantoms.png)

To explore the market first, use **Go live** and **Play** or the
[live scenario editor](http://127.0.0.1:3000/shock). Open **How the agents
trade** and compare activities and account P&L. The
[replay library](http://127.0.0.1:3000/replay) supports checkpoint seeks,
forks and validated exports. Use the [Ten shares book](http://127.0.0.1:3000/ten)
for manual orders and cancellation. Press **?** in the terminal for shortcuts.
[Record this sequence](docs/REPRODUCE.md) with `node tests/demo.mjs`.

[Heatmap](docs/images/terminal-heatmap.png) · [Halt ledger](docs/images/terminal-halt.png)
· [Strategy monitor](docs/images/shock.png) · [Comparison](docs/images/halt-comparison.png)
· [Phone layout](docs/images/terminal-mobile.png)

## How it works

```mermaid
flowchart TD
    Web["Next.js · React · TypeScript · SVG"] <-->|HTTP and sequenced WebSocket| API["FastAPI · Pydantic"]
    API --> Market["Simulation clock and seeded agents"]
    Market --> Writer["Single writer per book"]
    API --> Writer
    Writer --> Engine["Price-time matching and staged ledger"]
    Engine --> Decisions["Python or checked Linux kernel"]
    Engine --> Accounting["Reconciliation and analytics"]
    Accounting --> API
    Market --> History["Journal and checkpoints"]
    History --> Fork["Replay and independent branches"]
    Fork --> API
    API --> Lab["Disposable fault experiments"]
    Lab --> Inspector["Rejected candidate and proof reports"]
```

- **Interface.** The **Calibrated Ledger** UI presents a charcoal-navy
  forensic instrument panel with hairline ledger rules, muted teal/amber/brick
  semantic accents, and archival paper-tan case-file callouts. The terminal
  pairs hollow oscilloscope candlesticks and a resting-depth heatmap
  (graduated calibration ticks, `SHOCK` / `HALT` / `REOPEN` / `FORK` chart
  markers) with an event-density fingerprint replay scrubber, bound-ledger
  order book, trade detail dossier, and five-tab audit ledger. `IBM Plex Mono`,
  `IBM Plex Sans`, and `Source Serif 4` are self-hosted at build time via
  `next/font/google`, keeping browser traffic strictly on loopback.
- **Exchange.** Prices are integer cents. A bid reserves its limit times
  quantity. The resting price sets the trade. A fill refunds price improvement.
  Every command must reconcile balances, holds, fills and volume before commit.
- **Market.** Seed 941 funds 32 agents and one visitor. Eight strategies see
  public information and their own state. The fictional breaker trips at the
  first fill at least 7% below $100. It permits cancellations during a 60-second
  halt and rearms next session. The price path comes from actual trades.
- **Time travel.** Local, versioned JSON archives store ordered journals,
  compressed checkpoints and generator state. Replay verifies the same
  economic prefix. Forks change future inputs without writing to the original.
- **Fault lab.** Six isolated Python mutations demonstrate why conservation
  alone cannot guarantee correct execution. Normal trading commands cannot
  select a mutation.

See [architecture](docs/ARCHITECTURE.md), [accounting](docs/MODEL.md),
[market assumptions](docs/MARKET.md) and [faults and replay](docs/REPLAY.md).
Reproducible fixtures cover [Ten shares](contracts/ten-shares.json) and the
[09:41 shock](scenarios/flash-crash.json).

## What was proved

The standalone AnTT model proves laws over mathematical values. Rattle
checks four pure decisions against their contracts at its intermediate
representation. Its compiler and checker are trusted research tools.

| Property | AnTT | Rattle | Scope and assumptions |
| --- | --- | --- | --- |
| P1 · Fill | Passed | Passed | Minimum of positive open sizes, exhaustion and no second fill with updated remainders |
| P2 · Settlement | Passed | Passed | Exact five deltas, price improvement, cash and share conservation and bounded arithmetic for funded distinct parties at a valid price |
| P3 · Priority | Passed | Passed | Better price, then earlier arrival for two eligible candidates with distinct arrivals |
| P4 · Cancellation | Passed | Passed | Release the unique funded remainder once. Reuse of the returned zero remainder releases nothing |
| Deliberate requested-credit mutation | Rejected | Rejected | Same specification, concrete counterexample to buyer credit |

Python supplies the parties, eligibility, holds and state transitions.
Runtime assertions and conventional tests cover book selection, application
of deltas, duplicate receipts, replay and integration. There is no formal
proof of the whole exchange, UI, compiler or transport. The counterexample
for the unrestricted kernel and the funded Ten shares demonstration are
distinct. [Verification matrix](docs/PROOFS.md) · [AnTT report](docs/evidence/model.json)
· [Rattle report](docs/evidence/rattle.json) · [Linux execution log](docs/evidence/linux.log)

Use the [pinned toolchain guide](verification/rattle/README.md) for
`make antt` and for `make rattle-preflight && make rattle-verify && make rattle-smoke`
on x86-64 Linux with AVX2. [Colab instructions](docs/REPRODUCE.md) cover
host checks, artifacts, revision checks and evidence retrieval. Archived
reports never enable executable modes.

## Tests and measurements

```sh
make lint test stress
make benchmark replay-benchmark release-benchmark
make build
make start
# In a second terminal against the idle local app
make browser-test
make render-benchmark
```

Browser tests replace local demo sessions. Use Chrome on macOS or install
the locked Playwright browser as described in [reproduction](docs/REPRODUCE.md).
The optional `make portable-kernel` uses Rust with edition 2024 support.
[Validation and audit](docs/VALIDATION.md) includes the test counts and gaps.

The 16 GiB M2 measured 4,271 → 5,624 commands/s for the default simulation,
60.1 fps during a six-second 1× replay and 33.39 ms p95 seek in a benchmark-only
30-minute recording. One book supports up to 63 agents plus a visitor.
Larger batches use independent markets. [Methods, samples and regressions](docs/BENCHMARKS.md)
distinguish Mac results from Colab.

## Limits

The interactive session runs up to 780 seconds with 1,024 accepted commands,
128 live orders and 4,096 command IDs. Live state is process-local and shared
by tabs. Export important recordings. This is a single-user research tool
without authentication or production recovery guarantees. Never use it
for real orders, policy conclusions or investment decisions. Rattle is an
unaudited experimental preview. Verification leaves operational and security
risks. [v1.0.0 release notes](docs/RELEASE.md) describe the candidate.
