# HBR kernel verification

This is a research simulator. Rattle is an unaudited research preview.
The claims below cover four decisions under explicit assumptions. They do
not establish end-to-end correctness or suitability for financial use.

## Evidence

| Target | Standalone AnTT mathematics | Rattle contracts |
| --- | --- | --- |
| P1 · Fill and exhaustion | Passed | Passed |
| P2 · Five deltas, conservation and bounds | Passed | Passed |
| P3 · Pairwise price and time | Passed | Passed |
| P4 · Release and repeat | Passed | Passed |
| Reject requested-quantity credit | Passed | Passed |

[Model report](evidence/model.json) · [Linux report](evidence/rattle.json)
· [Reproduction instructions](../verification/rattle/README.md)
· [AnTT specification](../verification/rattle/kernel/specs/Lib.antt)
· [Laws and examples](../verification/rattle/kernel/proofs/Laws.antt)
· [Rattle source](../verification/rattle/kernel/src/lib.rt)

Upstream revision `3237c1496bb7566637d2bacf51c67d8c984d4e56` supplies
the [external Bazel example](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/tests/outside),
[language guide](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/GUIDE.md)
and [threat model](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).
The standalone checker accepted 20 declarations with zero holes. This covers
mathematical functions on natural numbers and booleans. The program target
`//bridge:afterbell` checked that the pure functions implement those
specifications at Rattle's intermediate representation (MIR), including
totality and machine arithmetic. For example, Rattle checks the five outputs
of `settle`. The separate mathematical lemma derives conservation from them.
The code applying those outputs to the ledger runs in Python.

Trust includes the toolchain, front end, AnTT checker and native arithmetic,
upstream definitions, host and private caches. No application-specific axioms
were added. The compiler itself is trusted even when its last two bootstrap
stages match. The upstream machine model assumes x86-64-v3 and Linux 6.18
system call semantics. The VM advertised x86-64-v3 and AVX2 and ran Linux 6.6.159+.
The host preflight does not prove compatibility with every machine model
assumption. Resource exhaustion can still abort the program.

## P1 · Fill

For positive open quantities r and i, `fill` must return `size r i`.
The lemma `fill_law` shows that the result f is positive, at most each input
and equal to one of them. Both remainders are nonnegative, at least one is
zero, and f plus each remainder reconstructs its original. With these updated
remainders, `exhausted` proves that a second fill of the same pair has size
zero. The witness `partial_fill` uses r = 3 and i = 7.

Passing old quantities again would repeat the old answer. The single writer,
trade IDs, command receipts and ledger reconciliation handle duplicate events.
Those mechanisms are tested in Python.

## P2 · Settlement

Python supplies distinct owners, opposite eligible orders and execution at the
resting price. The buyer's original request is Q. For 1 ≤ f ≤ Q ≤ 1,000,000 and
1 ≤ p ≤ L ≤ 100,000,000 cents, p is the execution price and L the buyer's limit.
The buyer must hold at least f × L cents and the seller at least f shares.
Affected cash fields together are bounded by 10¹⁴ cents and affected share
fields by 10⁹ shares. Unaffected fields stay fixed.

| Party | Free cash | Held cash | Free shares | Held shares |
| --- | ---: | ---: | ---: | ---: |
| Buyer | +f × (L − p) | −f × L | +f | 0 |
| Seller | +f × p | 0 | 0 | −f |

`settle` returns those five nonzero-capable magnitudes in row order.
The Python adapter assigns debit signs. `transfers` specifies the refund,
buyer debit, seller proceeds and stock debit. `receives` separately specifies
the buyer credit. For **any** result meeting both clauses, `settlement`
derives cash and share conservation, sufficient debits and upper bounds on all
five resulting balances. The p ≤ L assumption makes saturating subtraction
exact. `domain_product` bounds the reservation and `wide_product` proves
that widening both u32 factors before multiplication fits u64. Checks for
funding, distinct owners and price eligibility remain outside the kernel.

In [c3](../contracts/ten-shares.json), B asks for seven while three remain.
The witness `c3` establishes the preconditions and the output
`(300, 30300, 3, 30000, 3)`. Of 70,700 reserved cents, 40,400 remain held.

### Falsification

In a disposable copy only, credit Q instead of f with the contract unchanged.
B would receive seven while the seller loses three, raising system inventory
from ten to fourteen. Cash still balances. The standalone AnTT checker
rejected `buyer_credit` because it could not establish `Path ℕ requested f`,
and rejected the concrete `c3` witness. After the original build passed,
Rattle rejected `//kernel:hbr` with exit 1. Its only open goal in `settle`
was `returns-clause-buyer_credit` at line 26. The result contained
`2 = args.requested` and `4 = args.filled` where the contract required
`specs.receives filled result`. A missing compiler, parse error, timeout
or unrelated failure cannot satisfy this gate. No trading command selects
the faulty implementation.

The actual Rattle counterexample used requested = 1, filled = 0 and both
prices zero. The pure contract covers all u32 inputs. The bridge rejects
that input. The independently checked `c3` witness and the Python fault
injection test demonstrate the same violation on a valid partial fill.

## P3 · Two candidates

For two eligible candidates with positive prices and distinct arrivals in
1…1,024, `first` chooses the lower ask for a buy and higher bid for a sell.
Equal prices select the earlier arrival. `price_priority` and `fifo` cover both
directions and permutations. `example_priority` witnesses strict price and
time comparisons. Python supplies the best two eligible candidates, presents
them in order-ID order and checks the answer against its heap. Correctness
of the whole book, its indexes and the eligibility filter is outside P3.

## P4 · Cancellation

Assume a unique outstanding, funded reservation for q open shares at limit L
within the [domain](MODEL.md#domain-and-arithmetic). `release` returns
`(q × L, 0, 0)` for bids and `(0, q, 0)` for asks, in cash, shares and new
open quantity. The lemmas `bid_balance` and `ask_balance` prove conservation
and bounds when moving that amount from held to free. `no_second_release`
uses the returned open quantity and obtains three zeros. The witness
`cancel_example` releases B's 40,400 cents. Order identity, authorisation,
commit and refusal of an already closed order are Python responsibilities.

## Conventional checks and reporting

- The [wire adapter](../services/exchange/rattle.py) and
  [bridge](../verification/rattle/bridge/src/main.rs) exchange little-endian
  frames. A request has three u32 header fields (version 1, operation 1–4,
  positive serial) and five u32 arguments with zero padding. A reply echoes
  the header and returns five u64 values with zero padding. The local child
  receives no environment or shell arguments from the client. The response
  deadline is one second. Framing, parsing and process management have no
  functional proof.
- [Trace tests](../services/exchange/compare_traces.py) check snapshots, fills,
  balances, ledger, refusals, generated histories, edge values and malformed
  frames. A sorted-list oracle checks Python independently. Compare freezes
  at the first differing field. A divergent decision is reproducible from
  its operation, scalar arguments and the two outputs in the failure file.
  The seed, book, step and command identify the generated history.
- A successful mutation target means the fault was detected. A failed build
  leaves later targets **Unchecked**. **Failed** identifies an attempted check
  that failed, including infrastructure errors. Timeouts are **Unchecked**.
  A changed input digest or upstream pin marks previous results **Stale**.
  Separate digests cover the math model and the Linux program with its adapter,
  runner, contracts and differential inputs. Only a current local Linux report
  with all three targets **Passed** and a matching executable hash enables
  Compare or Rattle. Archived reports are read-only evidence.

## Phase 4 regression on 2026-12-21

The original Phase 3 bootstrap took 19,024 seconds. Phase 4 reused that
compiler after checking its SHA-256 against the prior report and checking
out the same clean upstream revision. A fresh eight-CPU, 50.99 GiB Colab
runtime rebuilt the program and dependencies with Bazel 9.3.1. The kernel,
adapter and assumptions are unchanged. The source digest now also covers
the agents, simulation, analytics and live session modules. The new binary
has the same SHA-256 as in Phase 3.

| Clean check | Wall time | Observed result |
| --- | ---: | --- |
| Program and dependencies | 640.269 s | Exit 0, 65 Bazel actions |
| Deliberate mutation | 102.400 s | Exit 1, only the buyer credit goal failed |
| Differential replay | 7.300 s | 12,800 commands, ten seeds, 256 boundary groups, 12 invalid frames and the default shock |

The largest child peak RSS was 8,983,696 KiB (8.57 GiB). Concurrent memory
use across workers was not measured. Python and the Linux executable agreed
on the 491-command market, including 844 events, 208 fills and 852 shares
traded. A separate portable Rust run returned identical differential results.

After the report gate, the Linux HTTP smoke test checked reference, compare
and Rattle modes. Ten shares processed four commands and four retries per
mode. The subprocess modes each used six frames including the probe and
none for retries. A separate market in each mode stepped all 780 seconds.
Each subprocess handled 593 market frames. The full terminal snapshots and
event histories matched after removing session IDs and mode labels.

The tests cover integration with the halt, bot strategies, accounting and
event delivery. These are outside the P1–P4 proofs. A report with a current
source digest records what was tested and does not extend the proof scope.

## Release audit · 2026-12-22

[Linux build, smoke and benchmark log](evidence/linux.log) ·
[Expanded Linux regression](evidence/linux-regression.log) ·
[Reproduction](REPRODUCE.md)

A fresh build from `e05b6a8` reused the pinned compiler on an eight-vCPU
High RAM Colab CPU runtime with 50.99 GiB RAM, AVX2 and Python 3.13.18.
The kernel and its assumptions match Phase 4. The input digest also covers
the local API guard and dependency lock. The subsequent exchange archive
`b365f52` added storage, replay and test changes outside the checked kernel.
Both archives returned the same proof-input digest
`db502fd380b3e3cc500a1fe629e823ac5333776b3055b74ca9032c33a4029d8a`.

| Gate | Observed result |
| --- | --- |
| Standalone AnTT on Mac | 20 declarations, zero holes. Changing credit rejected buyer_credit and c3 |
| Rattle program on Linux | Exit 0 in 526.380 s, largest child peak 8,983,156 KiB |
| Rattle mutation | Exit 1 in 74.883 s with a counterexample to settle-returns-clause-buyer_credit |
| Differential | Exit 0 in 5.088 s. 12,800 commands, 10 seeds, 256 boundary groups, 12 invalid frames and a 491-command market |
| Integration | All three modes agreed on Ten shares and 844 market events. 213 tests initially, then 222 passed on the expanded archive |

The kernel witness had requested = 1 and filled = price = limit = 0.
The pure contract covers those inputs. The bridge rejects that order.
For a reachable witness see c3 in the mathematical model and the disposable
lab, where 7 requested and 3 filled yield 4 phantom shares. Both preserve
the original specification. The positive targets have no reported unresolved
obligations. Only the deliberately modified target failed its obligation.
The local portable Rust trace result also matched the Linux differential
result, including its digest. That is conventional cross-platform testing.

| Property | Formal scope | Runtime and test coverage outside it |
| --- | --- | --- |
| Cash and shares, refunds | P2 for one funded fill | Reconcile all free and held accounts and orders on commit. Tests reprice accounts and bars from executions across seeds |
| No duplicate fill or release | P1 exhaustion and P4 on updated state | Unique IDs, receipts, retry and cancellation tests. No proof of event delivery |
| Priority | P3 over two eligible candidates | Heap selection, self-cross refusal and sweeps checked against the sorted oracle |
| Bounds | Kernel operations and P2 bounded balances | Input limits, hold checks, nonnegative balances and aggregate limits in Python. No machine proof for codecs or UI |
| State transitions | Pure function postconditions only | Atomic command, rollback, halt, reopening, replay and fault tests. No whole-session or concurrency proof |

The Linux host model caveat above remains. Python, browser code, downloaded
reports, scheduling, persistence and the compiler itself are outside these
proofs. A report is a reproducibility record, not a security attestation.
