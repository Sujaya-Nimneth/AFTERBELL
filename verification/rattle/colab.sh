#!/usr/bin/env bash
# Run from a disposable Git archive in a private, preflighted Colab runtime.
set -euo pipefail
umask 077
: "${RATTLE_HOME:?set a clean upstream path}"
: "${PROOF_DIGEST:?set the reviewed local evidence digest}"
test ! -e .git || { echo "Use a disposable archive, not a Git checkout"; exit 1; }
test "$(python3 -c 'from verification.rattle.evidence import digest; print(digest("rattle"))')" = "$PROOF_DIGEST"
uv --version | grep -F 'uv 0.14.0'
uv sync --directory services/exchange --frozen --python "$(command -v python3)"
make rattle-preflight
make rattle-verify
make rattle-smoke
# The regression suite checks that the report shipped to the UI is current.
cp verification/rattle/.evidence/rattle.json docs/evidence/rattle.json
(cd services/exchange && .venv/bin/python -m pytest -q)
make benchmark replay-benchmark
echo "Phase 7 Linux checks complete"
