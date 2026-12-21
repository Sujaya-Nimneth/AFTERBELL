"""Conventional portability test only. Rustc cannot check Rattle contracts."""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from .preflight import HERE, ROOT, query

sys.path.insert(0, str(ROOT / "services/exchange"))
from compare_traces import exercise


def compile_rust(work):
    source = (HERE / "kernel/src/lib.rt").read_text()
    # Keep executable bodies byte-for-byte. Drop only the one-line Rattle annotations.
    lines = [
        line
        for line in source.splitlines()
        if not line.startswith(("#![targets(", "#[total]", "    ensures "))
    ]
    (work / "lib.rs").write_text("\n".join(lines) + "\n")
    rustc = ["rustc", "--edition=2024", "-C", "overflow-checks=yes"]
    subprocess.run(
        [*rustc, "--crate-name=hbr", "--crate-type=lib", "lib.rs"], cwd=work, check=True
    )
    subprocess.run(
        [
            *rustc,
            "--extern=hbr=libhbr.rlib",
            HERE / "bridge/src/main.rs",
            "-o",
            "portable",
        ],
        cwd=work,
        check=True,
    )
    return work / "portable"


if __name__ == "__main__":
    versions = {"portableRustOnly": query("rustc", "--version")}
    failure = ROOT / "test-results/portable-failure.json"
    failure.parent.mkdir(exist_ok=True)
    with TemporaryDirectory() as folder:
        result = exercise(compile_rust(Path(folder)), failure, versions)
        print(json.dumps({**versions, **result}, indent=2))
