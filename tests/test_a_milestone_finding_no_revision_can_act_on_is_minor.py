"""A milestone-review finding whose files are all the locked acceptance suite's, or all the harness's own, is recorded
as minor, not a reason to send the sprint back.

Measured on one run: every test passed and the milestone review called a locked test vacuous (major). No sprint may
change the locked suite, and the lead's plan was sent back twice for a work order to change it. Measured on another:
the review asked for signal handlers in the pack's kept start file `src/main.ts`, which `contract.enforce` puts back
before every run; no revision could make the change.
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.acceptance import suite
from app.agents.milestone_reviewer import MilestoneReviewOutput
from app.graph import workflow
from app.stacks import contract, pack_named
from workflow_node_stubs import run_a_milestone_review


def _review(*findings, category="testing"):
    return MilestoneReviewOutput.model_validate({
        "status": "changes_required", "acceptance_evidence": "read", "documentation_reviewed": True,
        "tests_reviewed": True,
        "findings": [{"category": category, **finding} for finding in findings],
    })


def _a_suite(root: Path, *, locked: bool = True) -> None:
    suite_dir = root / "app" / "acceptance"
    suite_dir.mkdir(parents=True)
    (suite_dir / "run.json").write_text(json.dumps({"command": ["run"], "report": "r.xml"}))
    (suite_dir / "test_cli.py").write_text("def test_ac13():\n    assert True\n")
    (root / "app" / "tests").mkdir()
    (root / "app" / "tests" / "test_cli.py").write_text("def test_unit():\n    assert True\n")
    (root / ".project-directory").write_text("app\n")
    if locked:
        suite.lock(root)


def _a_kept_start_file(root: Path) -> None:
    contract.write(root, pack_named("node-hono-native-api"), "notes", "Notes")
    (root / "notes" / "src").mkdir(parents=True)


SUITE = {"severity": "major", "description": "test_ac13 is vacuous: its loop runs zero times.",
         "required_remediation": "Fix the test.", "affected_files": ["app/acceptance/test_cli.py"]}
UNIT = {"severity": "major", "description": "test_unit asserts nothing.",
        "required_remediation": "Fix it.", "affected_files": ["app/tests/test_cli.py"]}
PRODUCT = {"severity": "major", "description": "AC-9: cli.py prints the counts too.",
           "required_remediation": "Print only the top words.", "affected_files": ["app/cli.py"]}
KEPT_START = {"severity": "major", "description": "SR-6 not implemented: main.ts has no SIGTERM handler.",
              "required_remediation": "Register SIGTERM in main.ts."}
HANDLERS = {"severity": "major", "description": "SR-5: app.ts handlers have no try/catch.",
            "required_remediation": "Wrap them."}


def test_a_finding_about_the_locked_suite_is_made_minor_and_others_stay(tmp_path):
    _a_suite(tmp_path)
    out = workflow._findings_about_the_locked_suite_made_minor(_review(SUITE, UNIT, PRODUCT), str(tmp_path))
    assert [f.severity for f in out.findings] == ["minor", "major", "major"]
    assert "locked acceptance suite" in out.findings[0].description


def test_before_the_lock_it_stays(tmp_path):
    _a_suite(tmp_path, locked=False)
    out = workflow._findings_about_the_locked_suite_made_minor(_review(SUITE), str(tmp_path))
    assert out.findings[0].severity == "major"


def test_a_finding_about_the_kept_start_file_is_made_minor_and_a_product_finding_stays(tmp_path):
    _a_kept_start_file(tmp_path)
    out = workflow._findings_about_the_harness_s_files_made_minor(
        _review(KEPT_START, HANDLERS, category="security"), str(tmp_path))
    assert [f.severity for f in out.findings] == ["minor", "major"]
    assert "the harness's own" in out.findings[0].description


@pytest.mark.parametrize(("arrange", "finding", "category"), [
    (_a_suite, SUITE, "testing"),
    (_a_kept_start_file, KEPT_START, "security"),
], ids=["the locked suite", "the harness's kept start file"])
def test_the_milestone_review_acts_on_it_as_minor_and_does_not_send_the_sprint_back(
        tmp_path, monkeypatch, arrange, finding, category):
    arrange(tmp_path)

    plan = SimpleNamespace(selected_sprint_goal="Count words", milestone_scope=[], delegated_tasks=[])

    update = run_a_milestone_review(monkeypatch, tmp_path, review=_review(finding, category=category),
                                    milestone_plan=plan).update

    assert [f.severity for f in update["milestone_review"].findings] == ["minor"]
    assert update.get("stage") != "technical_lead", "no plan is sent back for a work order no revision can make"
