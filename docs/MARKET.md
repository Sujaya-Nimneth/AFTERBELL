# The 09:41 Shock · HBR simulation

From the project root run `make setup` then `make dev`. Open
[the market](http://127.0.0.1:3000/shock). Choose **Flash crash**, seed 941,
shock 660 seconds, sell 400 and halt 700 basis points. Leave the default
32 agents and no extra announcements. Choose **New session**, **20×** and
**Play**. Select the 09:41 candle and **Trigger · t181**. Inspect the flow
in ascending event order. Reopening takes three real seconds at 20×.
Repeat with **Normal session**. Creating a session replaces the shared market.
[Ten shares](http://127.0.0.1:3000/ten) has an independent ledger.

## Clock, funding and decisions

A session starts at 09:30:00 with a fixed $100 reference and ends after
780 integer seconds or at the exchange command or receipt cap. New sessions
rearm the fictional halt. A seed initializes a separate Python Random
(MT19937, string seeding version 2) per stable role and one-based index
using the string `seed/role-index`. Reproduction targets the same Python
runtime, scenario and ordered visitor commands at the same tick boundaries.
Wall time only supplies tick credit. Pause preserves fractional credit.
Step pauses and advances one second. Neither the session UUID nor speed
is part of the economic trace.

The default endowment is 5,000,000 cents and 300 shares per agent except
the institution holds 3,000 shares. The visitor has 10,000,000 cents and
500 shares. No opening trades are posted. The 64-account cap leaves room
for 63 agents. Through the API, `parameters` maps an agent ID to a complete
custom profile. Omitted fields in a custom profile use the generic defaults
in [agents.py](../services/exchange/agents.py). For example,

```json
{
  "preset": "Normal session",
  "seed": 941,
  "parameters": {
    "maker-1": {"cash":5000000,"shares":300,"risk":150,"size":12,
                "interval":20,"edge":5,"sensitivity":80}
  },
  "events": [{"tick":300,"kind":"earnings miss","magnitude":125}]
}
```

Risk caps absolute deviation from opening inventory in shares. Size limits
each order. Interval is a minimum cooldown in seconds subject to available
decision slots. Edge sets a quote distance, valuation discount, depth or
signal threshold depending on strategy. Sensitivity scales valuation news
as an integer percent. Strategies receive only immutable public quotes,
best-level sizes, last trade, eight-print change and mean, public signals,
their own balances and private memory. Quantities clip to free resources
and inventory limits before validated commands enter the same transition
as visitor orders. History entries index the session event log.

1. At tick zero market makers and value investors place funded limits.
   Makers skew their two-sided quotes against inventory and widen on large
   moves. Value investors sample a private estimate within 35 cents of the
   reference and place discounted bids at varying margins of safety.
2. On each tick reopen if due. Publish additional events in input order,
   then preset withdrawals, then preset sale instructions. Positive news
   adds magnitude in cents to valuation and negative news subtracts it.
   Rates down, earnings beats, favorable corporate news and bubbles raise
   estimates. Rates up, misses, recession and panic lower them. Sensitive
   value traders cancel stale bids and reassess on their next turn.
   Recession and panic signal stress for 60 seconds. Shortages withdraw
   maker bids and suppress new maker bids for 60 seconds.
3. Institutions divide each sell instruction as evenly as possible by ID
   and submit protected IOC pieces in index order, 80 every five seconds
   by default. The program measures shares **submitted**. Unexecuted
   quantities expire or release on halt. The entire scheduled allocation
   must be funded at creation. A very late program may finish only partly.
4. During continuous trading one maker refreshes every ten seconds and
   one other trader gets a slot every two seconds, both round-robin in
   fixed role/index order. Momentum follows recent changes. Reversion
   trades toward the recent mean. Noise draws small randomized orders.
   Seekers take the deeper best level. Panic sellers respond to stress or
   a sharp decline. No empty intervals receive invented trades.
5. After each fill the engine tests
   `priceCents × 10000 <= 10000 × (10000 − threshold)` with integer
   arithmetic. The first qualifying trade commits, any incoming residue
   releases, and only cancels are accepted for 60 seconds. Makers cancel
   remaining quotes one second into the halt. The continuous book reopens
   without an auction. This once-per-session rule is fictional.
   Session limits still apply. A late halt can outlast the session.

## Market data and accounting

- The first, maximum, minimum and final executions define OHLC for the
  session and each populated half-open minute. Volume counts each trade
  once. Strategy participation counts both sides, so it sums to twice
  volume. Depth sums open quantities per price. Spread is best ask less
  best bid in cents, absent if either side is empty. Liquidity sums both
  sides within 1% of last trade, using the reference until a trade exists.
- Volatility is the square root of the sum of squared consecutive trade
  log returns, without annualization. Market drawdown is the largest
  fractional loss from a running peak of actual trades. Account drawdown
  also includes the opening mark. The displayed values are percentages.
- Equity is all free and held cash plus all free and held shares marked
  at last trade or opening reference. Opening shares cost $100 each.
  Buys add actual cost. Sales remove the proportional pooled cost rounded
  half up to cents, leaving residual cents with the remaining position.
  Realized P&L is sale proceeds less removed basis. Unrealized P&L is
  marked inventory less remaining basis. Their sum equals the change
  from opening equity. Rank by descending total cents, then ascending ID.
  No analytic or display rounding reaches the exchange.

## Transport and evidence

GET /api/market returns a versioned snapshot and complete bounded history.
POST the configuration there to create a new market in the kernel mode
selected on Ten shares. Each uses its own kernel instance. A failure freezes
the market and requires a new session. For the returned session ID use
the following routes under `/api/market/{sessionId}`.

| Method | Route | Payload or result |
| --- | --- | --- |
| POST | /control | action play, pause, step or speed and optional speed 1, 5 or 20 |
| POST | /orders | [Exchange command](MODEL.md) with owner visitor and IDs outside the bot prefix |
| GET | /events?after=0 | Up to 256 subsequent events for ordered inspection |
| WebSocket | /stream?after=0 | Batched snapshot fields and all subsequent events |

The outer tick is simulated time. A nested fill's tick is its exchange
command sequence. Every event carries schema version, session ID, branch
root, one-based sequence, tick, kind and a nullable command ID. The lock
serializes inputs and clock advances. Each socket keeps a cursor, with
one outstanding send and a three-second deadline. The client refreshes
from HTTP on disconnect, replacement, malformed frames or a sequence gap.
A change wakes each waiting reader. Multiple updates can share one wake-up.
The next frame includes every event after that reader's cursor, with the
latest snapshot. There is no per-reader event queue or idle polling. History is bounded by 1,024 accepted commands,
4,096 command IDs, 12 extra events and one in-memory session per scenario.
Use [Replay](REPLAY.md) to capture a durable copy, rewind, fork or import it.

See [the successful fixture](../scenarios/flash-crash.json),
[benchmarks](BENCHMARKS.md) and [verification scope](PROOFS.md).

## Observed outcomes

With seed 941, the default mix, no visitor orders and no extra announcements,
the four presets produced the following full-session results. These are
observations from the Python exchange. The scenario editor sets inputs only.

| Preset | Commands | Fills | Volume | Low | Close | Max drawdown | Halt |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Normal session | 523 | 214 | 767 | $99.88 | $100.02 | 0.17% | None |
| Liquidity withdrawal | 516 | 218 | 786 | $98.12 | $99.10 | 1.93% | None |
| Institutional sell-off | 487 | 214 | 922 | $91.40 | $96.97 | 8.65% | 09:41:05 |
| Flash crash | 491 | 208 | 852 | $91.40 | $96.97 | 8.65% | 09:41:00 |

In the crash, makers 1 through 4 withdrew 22, 22, 7 and 22 bid shares.
The first 80-share IOC sold 64. Its fourth fill, event 757, matched sell
order `bot444` against `value-4`'s `bot11` at $92.89 for 16 shares.
The buyer spent $1,486.24 of held cash. The seller received $1,486.24
and delivered 16 reserved shares. The halt at event 758 released the
remaining 16 shares through event 759. Makers cancelled remaining quotes
at 09:41:01. Matching resumed at 09:42:00. The institution submitted
all five pieces and sold 105 shares in total. The low came after reopening.
The ledger retained $1,700,000 and 12,800 shares across the 33 accounts.

An additional check used seeds 0 through 15 and 941 with each preset on
the M2. All 68 runs reached tick 780 with conserved totals, reconciled
end-of-session P&L and inventory within risk limits. No agent order was
rejected. One liquidity withdrawal run halted. All 17 runs of each preset
with institutional sales halted once. None of the 17 normal sessions halted.
These results describe the configured model only.
