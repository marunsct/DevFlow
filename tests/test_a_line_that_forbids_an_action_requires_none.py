"""A line that forbids an action is never read as requiring it, and the brief's own prohibition outranks the run's
documents (LF.2251).

Measured on one run of a read-only command, every hidden test green: the brief says it "must never delete or change
anything itself", and the run's specification turned that into the criterion "AC-12 - Read-only: no product file
contains a delete, write, rename, move, truncate or chmod call". The final brief check read that list as the documents
requiring that a user can `delete` and `rename`, the last sprint was sent back and escalated, and the release was held
`not_deliverable` on "the brief has a requirement this run never built". The brief, the specification's criteria and
the gap are kept verbatim in `tests/captured/a-read-only-command-s-criteria-forbidding-delete-and-rename.json`.
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.analysis.integration_checks import _a_required_action_nothing_implements, _source_files
from app.graph.workflow import _a_brief_requirement_the_run_never_built

_CAPTURED = json.loads(
    (Path(__file__).parent / "captured" / "a-read-only-command-s-criteria-forbidding-delete-and-rename.json")
    .read_text(encoding="utf-8"))

#: The product: a scan that groups and sorts files, and changes none of them.
_A_SCAN = (
    "def sort_groups(groups):\n    return sorted(groups, key=lambda g: -g.wasted)\n\n"
    "def search_folder(folder):\n    return [p for p in folder.rglob('*') if p.is_file()]\n"
)


def _a_run(tmp_path: Path, brief: str, criteria: str, product: str = _A_SCAN) -> dict:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technical_specification.md").write_text(criteria, encoding="utf-8")
    (tmp_path / "dupes" / "dupes").mkdir(parents=True)
    (tmp_path / "dupes" / "dupes" / "scan.py").write_text(product)
    return {"document": SimpleNamespace(text=brief), "repository": SimpleNamespace(root_path=str(tmp_path))}


def test_the_measured_read_only_criterion_does_not_hold_the_last_sprint(tmp_path):
    state = _a_run(tmp_path, _CAPTURED["brief"], _CAPTURED["technical_specification_acceptance_criteria"])

    assert _a_brief_requirement_the_run_never_built(state) == ""


@pytest.mark.parametrize(
    "line",
    [
        "- AC-12 — Read-only: no product file contains a delete, write, rename, move, truncate or chmod call.",
        "- AC-4 — The tool never calls delete, rename or move on a scanned file.",
        "- AC-4 — Delete, rename and move calls are absent from every product file.",
        "- AC-4 — Read-only: delete and rename are not offered.",
    ],
    ids=["no file contains them", "it never calls them", "their calls are absent", "a read-only label"],
)
def test_a_criterion_that_forbids_actions_requires_none(tmp_path, line):
    root = Path(_a_run(tmp_path, "", f"## Acceptance Criteria\n{line}\n")["repository"].root_path)

    assert _a_required_action_nothing_implements(_source_files(root), root, "") == []


def test_an_action_the_brief_forbids_is_not_owed_whatever_the_documents_say(tmp_path):
    state = _a_run(tmp_path, "A tool that lists copies. It must never delete or change anything itself.\n",
                   "## Acceptance Criteria\n- Users can search, sort and delete duplicate groups.\n")

    assert _a_brief_requirement_the_run_never_built(state) == ""


class TestARealRequirementStillHoldsTheRun:
    def test_a_missing_action_the_brief_lists_is_reported(self, tmp_path):
        state = _a_run(tmp_path, "Users can add, edit and delete notes.\n", "## Acceptance Criteria\n- Notes.\n",
                       product="def add_note(n):\n    pass\n\ndef delete_note(n):\n    pass\n")

        found = _a_brief_requirement_the_run_never_built(state)

        assert "MUST FIX" in found and "`edit`" in found

    def test_an_action_the_brief_asks_for_and_limits_is_still_owed(self, tmp_path):
        state = _a_run(tmp_path, "Users can add, edit and delete notes. It must never delete a note unasked.\n",
                       "## Acceptance Criteria\n- Notes.\n",
                       product="def add_note(n):\n    pass\n\ndef edit_note(n):\n    pass\n")

        assert "`delete`" in _a_brief_requirement_the_run_never_built(state)

    @pytest.mark.parametrize(
        "line",
        [
            "- Read-only mode: admins can add, edit and delete records.",
            "- Users who cannot sign in can still add, edit and delete records.",
            "- Users can add, edit and delete records that are never shared.",
        ],
        ids=["a read-only mode beside a modal", "a negation far before the list", "a negation after the list"],
    )
    def test_a_requirement_beside_a_negation_is_still_one(self, tmp_path, line):
        root = Path(_a_run(tmp_path, "", f"## Acceptance Criteria\n{line}\n", product="x = 1\n")
                    ["repository"].root_path)

        found = "\n".join(_a_required_action_nothing_implements(_source_files(root), root, ""))

        assert "`add`" in found and "`edit`" in found and "`delete`" in found
