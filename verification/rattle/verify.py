"""Linux-only gate. Build a verified program, falsify one clause, replay both engines."""

import os
import re
import shutil
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from .evidence import BINARY, OUTPUT, digest, reject_shortcuts, report, save
from .preflight import COMPILER, HERE, ROOT, UPSTREAM, inspect, sha256, source_errors
from .runner import mutate, run

TARGET = "//bridge:afterbell"


def expected_rejection(code, log):
    # A build error, a skipped proof or an unrelated open goal is not a witness.
    return (
        code == 1
        and "The hypotheses hold, and the goal fails" in log
        and "settle-ensures-buyer_credit" in log
        and "specs.receives filled result" in log
        and "2 = args.requested" in log
        and re.findall(r"(?m)^\s*goal ([\w-]+)", log) == ["returns-clause-buyer_credit"]
        and not re.search(
            r"parse error|timed? ?out|resource limit|out of memory|syntax error|--unproved|allow-holes",
            log,
            re.IGNORECASE,
        )
    )


def stage(path):
    path.mkdir()
    for file in ("MODULE.bazel", ".bazelversion"):
        shutil.copyfile(HERE / file, path / file)
    for crate in ("kernel", "bridge"):
        shutil.copytree(HERE / crate, path / crate)
    reject_shortcuts(p for p in path.rglob("*") if p.is_file())


def build(work, cache, label):
    # No user .bazelrc, remote cache, prechecked archives or incremental dev target.
    cmd = [
        "bazel",
        "--batch",
        "--ignore_all_rc_files",
        f"--output_user_root={cache}",
        "build",
        f"--override_module=rattle={UPSTREAM / 'rattle'}",
        "--define=checked=off",
        "--incompatible_strict_action_env",
        "--sandbox_default_allow_network=false",
        "--color=no",
        "--curses=no",
        "--noshow_progress",
        TARGET,
    ]
    print(" ".join(cmd), flush=True)
    return run(cmd, work, label, 7200)


def differential(data):
    sys.path.insert(0, str(ROOT / "services/exchange"))
    from compare_traces import exercise

    start = time.monotonic()
    target = data["targets"]["differential"]
    target["command"] = "make rattle-verify (compare_traces.exercise)"
    try:
        versions = {
            k: data[k]
            for k in (
                "revision",
                "sourceDigest",
                "checkerSha256",
                "binarySha256",
                "platform",
            )
        }
        result = exercise(BINARY, OUTPUT / f"failure-{time.time_ns()}.json", versions)
        target.update(
            exit=0,
            outcome="Passed",
            result=result,
            diagnostic="Golden traces, generated histories, boundaries and invalid frames agreed.",
        )
        print(result)
    except Exception as exc:
        target.update(exit=1, outcome="Failed", diagnostic=str(exc)[:2000])
        raise
    finally:
        target["seconds"] = round(time.monotonic() - start, 3)
        save(data)


def main():
    os.umask(0o077)
    data = report("rattle")
    host = inspect()
    data["preflight"] = host
    save(data)
    if not host["available"]:
        print(*host["errors"], sep="\n")
        return 2
    data["checkerSha256"] = host["compilerSha256"]
    with TemporaryDirectory(dir=OUTPUT) as scratch:
        root = Path(scratch)
        positive, negative = root / "positive", root / "negative"
        stage(positive)
        stage(negative)
        cache = root / "cache"
        good, log = build(positive, cache, "program")
        data["targets"]["program"] = good
        binary = positive / "bazel-bin/bridge/afterbell"
        if (
            good["exit"] == 0
            and binary.is_file()
            and os.access(binary, os.X_OK)
            and "Build completed successfully" in log
            and not re.search(r"\baxiom\b|--unproved|allow-holes", log, re.IGNORECASE)
        ):
            good["outcome"] = "Passed"
            data["binarySha256"] = sha256(binary)
        save(data)
        if good["outcome"] != "Passed":
            return 1

        mutate(
            negative / "kernel/src/lib.rt",
            "let credit = filled;",
            "let credit = requested;",
        )
        bad, log = build(negative, cache, "mutation")
        data["targets"]["mutation"] = bad
        if expected_rejection(bad["exit"], log):
            bad["outcome"] = "Passed"
            bad["obligation"] = "settle-returns-clause-buyer_credit"
            at = log.index("goal returns-clause-buyer_credit")
            bad["diagnostic"] = log[max(0, at - 1200) : at + 2000]
        save(data)
        if bad["outcome"] != "Passed":
            return 1
        if (
            digest("rattle") != data["sourceDigest"]
            or source_errors()
            or sha256(COMPILER) != data["checkerSha256"]
        ):
            raise RuntimeError("Verification inputs changed during build")
        shutil.copyfile(binary, root / "afterbell")
        (root / "afterbell").chmod(0o700)
        os.replace(root / "afterbell", BINARY)
        differential(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
