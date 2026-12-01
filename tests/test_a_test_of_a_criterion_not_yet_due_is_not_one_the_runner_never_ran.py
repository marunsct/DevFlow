"""A test the harness left out of this sprint's run on purpose is not one the runner cannot collect.

Measured on one run: the run is filtered to the criteria the sprint delivers, two tests of a later sprint's criterion
were written (rightly) in the same file and deselected, and the check for tests the runner never collects named both
as lost; five rounds of the suite's writers followed, and the run failed.
"""
from __future__ import annotations

from pathlib import Path

from app.acceptance import junit, sprint_scope, suite
from app.acceptance.criteria import number

BRIEF = "# Brief\n## Features\n- Add a note\n- Delete a note\n- Edit a note\n"

SPEC = """test('[AC-1] adds a note', async ({ page }) => {
  await page.goto('/');
});

test('[AC-2] deletes a note', async ({ page }) => {
  await page.goto('/');
});

test('[AC-3] edits a note', async ({ page }) => {
  await page.goto('/');
});
"""


def _suite(root: Path) -> None:
    (root / ".project-directory").write_text("notes\n")
    suite.save_criteria(root, number(BRIEF))
    spec = root / "notes" / "acceptance" / "notes.spec.js"
    spec.parent.mkdir(parents=True, exist_ok=True)
    spec.write_text(SPEC)


def _ran() -> suite.AcceptanceResult:
    return suite.AcceptanceResult(ran=True, exit_code=0, command="npm run test:acceptance",
                                  report=junit.Report(found=True, tests=[
                                      junit.TestResult(name="[AC-1] adds a note"),
                                      junit.TestResult(name="[AC-2] deletes a note")]))


def test_a_test_of_a_later_sprint_s_criterion_is_not_reported_as_never_run(tmp_path, monkeypatch) -> None:
    _suite(tmp_path)
    monkeypatch.setattr(sprint_scope, "not_yet_due", lambda root: ["AC-3"])

    assert suite.tests_the_runner_never_ran(tmp_path, _ran()) == []


def test_a_due_test_missing_from_the_report_is_still_named(tmp_path, monkeypatch) -> None:
    _suite(tmp_path)
    monkeypatch.setattr(sprint_scope, "not_yet_due", lambda root: [])

    (missing,) = suite.tests_the_runner_never_ran(tmp_path, _ran())

    assert "[AC-3] edits a note" in missing and "never ran it" in missing
