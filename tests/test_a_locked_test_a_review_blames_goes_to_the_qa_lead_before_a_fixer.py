"""A failing locked test that a review finding names as the suite's fault goes to the QA lead before any fixer (LF.2220).

Measured on one run: the locked suite's shared helper turned the brief's word rule into a pattern that split a word
the brief keeps whole, and the test built on it asserted the wrong count. The milestone review raised the product's
defect (blocking) and the helper and the test file as carrying the same mistake (major). The lead's correct fix then
failed that locked test; the round raised it as a regression, and each fixer - told the locked suite says what the
product must do - put the defect back. Every repair ended on the defect, and a hidden test was lost.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.acceptance import per_file, suite
from app.acceptance.criteria import Criterion
from app.graph import first_failure
from app.sprint import Defect, RemediationCycle

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
PROJECT = "word-tool"
RECORD = {"pack": "a-pack-this-host-does-not-have", "project": PROJECT, "acceptance_dir": "acceptance",
          "acceptance_pattern": "test_*.py", "acceptance_report": "test-results/acceptance.xml",
          "acceptance_test": ["python", "-m", "pytest", "acceptance"]}
TEST = "test_ac7_a_word_keeps_its_apostrophe"
HELPER = """import re
WORD = re.compile(r"[^\\W_']+")
def expected_words(text):
    return len(WORD.findall(text))
"""
SUITE = f"""from expectations import expected_words
def {TEST}(run_cli):
    # AC-7: an apostrophe stays inside a word.
    assert run_cli("don't stop") == f"words: {{expected_words("don't stop")}}"
"""
#: The product, corrected, says 2; the helper derives 3.
FAILURE = "AssertionError: assert 'words: 2' == 'words: 3'"
REGRESSION = Defect(
    description=f"Regression: `acceptance: pytest › acceptance.test_counts › {TEST}` passed before this batch of work "
                "orders and fails now.",
    severity="major", reproduction_steps="Run the acceptance tests in the project directory.",
    expected_behavior="It passes, as it did before this sprint's work orders.", actual_behavior="It fails after them.",
    owner="backend", affected_files=[])
SUITE_S_FAULT = ("The locked helper acceptance/expectations.py excludes the apostrophe from a word, so the locked "
                 f"`{TEST}` derives 3 words for `don't stop` and passes only against a product that splits it.")


def _a_locked_workspace(root: Path) -> Path:
    (root / ".harness").mkdir(parents=True, exist_ok=True)
    (root / ".harness" / "stack-pack.json").write_text(json.dumps(RECORD))
    (root / PROJECT / "acceptance").mkdir(parents=True)
    (root / PROJECT / "acceptance" / "expectations.py").write_text(HELPER)
    (root / PROJECT / "acceptance" / "test_counts.py").write_text(SUITE)
    suite.save_criteria(root, [Criterion("AC-7", "A word is a run of letters, digits and apostrophes", "brief")])
    suite.lock(root)
    per_file.forget_runs()
    return root


def _the_runner(root: Path):
    """The sandbox running one acceptance file: the locked test fails against the corrected product."""
    def run(argv, category, project):
        report = root / PROJECT / "test-results" / "acceptance.xml"
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text('<?xml version="1.0"?><testsuites><testsuite name="acceptance.test_counts">'
                          f'<testcase name="{TEST}" classname="acceptance.test_counts" file="acceptance/test_counts.py">'
                          f'<failure message="failed">{FAILURE}</failure></testcase></testsuite></testsuites>')
        return {"returncode": 1, "stdout": "1 failed\n"}
    return run


def _a_finding(severity: str, files: list[str], description: str) -> SimpleNamespace:
    return SimpleNamespace(severity=severity, category="testing", description=description, affected_files=files,
                           required_remediation="Have QA correct the helper and lock the suite again.")


def _held(root: Path, monkeypatch, *findings: SimpleNamespace):
    monkeypatch.setattr("app.stacks.scaffold.sandbox_runner", lambda repo_root: _the_runner(root))
    monkeypatch.setattr("app.graph.workflow._a_dispute_may_be_held_now", lambda state, also=None: True)
    state = {"repository": SimpleNamespace(root_path=str(root)), "test_round": 1, "current_sprint_index": 0,
             "remediation": RemediationCycle(sprint_goal="g", defects=[REGRESSION]),
             "milestone_review": SimpleNamespace(status="changes_required", findings=list(findings))}
    return first_failure.held_as_a_dispute(state, state["remediation"], 0)


@pytest.mark.parametrize("files, description", [
    # The finding names the test's own file and the test.
    ([f"{PROJECT}/acceptance/expectations.py", f"{PROJECT}/acceptance/test_counts.py"], SUITE_S_FAULT),
    # The finding names only the helper the test reads, and the criterion; written from the project, not the workspace.
    (["wordstats/cli.py", "acceptance/expectations.py"],
     "AC-7 is not met: the product splits a word at its apostrophe, and the locked helper derives the same count."),
], ids=["the test's file", "the helper and the criterion"])
def test_a_regressed_locked_test_a_review_names_as_the_suite_s_fault_is_judged_before_a_fixer(
        tmp_path, monkeypatch, files, description):
    root = _a_locked_workspace(tmp_path)

    update = _held(root, monkeypatch, _a_finding("major", files, description))

    assert update is not None and update["stage"] == "acceptance_dispute"
    assert update["dispute_returns_to"] == "test_and_triage"
    reason = update["dispute_reason"]
    # The QA lead is told which test, and what the review said of the suite.
    assert f"`{TEST}`" in reason and "acceptance/expectations.py" in reason
    assert description[:60] in reason
    assert not BANNED.search(reason)


def test_a_review_that_blames_only_the_product_sends_the_fixer_as_before(tmp_path, monkeypatch):
    root = _a_locked_workspace(tmp_path)

    update = _held(root, monkeypatch, _a_finding(
        "blocking", [f"{PROJECT}/wordstats/cli.py"],
        f"AC-7 is not met: the word pattern splits `don't`, and `{TEST}` says so."))

    assert update is None
