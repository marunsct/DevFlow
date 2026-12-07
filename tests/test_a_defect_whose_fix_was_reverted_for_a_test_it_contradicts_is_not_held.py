"""A defect whose fixes failed, one of them put back for breaking a unit test the tool-using fixer was never shown, is
sent on to that fixer and not left open for want of anything new (LF.2091, `THIRD_ATTEMPT_NEEDS_SOMETHING_NEW`).

Measured on two runs with the switch on: a probe's finding that a write took a required field of only spaces was
rewritten, and the rewrites were put back for the build's own unit test asserting such a value is stored as it is - a
test written from a design note the specification overrides. Two fixes failed with nothing else new, so the defect was
left open before the tool-using fixer, which can change a unit test that is out of date, ever had it; both runs shipped
not deliverable on that defect.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest
import the_fix_stage
from the_fix_stage import a_defect, a_state

from app.agents.specialists import SpecialistOutput

BLANK_TITLE = ("A write accepts a field the specification refuses empty: `POST /notes` with only spaces in `title` "
               "answered 201")
#: The build's own unit test that asserts the behaviour the finding replaces, as the fix guard names a broken test.
STORES_IT = "unit: notes-api › tests/notes.test.js › POST /notes with whitespace-only title stores it verbatim"
AN_ACCEPTANCE_TEST = "acceptance: notes.spec.js › [AC-2] a note can be listed"
BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


@pytest.fixture(autouse=True)
def _on(monkeypatch):
    monkeypatch.setenv("THIRD_ATTEMPT_NEEDS_SOMETHING_NEW", "on")


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t", *args], check=True,
                   capture_output=True)


def _a_workspace(root: Path) -> Path:
    """A small service committed as the fix finds it, its commit tagged `base` (what `before_a_fix` answers)."""
    (root / ".harness").mkdir(parents=True)
    (root / ".gitignore").write_text(".harness/\n")
    (root / "notes-api" / "src").mkdir(parents=True)
    (root / "notes-api" / "src" / "notes.js").write_text(
        "export function create(body) {\n  if (body.title === '') return 422;\n  return 201;\n}\n")
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "before the fix")
    _git(root, "tag", "base")
    return root


def _a_rewrite(root: Path):
    """The one-shot rewrite: it refuses a title of only spaces in the product's file, which is all it may write."""
    def rewrite(defect, **kwargs):
        path = root / "notes-api" / "src" / "notes.js"
        path.write_text(path.read_text().replace("body.title === ''", "!body.title.trim()"))
        return SpecialistOutput(changed_files=["notes-api/src/notes.js"])
    return rewrite


def _the_fix_guard(root: Path, broke: list[str]):
    """`engineering.after_a_fix` at its edge: what the fix broke is handed to `on_revert` while the fix is in the
    workspace, then the workspace is put back."""
    def measure(root_, base, stage, description, contested="", on_revert=None, repair_forward=None):
        if broke and on_revert is not None:
            on_revert(list(broke))
        _git(root, "reset", "-q", "--hard", "base")
        return list(broke)
    return measure


def _an_attempt(root: Path, broke: list[str] = ()):
    """One plan of the sprint: the probe raises the defect afresh, and the fix round's visit to it breaks `broke`.
    Its failed fixes are counted across plans, by the fix journal; what the stage did is returned."""
    state = a_state(root, a_defect(BLANK_TITLE, affected_files=["notes-api/src/notes.js"]))
    _, seen = the_fix_stage.run(root, state, fast=True, rewrite=_a_rewrite(root), measure=_the_fix_guard(root, list(broke)))
    return seen


def _a_rewrite_put_back_then_a_failed_fix(root: Path, broke: list[str]):
    """Two plans' fixes of the defect failed: the first plan's rewrite broke `broke` and was put back, the second's
    changed nothing that broke and left the defect failing."""
    assert _an_attempt(root, broke).events[:1] == ["rewrite"]
    assert _an_attempt(root).events[:1] == ["rewrite"]


def test_a_defect_whose_rewrite_broke_a_unit_test_goes_to_the_tool_using_fixer_shown_the_test_may_be_out_of_date(
        tmp_path):
    root = _a_workspace(tmp_path)
    _a_rewrite_put_back_then_a_failed_fix(root, [STORES_IT])

    seen = _an_attempt(root)

    assert seen.events.count("agent loop") == 1 and "rewrite" not in seen.events, "the tool-using fixer, not a rewrite"
    asked = seen.requests[-1]
    assert "whitespace-only title stores it verbatim" in asked
    assert "out of date" in asked, "told a unit test asserting what the defect replaces is changed, not kept"


def test_two_rewrites_put_back_for_one_unit_test_reach_the_tool_using_fixer_and_are_not_held(tmp_path):
    root = _a_workspace(tmp_path)
    _an_attempt(root, [STORES_IT])
    _an_attempt(root, [STORES_IT])

    seen = _an_attempt(root)

    assert "agent loop" in seen.events and "rewrite" not in seen.events


@pytest.mark.parametrize("its_own_broke", [[], [STORES_IT]],
                         ids=["it changed nothing that broke", "its own change was put back for the same test"])
def test_once_the_tool_using_fixer_has_failed_it_the_defect_is_held_as_before(tmp_path, its_own_broke):
    root = _a_workspace(tmp_path)
    _a_rewrite_put_back_then_a_failed_fix(root, [STORES_IT])
    assert "agent loop" in _an_attempt(root, its_own_broke).events

    seen = _an_attempt(root)

    assert seen.events == [], "no further fixer: nothing is new since the tool-using fixer had it"


@pytest.mark.parametrize("broke", [[], [AN_ACCEPTANCE_TEST]],
                         ids=["nothing put back", "put back for an acceptance test, never out of date"])
def test_without_a_unit_test_a_rewrite_broke_the_defect_is_held_as_before(tmp_path, broke):
    root = _a_workspace(tmp_path)
    _a_rewrite_put_back_then_a_failed_fix(root, broke)

    seen = _an_attempt(root)

    assert seen.events == []


def test_switched_off_the_next_fix_is_a_rewrite_as_before(tmp_path, monkeypatch):
    root = _a_workspace(tmp_path)
    monkeypatch.setenv("THIRD_ATTEMPT_NEEDS_SOMETHING_NEW", "off")
    _a_rewrite_put_back_then_a_failed_fix(root, [STORES_IT])

    seen = _an_attempt(root)

    assert seen.events[:1] == ["rewrite"]


def test_the_reason_the_harness_writes_avoids_the_product_words():
    from app.graph import what_a_revert_broke

    assert not BANNED.search(what_a_revert_broke.UNTRIED)


def test_the_effects_report_counts_a_defect_sent_to_the_tool_using_fixer_for_a_test_that_may_be_out_of_date(tmp_path):
    from app.graph import what_a_revert_broke

    root = _a_workspace(tmp_path)
    _a_rewrite_put_back_then_a_failed_fix(root, [STORES_IT])
    why = what_a_revert_broke.out_of_date_untried(root, a_defect(BLANK_TITLE))

    lines = what_a_revert_broke.effects_lines([{"kind": "defect", "event": "rewrite skipped", "detail": why}])

    assert "whitespace-only title stores it verbatim" in why
    assert [line.split()[0] for line in lines if "tool-using fixer" in line] == ["1"]
