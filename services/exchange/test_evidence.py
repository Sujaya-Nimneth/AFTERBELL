import json

import pytest

from verification.rattle import evidence, preflight, verify


def test_absent_or_malformed_report_is_unchecked(monkeypatch, tmp_path):
    monkeypatch.setattr(evidence, "OUTPUT", tmp_path)
    monkeypatch.setattr(evidence, "ARCHIVE", tmp_path)
    for content in (None, "{", "null", '{"schemaVersion":1}', "[]"):
        if content:
            (tmp_path / "rattle.json").write_text(content)
        assert set(evidence.summary("rattle")["targets"].values()) == {"Unchecked"}


def test_source_change_marks_a_prior_failure_stale(monkeypatch, tmp_path):
    monkeypatch.setattr(evidence, "OUTPUT", tmp_path)
    data = evidence.report("rattle")
    data["targets"]["program"].update(outcome="Failed", diagnostic="test")
    evidence.save(data)
    assert evidence.summary("rattle")["targets"]["program"] == "Failed"
    monkeypatch.setattr(evidence, "digest", lambda kind: "changed")
    assert evidence.summary("rattle")["targets"] == {
        "program": "Stale",
        "mutation": "Unchecked",
        "differential": "Unchecked",
    }


def test_bare_assertion_without_checker_evidence_is_ignored(tmp_path):
    data = evidence.report("model")
    data["targets"]["laws"].update(outcome="Passed")
    (tmp_path / "model.json").write_text(json.dumps(data))
    assert evidence.read("model", tmp_path) is None


@pytest.mark.parametrize(
    "content",
    [
        "axioms = []",
        "proved = False",
        "unproved = []",
        "lemma = ?",
        "proves_on_build = False",
        "--allow-holes",
        "--unproved",
        "axiom x",
    ],
)
def test_forbid_shortcuts(tmp_path, content):
    path = tmp_path / "source"
    path.write_text(content)
    with pytest.raises(ValueError):
        evidence.reject_shortcuts([path])


def test_negative_requires_named_goal_and_no_other_failure():
    # Exercise classification only. This text is never emitted as evidence.
    goal = "settle\n    goal returns-clause-buyer_credit : test"
    for result, message in [
        (1, goal),
        (None, goal),
        (0, goal),
        (1, "syntax error"),
        (1, goal + "\n    goal another"),
        (1, goal + "\nTimed out"),
    ]:
        assert not verify.expected_rejection(result, message)


def test_stage_preserves_contract_and_changes_only_credit(tmp_path):
    verify.stage(tmp_path / "copy")
    path = tmp_path / "copy/kernel/src/lib.rt"
    before = path.read_text()
    verify.mutate(path, "let credit = filled;", "let credit = requested;")
    assert (
        path.read_text().replace("let credit = requested;", "let credit = filled;")
        == before
    )
    assert "ensures buyer_credit { specs.receives filled result }" in before


def test_arm_is_unavailable_even_with_bazel(monkeypatch):
    monkeypatch.setattr(preflight.platform, "machine", lambda: "arm64")
    assert "AVX2" in preflight.platform_errors()[0]
