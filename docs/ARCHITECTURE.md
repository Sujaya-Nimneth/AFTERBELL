# System architecture

The default process pair is a Next.js terminal on 127.0.0.1:3000 and one
Uvicorn worker on 127.0.0.1:8000. [dev.py](../dev.py) manages both process
groups. Next proxies HTTP and WebSockets under /api. Fonts and chart code
are local. State is shared between browser tabs. Multiple API workers would
create independent clocks and order books and are unsupported.

## From order to trade

1. [The service](../services/exchange/desktop.py) composes the exchange,
   replay and read-only lab routers. Strict Pydantic commands specify integer
   prices in cents and whole shares. A single writer per session serializes
   commands, exact retries and snapshots. New sessions issue a fresh market ID.
2. [The engine](../services/exchange/engine.py) works on a candidate. It
   reserves funds, uses price and original arrival to order two heaps, trades
   at the resting price and releases unused holds. Incoming self-matches
   stop the remainder. Every fill has one trade ID and two postings.
   [Accounting rules](MODEL.md) give the precise signs and limits.
3. The [decision adapter](../services/exchange/rattle.py) can call Python,
   a persistent local Linux subprocess, or both. It checks scalar replies
   against the wire contract. A comparison failure interrupts the candidate
   and freezes the session. Archived evidence enables inspection only.
4. Reconciliation checks every order and fill, holdings, volume and the
   resulting book. [The simulation](../services/exchange/simulation.py)
   stages analytics for new fills and rolls back on a command error, including
   its event suffix, receipt and breaker status. The atomic unit is one
   command, even if several enter at one simulated tick.
5. [Live delivery](../services/exchange/live.py) wakes waiting readers after
   writes. A reader uses its last sequence to pull the entire committed gap.
   Slow readers have one pending send and a deadline. Disconnect cleanup
   removes listeners. A client reloads a snapshot if a gap or replacement
   breaks continuity. The terminal separates selection from the authoritative
   command boundary. A fill can be selected inside an atomic sweep.

## Autonomous market

[Agents](../services/exchange/agents.py) receive a public tape, private
memory and their own resources. The seed and stable identity initialize
separate random streams. A scenario controls announcements, scheduling and
the halt rule. Only actual fills move last price. The simulation clock uses
integer seconds and preserves fractional playback credit. Analytics derive
from committed fills and the current mark. See [market assumptions](MARKET.md)
for strategy behavior, liquidity, P&L, volatility and drawdown.

## Historical state and faults

[Checkpointing](../services/exchange/checkpoint.py) hashes canonical economic
state including the RNG, clock, reservations, history prefixes and agent
memory. [Replay](../services/exchange/replay.py) resumes from a complete tick
and re-executes inputs to the selected boundary. Earlier immutable checkpoint
blocks may be shared. A fork has its own agents, journal and ledger.
[The replay service](../services/exchange/timeline.py) limits long recording
jobs and depth sampling to two workers. A capture under the live lock records
the input prefix and expected hash. It must regenerate the same state before
publication. Browser builds and seeks discard superseded responses.

[Local files](../services/exchange/archive.py) store versioned JSON. The
library verifies content hashes, restricts sizes, publishes complete files
without replacing existing saves and retains four runs in memory. A bounded
import regenerates the recording and compares all events and digests. Keep
the library on a trusted local disk. File hashes detect damage, they do
not authenticate an adversarial replacement of both data and filename.

[Fault experiments](../services/exchange/lab.py) have no normal writer or
user-supplied code. Each request constructs private fixtures, alters a copy
and presents the rejected candidate with the first discrepancy. No API
accepts that candidate as a market state. See [the experiments](REPLAY.md).

## Trust and operation

Use one local user and a trusted checkout. There is no authentication,
brokerage connection, remote database, durable live write-ahead log or
multi-tenant isolation. The API checks the host and browser origin,
bounds request bodies and uses read-only sockets. Same-machine processes
can still invoke local routes. Never expose either port to a shared network.
An interrupted live process loses unsaved activity. Start a new session or
load a saved recording. The Rattle compiler, operating system, prover and
toolchain caches are trusted. See [proof limits](PROOFS.md).
