"""Local, content-addressed evidence. Archived reports never enable execution."""

import hashlib
import json
import os
import platform
import re
from datetime import UTC, datetime
from tempfile import NamedTemporaryFile

from .preflight import HERE, PIN, ROOT, platform_errors, sha256

OUTPUT = HERE / ".evidence"
ARCHIVE = ROOT / "docs/evidence"
BINARY = OUTPUT / "afterbell"
ASSUMPTIONS = {
    "P1": "Two positive open quantities. The next decision uses the updated remainders.",
    "P2": "Distinct parties, valid price at or below buyer limit, funded holds and bounded system totals.",
    "P3": "Two eligible orders with distinct arrival numbers. Python supplies the pair.",
    "P4": "Unique funded reservation. A repeat uses the returned open quantity.",
}
TARGETS = {
    "model": ["laws", "mutation"],
    "rattle": ["program", "mutation", "differential"],
}


def digest(kind):
    files = [
        HERE / n for n in ("preflight.py", "evidence.py", "runner.py", ".bazelversion")
    ]
    if kind == "model":
        files += [
            HERE / n
            for n in ("model.py", "kernel/specs/Lib.antt", "kernel/proofs/Laws.antt")
        ]
    else:
        files += [HERE / n for n in ("verify.py", "MODULE.bazel")]
        for crate in ("kernel", "bridge"):
            files.extend(p for p in (HERE / crate).rglob("*") if p.is_file())
        files += [
            ROOT / "services/exchange" / n
            for n in (
                "engine.py",
                "domain.py",
                "compare_traces.py",
                "rattle.py",
                "api.py",
                "verified_session.py",
                "local_only.py",
                "agents.py",
                "analytics.py",
                "simulation.py",
                "live.py",
                "test_differential.py",
                "pyproject.toml",
                "uv.lock",
            )
        ]
        files.append(ROOT / "contracts/ten-shares.json")
    h = hashlib.sha256(PIN.encode())
    for path in sorted(files):
        h.update(path.relative_to(ROOT).as_posix().encode() + b"\0")
        h.update(sha256(path).encode())
    return h.hexdigest()


def report(kind):
    return {
        "schemaVersion": 1,
        "kind": kind,
        "at": datetime.now(UTC).isoformat(),
        "platform": f"{platform.system()} {platform.machine()} {platform.release()}",
        "revision": PIN,
        "sourceDigest": digest(kind),
        "assumptions": ASSUMPTIONS,
        "targets": {name: {"outcome": "Unchecked"} for name in TARGETS[kind]},
    }


def save(data):
    OUTPUT.mkdir(exist_ok=True, mode=0o700)
    with NamedTemporaryFile("w", dir=OUTPUT, delete=False) as tmp:
        json.dump(data, tmp, indent=2, ensure_ascii=False)
        tmp.write("\n")
    os.replace(tmp.name, OUTPUT / (data["kind"] + ".json"))


def read(kind, folder):
    path = folder / (kind + ".json")
    try:
        if path.stat().st_size > 128000:
            return None
        data = json.loads(path.read_text())
        if (
            data["schemaVersion"] != 1
            or data["kind"] != kind
            or not isinstance(data["platform"], str)
            or not isinstance(data["at"], str)
            or set(data["targets"]) != set(TARGETS[kind])
        ):
            return None
        positive = data["targets"][TARGETS[kind][0]]["outcome"]
        for name, target in data["targets"].items():
            if target["outcome"] not in {"Passed", "Failed", "Unchecked"}:
                return None
            if target["outcome"] == "Passed":
                expected = 1 if name == "mutation" else 0
                if (
                    positive != "Passed"
                    or target["exit"] != expected
                    or not target["command"]
                    or not target["diagnostic"]
                    or not data["checkerSha256"]
                ):
                    return None
        if (
            data["sourceDigest"] != digest(kind)
            or data["revision"] != PIN
            or data.get("assumptions") != ASSUMPTIONS
        ):
            for target in data["targets"].values():
                if target["outcome"] != "Unchecked":
                    target["outcome"] = "Stale"
        return data
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return None


def summary(kind):
    for folder, origin in ((OUTPUT, "Local"), (ARCHIVE, "Archived")):
        data = read(kind, folder)
        if not data:
            continue
        outcomes = {k: t["outcome"] for k, t in data["targets"].items()}
        if origin == "Local" and all(s == "Unchecked" for s in outcomes.values()):
            continue
        return {
            "origin": origin,
            "platform": data["platform"],
            "at": data["at"],
            "sourceDigest": data["sourceDigest"],
            "revision": data["revision"],
            "targets": outcomes,
        }
    return {
        "origin": "No run",
        "revision": PIN,
        "targets": dict.fromkeys(TARGETS[kind], "Unchecked"),
    }


def unavailable():
    errors = platform_errors()
    if errors:
        return errors[0]
    data = read("rattle", OUTPUT)
    if not data or any(
        target["outcome"] != "Passed" for target in data["targets"].values()
    ):
        return "Run make rattle-verify on this Linux host first."
    try:
        if not os.access(BINARY, os.X_OK) or sha256(BINARY) != data.get("binarySha256"):
            return "Rattle binary missing or changed. Rebuild with make rattle-verify."
    except OSError:
        return "Rattle binary unavailable."
    return None


def reject_shortcuts(paths):
    """Fail closed on proof bypasses in this small trusted project."""
    forbidden = re.compile(
        r"\b(?:axioms?|unproved(?:_tests)?|sorry|admit|postulate|proves_on_build|proved)\b"
        r"|--allow-holes|--unproved|\?|\bextern\b"
    )
    for path in paths:
        if forbidden.search(path.read_text()):
            raise ValueError(f"Review disallowed proof shortcut in {path.name}")
