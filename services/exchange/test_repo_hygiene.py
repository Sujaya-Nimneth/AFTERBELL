"""Deterministic repository hygiene and archived model evidence checks."""

import re
import subprocess
from pathlib import Path

from verification.rattle import evidence

ROOT = Path(__file__).resolve().parents[2]
FORBIDDEN_DIRS = {
    ".tools",
    ".venv",
    "node_modules",
    ".next",
    ".afterbell",
    "test-results",
    ".evidence",
}
FORBIDDEN_SUFFIXES = (".webm", ".tsbuildinfo")
FORBIDDEN_NAMES = {
    "next-env.d.ts",
    "MODULE.bazel.lock",
    "AFTERBELL_BUILD_PROMPT.md",
}
FORBIDDEN_PATHS = {"apps/web/AGENTS.md"}
LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def find_forbidden_paths(paths):
    bad = []
    for path in paths:
        parts = Path(path).parts
        if (
            path in FORBIDDEN_PATHS
            or any(
                part in FORBIDDEN_DIRS or part.startswith("bazel-") for part in parts
            )
            or path.endswith(FORBIDDEN_SUFFIXES)
            or parts[-1] in FORBIDDEN_NAMES
        ):
            bad.append(path)
    return bad


def find_broken_links(root):
    broken = []
    for md in sorted(root.rglob("*.md")):
        rel = md.relative_to(root).as_posix()
        parts = md.relative_to(root).parts
        if (
            rel in FORBIDDEN_PATHS
            or parts[-1] in FORBIDDEN_NAMES
            or any(part in FORBIDDEN_DIRS or part == ".git" for part in parts)
        ):
            continue
        for target in LINK_RE.findall(md.read_text()):
            if target.startswith(("http://", "https://", "#", "mailto:")):
                continue
            target_path = target.split("#", 1)[0]
            if not target_path:
                continue
            if not (md.parent / target_path).resolve().exists():
                broken.append((rel, target))
    return broken


def find_formatter_pin_violations(makefile_text, pyproject_text, has_root_ruff):
    errors = []
    if "ruff@0.8.6 format --check" not in makefile_text:
        errors.append("Makefile must keep ruff@0.8.6 format --check for proof parity")
    if "[tool.ruff" in pyproject_text:
        errors.append("Keep Ruff config in root ruff.toml, not hashed pyproject.toml")
    if not has_root_ruff:
        errors.append("Missing root ruff.toml")
    return errors


def test_makefile_pins_formatter_and_keeps_ruff_out_of_pyproject():
    errors = find_formatter_pin_violations(
        (ROOT / "Makefile").read_text(),
        (ROOT / "services/exchange/pyproject.toml").read_text(),
        (ROOT / "ruff.toml").is_file(),
    )
    assert errors == []


def test_formatter_pin_guard_catches_drift():
    errors = find_formatter_pin_violations(
        "ruff@0.17.8 format --check services\n",
        "[project]\n[tool.ruff]\n",
        False,
    )
    assert len(errors) == 3


def test_archived_model_report_matches_current_inputs():
    report = evidence.read("model", evidence.ARCHIVE)
    assert report is not None
    assert report["sourceDigest"] == evidence.digest("model")
    assert report["assumptions"] == evidence.ASSUMPTIONS
    assert all(t["outcome"] == "Passed" for t in report["targets"].values())


def test_stale_model_report_is_marked_stale(monkeypatch):
    monkeypatch.setattr(evidence, "digest", lambda kind: "changed")
    report = evidence.read("model", evidence.ARCHIVE)
    assert report is not None
    assert all(t["outcome"] == "Stale" for t in report["targets"].values())


def test_no_forbidden_tracked_artifacts():
    if not (ROOT / ".git").exists():
        return
    tracked = subprocess.check_output(
        ["git", "ls-files"], cwd=ROOT, text=True
    ).splitlines()
    assert find_forbidden_paths(tracked) == []


def test_forbidden_artifact_detector_catches_violations():
    samples = [
        ".afterbell/v1/run.json",
        "apps/web/node_modules/pkg/index.js",
        "test-results/afterbell-demo.webm",
        "verification/rattle/.evidence/rattle.json",
        "verification/rattle/bazel-bin/afterbell",
        "apps/web/next-env.d.ts",
        "apps/web/AGENTS.md",
        "AFTERBELL_BUILD_PROMPT.md",
    ]
    assert find_forbidden_paths(samples) == samples


def test_markdown_relative_links_resolve():
    assert find_broken_links(ROOT) == []


def test_broken_markdown_link_detector_catches_violations(tmp_path):
    (tmp_path / "doc.md").write_text("See [missing](does-not-exist.md).\n")
    assert find_broken_links(tmp_path) == [("doc.md", "does-not-exist.md")]
