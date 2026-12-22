PYTHON ?= $(shell command -v python3.13 || command -v python3)
UV = .tools/bin/uv
PNPM = npx --yes pnpm@10.34.10
EXCHANGE = services/exchange
WEB = apps/web
export NEXT_TELEMETRY_DISABLED = 1

.PHONY: setup dev test build smoke
setup:
	$(PYTHON) -m venv .tools
	.tools/bin/python -m pip install -q uv==0.14.0
	$(UV) sync --directory $(EXCHANGE) --frozen --python $(PYTHON)
	cd $(WEB) && $(PNPM) install --frozen-lockfile

dev:
	.tools/bin/python dev.py

test:
	cd $(EXCHANGE) && .venv/bin/python -m pytest -q
	cd $(WEB) && node_modules/.bin/tsc --noEmit

build:
	cd $(WEB) && node_modules/.bin/next build

smoke:
	node tests/smoke.mjs

.PHONY: rattle-preflight
rattle-preflight:
	$(PYTHON) verification/rattle/preflight.py

.PHONY: portable-kernel
portable-kernel:
	$(EXCHANGE)/.venv/bin/python -m verification.rattle.portable

.PHONY: antt rattle-verify
antt:
	$(PYTHON) -m verification.rattle.model

rattle-verify:
	$(EXCHANGE)/.venv/bin/python -m verification.rattle.verify

.PHONY: rattle-smoke
rattle-smoke:
	PYTHONPATH=. $(EXCHANGE)/.venv/bin/python $(EXCHANGE)/verified_session.py

.PHONY: benchmark market-smoke
benchmark:
	@for n in 8 16 32 48 63; do $(EXCHANGE)/.venv/bin/python $(EXCHANGE)/benchmark.py $$n || exit 1; done

market-smoke:
	node tests/market.mjs

.PHONY: replay-benchmark
replay-benchmark:
	$(EXCHANGE)/.venv/bin/python $(EXCHANGE)/benchmark_replay.py

.PHONY: replay-smoke
replay-smoke:
	node tests/replay.mjs

.PHONY: terminal-smoke
terminal-smoke:
	node tests/terminal.mjs
