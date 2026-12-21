"""Inspect a local, trusted toolchain. Never install or bootstrap implicitly."""

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PIN = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
BAZEL = (HERE / ".bazelversion").read_text().strip()
UPSTREAM = Path(
    os.environ.get("RATTLE_HOME", ROOT / ".tools/upstream/rattle")
).resolve()
COMPILER = UPSTREAM / "rattle/build/rattle"
ANTT = UPSTREAM / "antt/target/release/antt"
GIB = 1024**3


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def query(*args, cwd=HERE):
    try:
        return subprocess.check_output(
            args, cwd=cwd, text=True, stderr=subprocess.DEVNULL, timeout=30
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def source_errors():
    if (
        not (UPSTREAM / ".git").exists()
        or not (UPSTREAM / "rattle/MODULE.bazel").is_file()
    ):
        return [f"Set RATTLE_HOME to the anthropics/rattle checkout at {PIN}."]
    if query("git", "rev-parse", "HEAD", cwd=UPSTREAM) != PIN:
        return [f"Use pinned anthropics/rattle revision {PIN}."]
    if query("git", "status", "--porcelain", cwd=UPSTREAM) != "":
        return ["Use a clean, trusted upstream checkout."]
    return []


def platform_errors():
    if (sys.platform, platform.machine()) != ("linux", "x86_64"):
        return [
            "Rattle needs x86-64 Linux with AVX2. Keep Python reference on this host."
        ]
    try:
        flags = [
            line.split()
            for line in Path("/proc/cpuinfo").read_text().splitlines()
            if line.startswith("flags")
        ]
    except OSError:
        flags = []
    if not flags or not all("avx2" in row for row in flags):
        return ["AVX2 unavailable or undetectable on at least one CPU."]
    return []


def memory():
    total = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    for file in (
        "/sys/fs/cgroup/memory.max",
        "/sys/fs/cgroup/memory/memory.limit_in_bytes",
    ):
        try:
            total = min(total, int(Path(file).read_text()))
        except (ValueError, OSError):
            pass
    return total


def inspect():
    errors = platform_errors()
    avx2 = not errors
    errors.extend(source_errors())
    ram = memory()
    free = shutil.disk_usage(ROOT).free
    compiler = COMPILER.is_file() and os.access(COMPILER, os.X_OK)
    if not compiler:
        errors.append(
            "Missing executable rattle/build/rattle. Bootstrap on Linux with 32 GiB RAM."
        )
    if ram < 16 * GIB:
        errors.append("Need 16 GiB RAM for development.")
    if free < 10**10:
        errors.append("Need at least 10 GB free for verification.")
    tools = {"python": platform.python_version()}
    for tool in ("gcc", "git", "bash", "rustup", "ls", "bazel"):
        # Don't trigger a Bazelisk download on unsupported hosts.
        value = query(tool, "--version") if tool != "bazel" or avx2 else None
        tools[tool] = value.splitlines()[0] if value else None
    if tools["bazel"] != "bazel " + BAZEL:
        errors.append(f"Need Bazelisk as bazel with Bazel {BAZEL} on Linux.")
    if not tools["gcc"] or not tools["git"] or sys.version_info < (3, 12):
        errors.append("Need GCC, Git and Python 3.12+.")
    return {
        "available": not errors,
        "errors": errors,
        "os": platform.system(),
        "arch": platform.machine(),
        "avx2": avx2,
        "memoryBytes": ram,
        "diskFreeBytes": free,
        "tools": tools,
        "revision": PIN,
        "toolchain": str(UPSTREAM),
        "compilerSha256": sha256(COMPILER) if compiler else None,
    }


if __name__ == "__main__":
    result = inspect()
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["available"] else 2)
