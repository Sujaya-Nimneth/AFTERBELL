# HBR exchange rules and financial accounting

AFTERBELL is a single-symbol simulation with immediate settlement in play money.
All resting quantities are public. There are no fees, interest, margin, shorts,
fractional shares or hidden liquidity. [Ten shares](../contracts/ten-shares.json)
and [The 09:41 Shock](MARKET.md) have independent opening endowments and
writers. Only reset or a new session can replace an endowment. Ten shares
always trades continuously. The autonomous market adds a fictional halt.

## Domain and arithmetic

| Value | Inclusive range |
| --- | --- |
| Order price or protection in cents | 1 to 100,000,000 |
| Original quantity in shares | 1 to 1,000,000 |
| Cash in cents, per field and system-wide | 0 to 100,000,000,000,000 |
| Shares, per field and system-wide | 0 to 1,000,000,000 |
| Command, order and account identifiers | 1 to 48 ASCII letters, digits, underscores or hyphens, case sensitive |
| Funded account records | 1 to 64, initially no holds |
| Live orders after a command | 0 to 128 across both sides |
| Accepted command sequence and trade number | 1 to 1,024 per session |
| Distinct validated command IDs including business rejections | 4,096 per session |

The ticket accepts unsigned ASCII dollar strings with digits before the optional
point and one or two digits after it. Split the string and pad fractional digits
to cents. Never round user input. Quantities use digits only. JSON commands use
strict integers in cents and shares. Booleans, floats, excess fields and unknown
variants fail validation. All valid values fit JavaScript's
safe integer range. Diagnostics encode integers outside ±(2^53 − 1) as decimal
strings on the wire.

The maximum price times the maximum quantity is 10^14 cents. A funded order
cannot increase system cash or shares. Validate balances, available holds and
possible credits before settlement, then check the returned quantities and
signed deltas before posting. The buyer's bound is used even for a resting bid.
Each fill exhausts at least one distinct order, so the trade count cannot exceed
the accepted command count. Volume is bounded by 1,024 × 1,000,000 shares.
Check sequence capacity before incrementing. Reset starts a new ID namespace.

## Single writer and command results

For Ten shares, POST to `/api/commands` with `id`, `owner`, `order` and `kind`. The owner must
exist. Both `limit` and `market` require `side` (buy or sell), `qty` and
`limitCents`. Limit `tif` defaults to `GTC` (good until cancelled) or can be
`IOC` (immediate or cancel). A market order is always IOC. Its required
`limitCents` is the most a buyer will pay or the least a seller will accept.
A `cancel` has no other fields.

One lock serializes commands, reads and resets. Each accepted command receives
the next sequence, starting at 1. Its position in the command list is its tick.
Order arrival never changes. Every accepted placement consumes its order ID
until reset, even if immediately closed. Only the owner can cancel a live order.
A replacement needs a new order ID and takes a new place in the queue.

A validated command ID identifies its normalized payload, including defaults.
An exact retry returns the original response, even after later commands.
Read `/api/snapshot` for the current state. Conflicting reuse returns
`COMMAND_CONFLICT`. Business rejections (409) retain their reason and consume
only the command ID. Malformed input (422) and interrupted transitions consume
nothing. At the ID cap only known IDs can be retried. At the sequence cap reset
is required to trade again. These limits bound in-memory history.

The autonomous market uses [session-scoped routes](MARKET.md#transport-and-evidence).
A distinct lock serializes its clock, visitor commands and agent decisions.
Visitor and agent actions pass through the same receipt and transition
functions. The outer event tick counts seconds since 09:30:00. Multiple
accepted commands can share a tick, each with its own arrival sequence.
The visitor may only act for the visitor account. The bot prefix is reserved.
The order endpoint returns the original event receipt on exact retry.

## Matching and settlement

1. Reserve the full original quantity before matching. Bids move quantity times
   limit from free to held cash. Asks move quantity from free to held shares.
2. Take the best eligible opposite order, lowest ask at or below the bid or
   highest bid at or above the ask. Break ties by earliest arrival. Never skip
   one's own eligible order. Cancel the incoming remainder at that point and
   retain all prior fills.
3. Fill the smaller remainder at the resting price. For quantity f, price p
   and buyer bound L, post both rows with one trade ID and add f to volume once.

   | Account | Free cash | Held cash | Free shares | Held shares |
   | --- | ---: | ---: | ---: | ---: |
   | Buyer | +f × (L − p) | −f × L | +f | 0 |
   | Seller | +f × p | 0 | 0 | −f |

4. In the autonomous market, test each execution against the fixed reference
   before taking another maker. With threshold T in basis points, trip if
   `price × 10,000 ≤ reference × (10,000 − T)`. For a $100 reference and
   T = 700, $93.01 continues and $93.00 trips. Commit that fill and release
   any incoming remainder once in the same atomic transition. Reject new
   placements for ticks [trigger, trigger + 60), allow cancellations, and
   reopen without an auction. Only a new session rearms the breaker.
5. A partially filled maker retains priority. Repeat until exhausted, blocked
   by price or out of liquidity. Rest a remaining GTC limit if capacity permits.
   Reject the entire command if it would exceed capacity. Release any IOC
   remainder immediately. Explicit cancellation, self-match prevention and IOC
   expiry each return the outstanding reservation exactly once.

## Atomicity and diagnosis

Stage accounts, orders, book indexes, trades and ledger entries privately.
Check system conservation, nonnegative bounded balances, exact open obligations,
unique trade IDs, once-counted volume, price separation of resting sides, and
original = filled + cancelled + open for every order. Only then publish the
candidate. Internal failures discard the entire candidate. Return a reason code
and the first failing command, proposed sequence, field and expected/actual
values where available. These are executable checks. See the [proof boundaries](PROOFS.md)
for the narrower mathematical claims.

## Kernel selection

Read `GET /api/kernel` for the selected mode, evidence provenance, availability,
session lock and any frozen diagnostic. Send `POST /api/kernel` with a single
`mode` field set to `reference`, `compare` or `rattle` before submitting commands.
Reset clears receipts and attempts to restart the selected mode. Python is
the initial mode. Compare checks both implementations on identical scalar
inputs. Rattle supplies fill quantity, five settlement magnitudes, pairwise
priority and release amounts. The book still enforces all [exchange rules](#matching-and-settlement).
A kernel failure discards the staged command. In Linux modes it freezes new
writes until reset. Reads and exact retries remain available.


| Outcome | Codes |
| --- | --- |
| Accepted order with a cancelled remainder | `closeReason` is `CANCEL`, `IOC`, `SELF_MATCH` or `HALT` |
| Invalid request (422) | `INVALID_COMMAND` |
| Identity or lifecycle rejection (409) | `COMMAND_CONFLICT`, `UNKNOWN_OWNER`, `ORDER_USED`, `UNKNOWN_ORDER`, `CLOSED_ORDER`, `WRONG_OWNER` |
| Funding or capacity rejection (409) | `INSUFFICIENT_CASH`, `INSUFFICIENT_SHARES`, `BOOK_FULL`, `SEQUENCE_LIMIT`, `ID_LIMIT` |
| Autonomous market rejects a placement during its halt (409) | `HALTED` |
| Active session prevents mode change (409) | `SESSION_ACTIVE` |
| Kernel error (503) | `KERNEL_UNAVAILABLE` or `KERNEL_FROZEN` |
| Internal abort (500) | `INVARIANT_FAILED` or `INTERRUPTED` |

The [differential tests](../services/exchange/test_differential.py) compare the
two price-time heaps to a stable sorted list. The oracle tracks net ownership
and derives holds from open orders. For each of ten fixed seeds it runs ten
fresh books of 128 commands. A separate Hypothesis state machine shrinks failing
histories. The [matching tests](../services/exchange/test_matching.py) include
the eight-share sweep and an interruption during the second settlement.
