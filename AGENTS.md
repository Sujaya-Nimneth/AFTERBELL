# AFTERBELL

Local single-user HBR market simulator and bounded-kernel verification project.

## Verified Commands

- Bootstrap: `make setup` (Python 3.13 + pinned `uv`, `services/exchange/.venv`, `apps/web/node_modules`)
- Run locally: `make dev` or `make build && make start` (`127.0.0.1:3000` web, `127.0.0.1:8000` API)
- Checks: `make lint dead-code test stress build`
- Optional Rust parity check: `make portable-kernel` (requires Rust edition 2024; produces no proof)
- Browser suites: `make browser-test` from a second terminal against an idle local pair (sequential; resets shared sessions)

## Non-Obvious Gotchas

- **Proof-digest freeze:** [evidence.py](verification/rattle/evidence.py) hashes core exchange modules (`engine.py`, `domain.py`, `api.py`, `rattle.py`, `agents.py`, `analytics.py`, `simulation.py`, `live.py`, `local_only.py`, `compare_traces.py`, `verified_session.py`, `test_differential.py`, `pyproject.toml`, `uv.lock`), [ten-shares.json](contracts/ten-shares.json), and `verification/rattle/{kernel,bridge,preflight,evidence,runner,verify,model}`. Editing any hashed file invalidates [rattle.json](docs/evidence/rattle.json) or [model.json](docs/evidence/model.json) and fails pytest unless re-verified with the pinned toolchain.
- **Formatter pin:** `Makefile` keeps `ruff@0.8.6 format --check` so f-string formatting matches the Rattle-hashed `engine.py` digest; keep Ruff lint config in root [ruff.toml](ruff.toml), not `services/exchange/pyproject.toml`.
- **Host split:** macOS runs Python reference and `make portable-kernel`; Rattle formal verification (`make rattle-verify`) requires x86-64 Linux with AVX2 and private `RATTLE_HOME`.
- **Next.js 16 APIs:** Consult `apps/web/node_modules/next/dist/docs/` before modifying Next.js APIs.

## Scope & Judgment Calls

- Local single-user research simulator only: keep both services on loopback; never add external network calls, auth, or brokerage hooks unless requested.
- Formal proofs ([PROOFS.md](docs/PROOFS.md)) cover only pure P1–P4 scalar decisions; never claim whole-exchange, UI, transport, or compiler verification.
- Keep `testing-main` intact. No distribution license, public deployment, or PARALLAX adapter is authorized unless explicitly requested.
