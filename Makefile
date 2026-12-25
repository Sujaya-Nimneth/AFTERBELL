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

.PHONY: start lint dead-code browser-test release-benchmark render-benchmark
start:
	.tools/bin/python dev.py --production

# ruff format stays pinned to 0.8.6 so f-string formatting matches the Rattle-hashed engine.py digest.
lint:
	$(UV) tool run ruff@0.17.8 check services verification dev.py
	$(UV) tool run ruff@0.8.6 format --check services verification dev.py
	npx --yes prettier@3.10.3 --check apps/web/app apps/web/next.config.ts tests/*.mjs
	$(MAKE) dead-code

dead-code:
	cd $(WEB) && npx --yes knip@5.88.1

# These checks replace shared local sessions. Always run them in order.
browser-test:
	$(MAKE) smoke
	$(MAKE) market-smoke
	$(MAKE) replay-smoke
	$(MAKE) terminal-smoke

release-benchmark:
	$(EXCHANGE)/.venv/bin/python $(EXCHANGE)/benchmark_release.py
	@for n in 32 63 100 1000 10000; do $(EXCHANGE)/.venv/bin/python $(EXCHANGE)/benchmark_release.py $$n || exit 1; done

render-benchmark:
	node tests/render.mjs

.PHONY: stress
stress:
	$(EXCHANGE)/.venv/bin/python $(EXCHANGE)/stress.py
