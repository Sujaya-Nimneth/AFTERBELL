# AFTERBELL v1.0.0 · release notes

Prepared 22 December 2026. Release candidate for local education and
research. No public deployment, distribution license or release is created
by these notes.

## What to try

- Trace a partial execution and recover the unused $404.00 on the Ten shares book.
- Replay an autonomous flash crash, select the triggering sale and compare
  the same starting state under two safeguards.
- Inspect the isolated candidate that creates four phantom shares. Expand
  the proof diagnostic and compare it with the funded order.
- Inspect the live market, customize the strategy mix and export a recording
  to reproduce an experiment.

## Changes in the release audit

- A failure during fill analytics rolls back the command and its postings,
  events, receipts and breaker status together. Updated reconciliation
  avoids repeated work while retaining the complete history checks.
- Market changes wake connected readers. The terminal limits audit rows and
  reuses chart layers across pointer moves. Invalid prices and frozen
  sessions have specific recovery guidance.
- Live rewind checks the market identity. Saved sessions have a library
  limit, bounded decompression and protection against accidental replacement.
  Replay retains format 1 and model hbr-5.1. Export important recordings
  before moving between checkouts.
- Local origin, host and body checks narrow the API surface. Separate
  portable and trusted verification workflows keep proof jobs off
  unreviewed pull requests.
- Current AnTT and Linux reports include a real counterexample for the
  deliberate mutation. No compiler or Linux executable ships in Git.

## Compatibility and limits

Use [the installation guide](../README.md) for the Mac reference runtime.
The optional Linux executable requires its own current proof report and
compatible CPU. Historical replay and experiments use Python. A maximum
of 63 agents plus the visitor share a book. The interactive horizon is
13 minutes. The 30-minute measurement uses a separate benchmark scenario.

[Audit results](VALIDATION.md) · [Performance](BENCHMARKS.md) ·
[Verification scope](PROOFS.md) · [Reproduction](REPRODUCE.md)

No license was present in the checkout. The owner must choose terms
before describing this project as licensed open source.
