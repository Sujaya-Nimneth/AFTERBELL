# Running the HBR checks

Run the commands from the AFTERBELL root. See [the proof boundaries](../../docs/PROOFS.md)
for the claims and [the upstream build guide](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md)
for compiler requirements. Only run reviewed code on a trusted machine. Use a
private working tree, private caches and no credentials for the proof jobs.

## Mac and portable development

```sh
make setup
make test
make build
make dev
```

Use **Python reference** at http://127.0.0.1:3000. Run `make smoke` in a second
terminal with Chrome installed and an idle demo session. It resets the book.
The kernel selector displays local or archived evidence. On an M2,
`make rattle-preflight` exits 2 and explains the platform requirement.
There is no compiler download during setup. With Rust supporting edition 2024,
`make portable-kernel` also exercises the wire protocol and the arithmetic
bodies under rustc with overflow checks. It removes the contract lines in a
temporary copy. This produces no proof report and cannot enable either Linux mode.

## Pin the upstream tree

The following optional step is shared by the standalone math check and the
Linux compiler build. Start in a fresh directory for the tools. Keep the
whole upstream tree including the x86 model.

```sh
umask 077
export RATTLE_HOME="$PWD/.tools/upstream/rattle"
mkdir -p "$(dirname "$RATTLE_HOME")"
git clone https://github.com/anthropics/rattle.git "$RATTLE_HOME"
git -C "$RATTLE_HOME" checkout --detach 3237c1496bb7566637d2bacf51c67d8c984d4e56
```

### Standalone AnTT on Apple silicon

Install Rust with rustup. This path uses two build jobs on a 16 GB Mac.
The optional checker builds independently of Rattle. It checks the specification,
the laws and a deliberate fault in a disposable mathematical model.

```sh
rustup toolchain install 1.100.0 --profile minimal
(cd "$RATTLE_HOME/antt" && cargo +1.100.0 build --locked --release -j 2 -p antt)
make antt
```

## Whole program on Linux

Use x86-64 Linux with AVX2, GCC, Git, GNU coreutils 8.31+, Bash 4.4+, rustup,
curl, Python 3.12+ with venv, make and network access for public dependencies.
Upstream specifies 16 GiB RAM and about 10 GB disk for development, 32 GiB
RAM and four to six hours on 12 cores for the bootstrap. Allow extra disk for
Cargo, the source tree and two clean builds. No GPU is required. This recipe
uses the upstream nightly override and pins Bazelisk 1.31.0 and Bazel 9.3.1.

```sh
umask 077
export PATH="$PWD/.tools/bin:$HOME/.cargo/bin:$PATH"
export BAZELISK_HOME="$PWD/.tools/bazelisk"
python3 -m venv .tools
.tools/bin/python -m pip install uv==0.14.0
uv sync --directory services/exchange --frozen --python "$(command -v python3)"
curl -fL https://github.com/bazelbuild/bazelisk/releases/download/v1.31.0/bazelisk-linux-amd64 -o .tools/bazelisk-linux-amd64
echo '37c6c243a5a0d2cb6a16a74012c108c47ae9eb5c0455251881e66e7f393a4ce1  .tools/bazelisk-linux-amd64' | sha256sum -c - &&
  install -m 700 .tools/bazelisk-linux-amd64 .tools/bin/bazel
(cd "$RATTLE_HOME/antt" && rustup target add x86_64-unknown-linux-musl)
(cd "$RATTLE_HOME/rattle" && ./bootstrap.sh) >.tools/bootstrap.log 2>&1
tail .tools/bootstrap.log
```

Wait for exit 0, the stage 4/5 equality message and the SHA-256 of
`$RATTLE_HOME/rattle/build/rattle`. Silence during a stage is normal. Reuse
this trusted installation at the same revision. Do not rerun the bootstrap
while it is working. Check that the checkout is clean.

```sh
make rattle-preflight &&
make rattle-verify &&
make rattle-smoke
```

Preflight records the CPU, AVX2, RAM including cgroup limits, free disk,
tool versions, upstream path and compiler digest. Exit 2 means unavailable.
The verifier stages fresh copies, uses an isolated Bazel root and ignores
bazelrc files. The default `rattle_binary` verdict checks the program and
dependencies. Upstream's [checked.bzl](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/bazel/checked.bzl)
defines `--define=checked=off` to prevent reuse of release proof archives.
Each Bazel invocation has a two-hour limit. The mutation runs only after a
successful positive build. The exchange then exercises the actual executable.
Finally the API smoke test checks the four Ten shares snapshots and four
retries in each mode, including that retries sent no new requests to the child.
It also creates an independent market through HTTP in each mode, steps all
780 seconds, checks the halt and reopening, then compares the terminal snapshot
and complete event history after removing only the session ID and mode label.
This smoke test follows the report gate. Its outcome is separate from the
three targets in the JSON.

Review `verification/rattle/.evidence/{model,rattle}.json` and the adjacent
private log files. Preserve a failing input before retrying. Copy reviewed
JSON into `docs/evidence/` for read-only inspection elsewhere. Check that
`evidence.read` reports current inputs after transfer. Reports are local
records, not signed attestations. Keep binaries, raw private logs and caches out of Git. Review public execution logs for sensitive data.

### GitHub Actions

The [manual workflow](../../.github/workflows/rattle.yml) requires a trusted
self-hosted Linux x64 runner labelled `afterbell-rattle`. Provision the
compiler, export an absolute `RATTLE_HOME` outside the checkout and put
Bazelisk, Python and uv 0.14.0 on its PATH. Dispatch **Rattle verification**
only on reviewed main or testing-main commits. There is no pull request
trigger. No compatible runner means no CI result. The job retains reports
and failing inputs for seven days.
