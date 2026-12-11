"""A revision milestone that answers a review's finding states no requirement, and neither do the lines it cites.

Measured on one run of a read-only one-file summary command. Every hidden test passed and every edge held, and the
run still finished `not_deliverable`: its final check reported "The last sprint was accepted, but the brief has a
requirement this run never built ... This project's own documents require that a user can `edit` ... `rename`",
although the brief never asks for either.

Three lines of the run's own documents fed it, each a different shape:

- the sprint plan's file plan, under a sprint heading ending "every acceptance criterion": "- `.../acceptance/
  conftest.py` - SETUP-OWNED, listed so no product step tries to create or edit them" - a list whose doer is "no" one;
- the revision milestone answering the review that quoted that line: "Revision milestone responding to the review's
  two MUST FIX items claiming the project's documents require that a user can edit/rename files" - a reply to a
  finding, in the check's own words paraphrased;
- the same milestone's evidence: "docs/product_intake.md contains no occurrence of edit, rename or mutate as a
  capability; ... the locked acceptance suite (AC-1..AC-9 ...)" - read as a criterion only through the suite's name.

This is the loop `_DOCUMENTS_THAT_STATE_REQUIREMENTS` describes - a review's complaint becoming the next round's
requirement - re-entering through the milestone that quotes the complaint. The fixture is the run's documents
verbatim (its 179 kB technical specification left out: it names neither action as a requirement), its product, and
the brief it was given.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from app.analysis.integration_checks import (
    _a_required_action_nothing_implements,
    _actions_required_in,
    _actions_the_documents_require,
    _source_files,
)

CAPTURED = Path(__file__).parent / "captured" / "a-revision-milestone-answering-a-review-s-edit-rename-finding"
BRIEF = (CAPTURED / "brief.md").read_text()


def _line(document: str, starts_with: str) -> str:
    return next(line for line in (CAPTURED / "docs" / document).read_text().splitlines() if line.startswith(starts_with))


#: The three lines, verbatim, each under the heading it sat under.
THE_FILE_PLAN_LINE = "### Sprint 1: Deliver it: every acceptance criterion\n" + _line(
    "sprint_plan.md", "- `csvsum-project/pytest.ini`"
)
THE_REPLY_LINE = "## Milestone scope\n" + _line("milestone_plan.md", "- Revision milestone responding")
THE_EVIDENCE_LINE = "## Integration notes\n" + _line("milestone_plan.md", "- Evidence from the operator's brief")


@pytest.fixture
def the_run(tmp_path):
    shutil.copytree(CAPTURED / "docs", tmp_path / "docs")
    shutil.copytree(CAPTURED / "csvsum-project", tmp_path / "csvsum-project")
    return tmp_path


class TestTheMeasuredRun:
    def test_its_documents_require_no_action(self, the_run):
        assert _actions_the_documents_require(the_run) == {}

    def test_its_last_check_finds_nothing_unbuilt(self, the_run):
        assert _a_required_action_nothing_implements(_source_files(the_run), the_run, BRIEF) == []

    @pytest.mark.parametrize(
        "text",
        [THE_FILE_PLAN_LINE, THE_REPLY_LINE, THE_EVIDENCE_LINE],
        ids=["no-one-is-the-doer", "a-reply-to-a-review", "the-suite-is-not-a-criterion"],
    )
    def test_each_line_states_no_requirement(self, text):
        assert _actions_required_in(text + "\n", {}) == {}


class TestARealRequirementStillBreaks:
    def test_a_milestone_that_plans_editing_is_still_read(self, the_run):
        plan = the_run / "docs" / "milestone_plan.md"
        plan.write_text("## Milestone scope\n- Users can edit and rename a saved summary.\n" + plan.read_text())

        problems = _a_required_action_nothing_implements(_source_files(the_run), the_run, BRIEF)

        assert any("`edit`" in problem for problem in problems), problems
        assert any("`rename`" in problem for problem in problems), problems

    def test_a_requirement_before_a_no_one_clause_survives(self):
        line = "- Acceptance: users can add, edit and delete their own notes; no user may edit or delete another's.\n"

        assert {"add", "edit", "delete"} <= set(_actions_required_in(line, {}))

    def test_a_line_naming_criteria_beside_the_suite_still_counts(self):
        line = "- The acceptance suite pins these criteria: add, edit and delete a note.\n"

        assert {"add", "edit", "delete"} <= set(_actions_required_in(line, {}))

    def test_a_line_naming_acceptance_itself_still_counts(self):
        assert {"add", "edit"} <= set(_actions_required_in("- Acceptance: add and edit a note.\n", {}))
