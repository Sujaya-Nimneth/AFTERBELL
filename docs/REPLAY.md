# Replay and Break the Exchange

Run `make setup` and `make dev` at the repository root. These are local
HBR simulations. The experiments explicitly use Python reference decisions.
[Ten shares](http://127.0.0.1:3000/ten) and [the live market](http://127.0.0.1:3000/shock)
retain their own writers and kernel selectors. The replay API has no operation
that writes back to either session.

## Terminal walkthrough

Open the [terminal](http://127.0.0.1:3000/) at 09:40:59. **Shock** selects
the public announcement. Step right through the withdrawals and releases.
**First halt** selects t181, a sale of 16 shares at $92.89. **View ledger**
highlights both sides of the $1,486.24 transfer. Event #757 belongs to a
single command that ends at #759. Its four fills, halt and release commit
together, so the book and balances show the completed command. Select
**Orders** to find both originating orders, or **Accounts** for balances.

The audit table formats up to 64 rows. Use Older and Newer below it to
move between pages. Account filters apply to the entire visible history.
The chart uses simulated event time. Empty candle intervals have no marks.
Selecting a candle opens its last execution. The time selector provides
OHLC and volume in text. The heatmap gives each observed price one row,
including distant bids. Color intensity scales with resting shares, white
dots are executions. Replay samples the end of every fifth second and the
selected book. Live depth starts when the terminal connects and retains
observed snapshots. Gaps can occur after a disconnect. Hover for price,
sample time and quantity, or select a sample and read the book.

Space toggles playback and the arrow keys step events. Press **?** for
shortcuts. On a phone use Chart, Book, Trade and Audit. **Fork here to
trade** enables visitor orders at tick boundaries in an alternative.
**Go live** switches to the shared market. Inspecting a live event captures
a Python reference recording that continues through close without new
visitor inputs. The shared market keeps its own clock. Live reset requires
confirmation. The menu links to the scenario editor, Ten shares and the
recording library. The shield opens the proof report.

## Experiment A · Four phantom shares

Open [Break the Exchange](http://127.0.0.1:3000/lab). Both sides start after
c2 in the [golden fixture](../contracts/ten-shares.json). Choose **Step** or
**Jump to first divergence**, then **Why did this fail?**. Open the mutation
diagnostic. **Back** and **Reset lab** let you replay the prefix. **Cancel on
correct branch** executes c4 while the rejected proposal stays frozen at c3.

All balances below list free cash, held cash, free shares and held shares.
Cash is in dollars. Opening endowments are S (0, 0, 10, 0), A and B each
(1000, 0, 0, 0). The account totals include reservations.

| At c3 | Correct | Rejected candidate |
| --- | --- | --- |
| S | 1000, 0, 0, 0 | 1000, 0, 0, 0 |
| A | 300, 0, 7, 0 | 300, 0, 7, 0 |
| B | 296, 404, 3, 0 | 296, 404, 7, 0 |
| System | $2,000 and 10 shares | $2,000 and 14 shares |

Order s1 offers ten at $100. Orders a1 and b1 each bid seven at $101.
Both executions use the resting price. Trade t1 fills seven, t2 fills
three. The b1 reservation moves $707 from free to held. Trade t2 debits
$303 held, refunds $3, pays S $300 and debits three held shares. The
candidate credits B seven, so ΔB + ΔS = 7 − 3 = +4 shares. Both order
records show four still open. Cancelling correctly returns $404 and leaves
B with $700 free, no holds and three shares.

[The lab](../services/exchange/lab.py) stages isolated Python proposals on
a private prefix, checks the changed field and runs the unchanged engine's
`reconcile`. It compares the resulting frames to find the first difference.
No candidate enters receipts, future matching or an import. The HTTP route
accepts only a named fixture. All money deltas use integer cents.

| Fault | Deliberate change | Detection and related kernel decision |
| --- | --- | --- |
| shares | Credit the entire request | B.freeShares, share conservation, P2 |
| cash | Pay S at the bid | S credited $303 instead of $300, cash conservation, P2 |
| priority | Split ten into two asks of five and skip the first for a bid of five | Maker arrival 2 instead of 1, P3. Conservation alone still passes |
| partial | Mark all seven filled while four remain open | b1.filled disagrees with executions, P1 |
| release | Zero both release deltas on c4 | $404 held against a closed bid, P4 |
| negative | Debit seven when S holds three | S.heldShares reaches −4, P2 |

[Proof scope](PROOFS.md) distinguishes the checked functions and mathematical
lemmas from runtime assertions and conventional tests. The only deliberate
Rattle mutation here with recorded evidence is the requested-credit change.
Its actual unrestricted-input counterexample differs from c3. An open goal,
timeout or unrelated tool failure alone cannot establish a defect.

## Experiment B · Would a halt have helped?

Open [Replay](http://127.0.0.1:3000/replay). The default recording starts
paused at 09:40:59. The chart shows a mark at each recorded execution, with
no interpolation in idle intervals. The white cursor and slider seek by
second. Choose **Shock**, then **Next event** to see the four withdrawals.
Choose **Trigger · t181**, then step to the halt and release. Try **Reopen**,
the checkpoint selector, **Before shock** and 1× through 20× playback.

Choose **Compare without halt**. The original remains immutable. Both
branches share the state through tick 659 and the same external orders.
Only the alternative disables the halt ahead of tick 660. At the comparison
close, open **Inventory & P&L**. Jump to **First different event** to see the
first different command receipt. The event sequence is separate from the
time of the rule change. Toggle **Baseline** and **Alternative** for the book
and ledger. Comparison rows use the common tick end, even when the inspector
is inside that tick. Statistics accumulate from open to the indicated time.

| Seed 941, 32 agents, no visitor inputs | Halt enabled | Halt disabled |
| --- | ---: | ---: |
| Minimum / close | $91.40 / $96.97 | $91.40 / $97.81 |
| Maximum drawdown | 8.65% | 8.65% |
| Realized volatility | 5.72% | 5.56% |
| Volume / trades | 852 / 208 | 857 / 215 |
| Closing spread / near depth | $0.73 / 66 | $0.13 / 169 |
| Rejected orders | 0 | 0 |
| Halts / halted seconds | 1 / 60 | 0 / 0 |
| Closing institution-1 shares | 2,895 | 2,920 |

Four makers remove 73 bid shares. At event 753 the enabled market reports
16 cancelled shares on bot444. The alternative fills all 80. In the original,
event 757 matches 16 shares at $92.89, event 758 starts the halt, and 759
releases the remaining 16 shares. New orders stop, cancellations continue,
and trading resumes at 09:42. The enabled market reaches its low after
reopening. See [market rules](MARKET.md) for the integer threshold, accounting
and metric definitions. Correct settlement cannot prevent economic losses.
One model run cannot establish the merits of a real policy.

### Other branches

Use **Capture live market** to copy the active Python market, including
visitor receipts. Its captured prefix is checked against the live digest.
Future ticks simulate to close assuming no additional visitor input. Choose
a new interval before capture or before loading **Flash crash**. Select a
baseline tick or event and **Fork here**. Selecting a fill inside a sweep
selects the whole atomic command for continuation. A fork offers one rule
change plus up to 128 additional visitor instructions. Select **Alternative**
and pause on a tick end at or after the fork and before close to submit a
limit or cancel. Each revision has a separate saved history. Create further
alternatives from the baseline. Nested rule changes are outside this version.

- **No intervention** reproduces the events and checkpoint digests exactly.
- Halt toggles preserve any committed halt and the once-only rearming rule.
- Sale prevention suppresses future programs and drops unsent allocations.
  Shock removal suppresses all announcements at the configured shock tick.
- Maker size and risk affect subsequent decisions. Existing commitments
  stay on the book. Risk is the strategy's inventory deviation limit.
- Rates up and economic announcements apply a valuation signal in cents at
  the next tick before other scheduled news, through tick 719. Prices always
  come from trades. Branch responses can consume different numbers of draws.

## Storage, integrity and HTTP

[desktop.py](../services/exchange/desktop.py) adds experiments to the same
FastAPI process. Each build owns its simulation. Live capture holds the
writer lock only while reading orders and hashing. Recording and import use
two bounded worker slots, report progress by simulated tick, and check for
cancellation between batches. A disconnected client can leave an already
finished immutable file. Selection changes abort requests and late results
cannot replace the new view. Playback skips visual updates when necessary
while retaining every event.

- POST `/api/replay` with source `crash`, `live` or `fork`. A fork takes
  the baseline ID, a tick, optional event boundary, change and optional orders.
  The response streams newline-delimited progress and a final ID or error.
  GET the same path for the 40 most recent files. GET `/api/replay/{id}`
  for inputs, events and hashes, or append `/seek?tick=660&event=757` for
  the selected committed state. Omit event for tick end.
- [Checkpoints](../services/exchange/checkpoint.py) use model hbr-5.1 and
  format 1. Default spacing is 60 seconds, configurable from 15 to 390 via
  API, plus opening and close. Each stores compressed economic state and
  references immutable journal prefixes by length and SHA-256. The journal
  stores ordered commands with receipt sequences, events, trades and ledger
  rows. The recipe carries scheduled visitor actions and fork policy.
  Order records preserve arrival and heap layout. Next IDs follow from
  command, receipt, fill and event lengths. Agents retain parameters, due
  times, history, inventory, estimates, programs and individual MT19937
  streams. Repeated 624-word blocks are shared, with independent cursors.
  Opening funds, book, signals, pending news, halt state and analytics are
  included. Canonical JSON excludes wall time, UUIDs, speed and UI state.
- [Replay](../services/exchange/replay.py) restores the nearest preceding
  complete checkpoint, regenerates decisions and injects each external
  command once. It checks ordered events, fills and postings. Inspection
  can stop at a command boundary inside a tick. Continuation re-enters from
  a complete tick so the rest of that tick runs normally. A fork reuses only
  immutable earlier checkpoints and verifies the unchanged prefix.
- [Archives](../services/exchange/archive.py) use atomic content-addressed
  local files under `.afterbell/v1`, a four-run cache and a 32 MiB per-file
  limit. The library refuses new files above 512 MiB. Recovery never
  overwrites an existing file. Back up the library with the app stopped.
  Move damaged or unwanted files outside the directory before retrying.
  Keep parent and alternative together or export the alternative first.
  Changed files invalidate cached copies. Decompression rejects incomplete,
  trailing or oversized checkpoint streams with a 2 MiB output limit.
  Use a trusted local filesystem with hard-link support. A sudden power
  loss can still require storage recovery. The 780-second,
  1,024-command and 4,096-receipt limits still apply. GET `/{id}/export`
  under the replay route or use the export links. POST that JSON to
  `/api/replay/import` or use **Import**. The 6 MiB format carries the
  versioned recipe, journal, ordered events and checkpoint hashes. Import
  strictly validates inputs and regenerates every checkpoint and log before
  saving. No uploaded object code, executable serialization or compressed
  checkpoint is loaded. Hashes detect mismatches and do not certify origin.
  Reproduction targets the same model and Python runtime.

Run `make test`, `make build` and `make replay-benchmark` at the root.
With the app running and Chrome installed, `make replay-smoke` exercises
both experiments and writes screenshots under ignored `test-results/`.
The other browser checks, `make smoke` and `make market-smoke`, reset
their respective live markets. Run them sequentially in an idle session.
