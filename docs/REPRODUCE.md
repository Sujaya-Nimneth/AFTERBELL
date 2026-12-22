# Reproducing the release audit

Start with a clean checkout. Keep the separate compiler and any executable
outside tracked files. Run scripts only from reviewed revisions. Real trading
accounts, keys and cloud services have no role in the local demo.

## Mac and portable suite

Use Python 3.13 with venv, Git, make, Node 24 with npm, and recent Google
Chrome on macOS. Install a stable Rust compiler with edition 2024 support
for the optional portable comparison. Use Terminal at the repository root.

```sh
make setup
make lint test
make portable-kernel
make build
make start
```

In another terminal at the same directory run `make browser-test`. The
suites reset the shared demonstration. Run sequentially against an idle
instance. Stop with Ctrl+C in the launcher. On Linux, or without Chrome on
macOS, install the project browser from `apps/web` with
`node_modules/.bin/playwright install chromium` first. The portable CI
workflow includes Linux system dependencies. For local hot reload use
`make dev` in place of the build and start steps.

With the production pair running, `node tests/demo.mjs` records a real
1440×900 walk-through to ignored `test-results/afterbell-demo.webm`.
Install Playwright's Chromium as above to get its video encoder even when
using Chrome. The script requires the current mutation diagnostic. If the
UI is slow, waits for actual data can extend the run beyond one minute.

See [benchmarks](BENCHMARKS.md) for timings and
[the verifier instructions](../verification/rattle/README.md) for the
pinned upstream checkout, AnTT build and compatible Linux proof job.
Portable Rust checks the same arithmetic bodies outside the prover.
It produces no evidence of formal correctness.

## Google Colab CPU workflow

Use a private notebook and an authorized runtime. Never run old notebook
cells wholesale. Check existing work first. Avoid mounting Drive, uploading
a repository with .git or credentials, purchasing capacity or using a GPU.
The machine is temporary. Save the evidence before disconnecting.

1. Inspect the runtime and decide whether to reuse a **trusted** compiler.
   Run this in a fresh cell. Inspect cgroup limits and the job's free disk
   as well as nominal RAM. Require x86-64 Linux, AVX2 on every CPU,
   at least 16 GiB RAM for verification and 10 GB free. A full compiler
   bootstrap requires at least 32 GiB and significantly more time. Use
   the [Linux guide](../verification/rattle/README.md) for a first build.
   An existing compiler avoids needing rustup on this runtime.

```python
import os, platform, shutil, sys, subprocess
from pathlib import Path
print(platform.system(), platform.machine(), platform.release(), sys.version)
flags = [line.split() for line in Path('/proc/cpuinfo').read_text().splitlines()
         if line.startswith('flags')]
print(os.cpu_count(), bool(flags) and all('avx2' in row for row in flags))
print(os.sysconf('SC_PHYS_PAGES') * os.sysconf('SC_PAGE_SIZE') / 2**30,
      shutil.disk_usage('/content').free / 2**30)
for filename in ['memory.max', 'cpu.max']:
    path = Path('/sys/fs/cgroup') / filename
    if path.exists():
        print(filename, path.read_text())
print({t: shutil.which(t) for t in ('python3','git','gcc','make','bazel','uv','rustup')})
print(list(Path('/content').glob('p7*')))
```

2. On the local machine export the clean commit. For the recorded proof use
   `e05b6a8d5c668acbe9efb6fb34672e9a3aaf5eef` in its own checkout. A later
   source commit can use the same procedure. Check the staged file list
   before transfer. Record all three printed values independently.

```sh
git status --short
git rev-parse HEAD
git archive --format=tar.gz -o /tmp/afterbell-source.tar.gz HEAD
shasum -a 256 /tmp/afterbell-source.tar.gz
python3.13 -c 'from verification.rattle.evidence import digest; print(digest("rattle"))'
```

3. For a fresh Colab working directory, use the following cells with the
   system Python 3.12+ and an existing trusted compiler from the pinned
   bootstrap. If the compiler and checkout are already installed, use their
   paths and compare the compiler hash and clean revision before reuse.
   Only upload the compiler in the first file dialog. These public pins
   correspond to the release run.

```python
from google.colab import files
import hashlib, io, tarfile, json, zipfile
os.umask(0o077)
root = Path('/content/p7')
root.mkdir(exist_ok=False)
os.chdir(root)
pin = '3237c1496bb7566637d2bacf51c67d8c984d4e56'
home = root/'upstream'
os.environ.update(RATTLE_HOME=str(home), BAZELISK_HOME=str(root/'bazelisk'),
                  PATH=f"{root}/bin:{root}/uvpkg/bin:"+os.environ['PATH'])
def run(*args):
    subprocess.run(args, check=True)
run('git','init','-q',str(home))
run('git','-C',str(home),'fetch','--depth=1','https://github.com/anthropics/rattle.git',pin)
run('git','-C',str(home),'checkout','--detach',pin)
run(sys.executable,'-m','pip','install','--target',str(root/'uvpkg'),'uv==0.14.0')
def install(data, path, sha):
    assert hashlib.sha256(data).hexdigest() == sha
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    path.chmod(0o700)
url = 'https://github.com/bazelbuild/bazelisk/releases/download/v1.31.0/bazelisk-linux-amd64'
install(subprocess.check_output(['curl','-fsSL',url]), root/'bin/bazel',
        '37c6c243a5a0d2cb6a16a74012c108c47ae9eb5c0455251881e66e7f393a4ce1')
install(next(iter(files.upload().values())), home/'rattle/build/rattle',
        'f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0')
```

4. Upload only the reviewed Git archive in the second dialog. Substitute
   your three local values for the recorded ones for a new audit. Git
   compression versions can change the archive checksum. A mismatch
   requires investigating the local export before extraction.

```python
revision = 'e05b6a8d5c668acbe9efb6fb34672e9a3aaf5eef'
archive_sha = 'fe34031bbcd7915db105c977912178ffc37332c82c2ea025b37001fe8210316c'
proof_sha = 'db502fd380b3e3cc500a1fe629e823ac5333776b3055b74ca9032c33a4029d8a'
data = next(iter(files.upload().values()))
assert hashlib.sha256(data).hexdigest() == archive_sha
work = root/revision[:8]
work.mkdir()
with tarfile.open(fileobj=io.BytesIO(data)) as archive:
    assert archive.pax_headers['comment'] == revision
    archive.extractall(work, filter='data')
os.environ['PROOF_DIGEST'] = proof_sha
log = root/'gate.log'
with log.open('wb') as out:
    out.write(f'Git {revision}\nArchive {archive_sha}\nProof {proof_sha}\n'.encode())
    out.flush()
    job = subprocess.Popen(['bash','verification/rattle/colab.sh'], cwd=work,
                           stdout=out, stderr=subprocess.STDOUT)
```

5. In a separate cell, inspect `print(job.poll(), log.read_text()[-1200:])`.
   None means running. The [script](../verification/rattle/colab.sh) checks
   the digest before installing the locked backend and running preflight,
   proof, mutation, comparison, API smoke, pytest and benchmarks. It updates
   only the disposable report to let the archive tests check fresh evidence.
   An unsuccessful job needs its logs and any failing trace preserved.
   Review output before downloading or sharing it.

```python
proof = work/'verification/rattle/.evidence'
report = json.loads((proof/'rattle.json').read_text())
print(job.poll(), {k:v['outcome'] for k,v in report['targets'].items()})
bundle = root/'afterbell-evidence.zip'
with zipfile.ZipFile(bundle, 'w', zipfile.ZIP_DEFLATED) as z:
    for p in [log, proof/'rattle.json', proof/'program.log', proof/'mutation.log',
              proof/'afterbell', *proof.glob('failure-*.json')]:
        if p.is_file():
            z.write(p, p.name)
print(hashlib.sha256(bundle.read_bytes()).hexdigest())
files.download(str(bundle))
```

6. Verify the download checksum locally and unpack reviewed files to an
   ignored directory. For this run the full zip also included
   `regression.log`. Its SHA-256 was
   `bfb2a11b27deb2c99cd1428cc3943f3998a8f023b059d16042cde1517088e909`.
   Check executable and compiler digests, compare the entire differential
   result with the portable run and inspect the buyer-credit diagnostic.
   Copy only reviewed reports and release logs into `docs/evidence`.
   For example, from the repository root with reports in `.tools/phase7/linux`:

```python
from pathlib import Path
from verification.rattle.evidence import read, sha256
from verification.rattle.verify import expected_rejection
folder = Path('.tools/phase7/linux')
report = read('rattle', folder)
assert report and all(t['outcome']=='Passed' for t in report['targets'].values())
assert sha256(folder/'afterbell') == report['binarySha256']
assert expected_rejection(1, (folder/'mutation.log').read_text())
```

The second regression used `git archive --format=tar.gz HEAD services/exchange`
at `b365f5249486dc4b568c88a30e8c8b76820b2f33`, SHA-256
`580192df7a523a3c91f52c166ea597ca1b5b64a853c14307219ff9845c42c165`.
After the same archive checks, extract into a new directory, copy the first
run's verification, docs, scenarios and contracts trees into it, recheck
the proof digest and use the first run's absolute venv Python to run
`-m pytest -q` from the new services/exchange directory. A changed digest
requires a new proof run. Once all necessary files are verified locally,
check that no other workload is running and disconnect the dedicated runtime.
