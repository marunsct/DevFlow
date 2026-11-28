"""A fix that replaces unit tests its defect makes out of date is kept, though tests of later sprints fail beside them.

Measured on one run (a Python tasks API): the round-trip probe found that `POST /items` refused a long `title` with
422 - a limit the specification alone added, which the brief does not set. The fixer took the limit out and replaced
the two unit tests that asserted it (`test_create_item_title_too_long`, `test_title_too_long_raises_validation_error`)
with tests of the long title kept whole. The fix guard reverted it as having broken both, four times across two plans
of the sprint, until the sprint went to a person:

- LF.1704: the renamed test's name was looked up by name alone, and the test of the same name in another file -
  failing since an earlier sprint with "no such table: accounts" - was read as the renamed test failing now;
- LF.1705: tests replaced on purpose were forgiven only when every unit test passed after the fix, and 23 unit tests
  failed before it and after it (17 in a second copy of the tests, the rest of the next sprint's routes);
- LF.1706: each next fixer was told the renamed test failed with that other test's error, and to keep the tests
  passing - which no fix of the defect can do for a test that asserts the limit the defect says to take out;
- LF.1707: the kept candidate of the reverted fix was replayed on the product it had just been reverted on, and
  reverted again for the same two tests, in each plan.

The unit report is the run's own (`captured/pytest-junit-a-sprint-with-later-sprints-tests-failing-fastapi.xml`,
failure bodies cut to their messages).
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import ci
from app.acceptance import junit
from app.graph import engineering, kept_fix_candidates, what_a_revert_broke

CAPTURED = Path(__file__).parent / "captured" / "pytest-junit-a-sprint-with-later-sprints-tests-failing-fastapi.xml"
BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

RENAMED = {
    "pytest › tests.test_auth.TestItems › test_create_item_title_too_long":
        "pytest › tests.test_auth.TestItems › test_create_item_long_title_accepted",
    "pytest › tests.test_models.TestItemCreateRequest › test_title_too_long_raises_validation_error":
        "pytest › tests.test_models.TestItemCreateRequest › test_long_title_accepted",
}
#: The error of the same-named test in another file, failing before the fix and after it.
ANOTHER_FILE_S_ERROR = "no such table: accounts"
DEFECT = SimpleNamespace(
    description="A record does not read back as it was written or deleted: `POST /items` with a long text in each "
                "free-text field: `title` sent as 19599 characters over 400 lines was refused with 422",
    source="test round")


def _the_run_s_unit_tests() -> dict[str, str]:
    return ci.outcomes_of(junit.parse(CAPTURED.read_text(encoding="utf-8")).tests)


def _renamed(unit: dict[str, str], renames: dict[str, str] = RENAMED) -> dict[str, str]:
    return {renames.get(key, key): outcome for key, outcome in unit.items()}


def _measure(monkeypatch, before, after, reverted):
    monkeypatch.setattr(engineering, "ci_applies", lambda root: True)
    monkeypatch.setattr(engineering, "what_the_fix_did_to_the_install", lambda root, base: "")
    monkeypatch.setattr(ci, "load", lambda root, which: before)
    monkeypatch.setattr(ci, "take", lambda root, label: after)
    monkeypatch.setattr(ci, "revert_to", lambda root, base: reverted.append(base) or True)
    monkeypatch.setattr(ci, "save", lambda root, snapshot, **kw: None)
    monkeypatch.setattr(ci, "commit", lambda root, message: "c0ffee")


def _snapshot(unit: dict[str, str]) -> ci.Snapshot:
    return ci.Snapshot(label="s", unit_ran=True, acceptance_ran=True, unit=unit, acceptance={"[AC-12] creates": "passed"})


def test_the_measured_fix_is_kept_though_later_sprints_unit_tests_fail(monkeypatch):
    before = _the_run_s_unit_tests()
    assert before["pytest › tests.test___init__.TestItems › test_create_item_title_too_long"] == "failed"
    assert sum(1 for outcome in before.values() if outcome != "passed") == 23
    reverted: list[str] = []
    _measure(monkeypatch, _snapshot(before), _snapshot(_renamed(before)), reverted)

    broke = engineering.after_a_fix("/workspace", "abc1234", "defect_fix_1_0", "the long title is kept whole")

    assert broke == [] and reverted == []


def test_a_renamed_test_whose_name_another_failing_file_shares_alone_is_kept(monkeypatch):
    """LF.1704 alone: the renamed test's name is also a failing test's in another file, and everything else passes."""
    before = {
        "pytest › tests.test_auth.TestItems › test_create_item_title_too_long": "passed",
        "pytest › tests.test_auth.TestItems › test_list_items": "passed",
        "pytest › tests.test___init__.TestItems › test_create_item_title_too_long": "failed",
    }
    after = _renamed(before)
    reverted: list[str] = []
    _measure(monkeypatch, _snapshot(before), _snapshot(after), reverted)

    assert engineering.after_a_fix("/workspace", "abc1234", "defect_fix_1_0", "d") == [] and reverted == []


def test_a_test_of_an_older_keying_is_still_found_by_its_name():
    """The by-name reading stays for a key whose file no longer reports under that location at all."""
    before = ci.Snapshot(label="old", unit={f"test{ci.WHERE}adds": "passed"}, unit_ran=True)
    after = ci.Snapshot(label="new", unit={f"addTask{ci.WHERE}test{ci.WHERE}adds": "failed"}, unit_ran=True)

    assert ci.regressions(before, after) == [f"unit: test{ci.WHERE}adds"]


@pytest.mark.parametrize("failing", [
    "pytest › tests.test_main › test_create_item_long_title",  # passed before: a test the fix left asserting the limit
    "pytest › tests.test_models.TestItemCreateRequest › test_long_title_accepted",  # a renamed test failing as renamed
])
def test_a_fix_that_breaks_a_unit_test_beside_the_renames_is_still_reverted(monkeypatch, failing):
    before = _the_run_s_unit_tests()
    after = {**_renamed(before), failing: "failed"}
    reverted: list[str] = []
    _measure(monkeypatch, _snapshot(before), _snapshot(after), reverted)

    broke = engineering.after_a_fix("/workspace", "abc1234", "defect_fix_1_0", "d")

    assert reverted == ["abc1234"]
    assert "unit: pytest › tests.test_auth.TestItems › test_create_item_title_too_long" in broke


# --- what the next fixer is told -------------------------------------------------------------------------------------

def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t", *args], check=True,
                   capture_output=True)


def _a_workspace_after_the_fix(root: Path) -> tuple[Path, str]:
    """The run's project with its unit report after the fix on disk, the fix in the workspace; and its base."""
    (root / ".harness").mkdir(parents=True)
    (root / ".harness" / "stack-pack.json").write_text(json.dumps({"pack": "python-http-api", "project": "tasks-api"}))
    (root / ".gitignore").write_text(".harness/\ntasks-api/test-results/\n")
    models = root / "tasks-api" / "tasks_api" / "models.py"
    models.parent.mkdir(parents=True)
    models.write_text("class ItemCreateRequest(BaseModel):\n    title: str = Field(..., min_length=1, max_length=500)\n")
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "before the fix")
    base = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    models.write_text("class ItemCreateRequest(BaseModel):\n    title: str = Field(..., min_length=1)\n")
    report = (CAPTURED.read_text(encoding="utf-8")
              .replace('classname="tests.test_auth.TestItems" name="test_create_item_title_too_long"',
                       'classname="tests.test_auth.TestItems" name="test_create_item_long_title_accepted"'))
    (root / "tasks-api" / "test-results").mkdir()
    (root / "tasks-api" / "test-results" / "unit.xml").write_text(report, encoding="utf-8")
    return root, base


def test_the_next_fixer_reads_that_the_renamed_test_is_gone_not_another_file_s_error(tmp_path):
    root, base = _a_workspace_after_the_fix(tmp_path)
    broke = ["unit: pytest › tests.test_auth.TestItems › test_create_item_title_too_long"]

    what_a_revert_broke.record(root, base, DEFECT, "defect_fix_1_0", broke, made_by="agent", sprint=0)
    told = what_a_revert_broke.told(root, DEFECT)

    assert "test_create_item_title_too_long" in told
    assert ANOTHER_FILE_S_ERROR not in told
    assert "renamed or removed" in told and "Keep its name" in told


def test_the_next_fixer_is_told_a_unit_test_asserting_what_the_defect_replaces_is_out_of_date(tmp_path):
    root, base = _a_workspace_after_the_fix(tmp_path)
    broke = ["unit: pytest › tests.test_main › test_create_item_long_title"]

    what_a_revert_broke.record(root, base, DEFECT, "defect_fix_1_0", broke, made_by="agent", sprint=0)
    told = what_a_revert_broke.told(root, DEFECT)

    assert "Keep each of those tests passing" in told
    assert "out of date" in told and "keep its name" in told
    assert "A locked acceptance test is never out of date" in told


def test_a_revert_that_broke_only_locked_tests_is_not_told_a_test_may_be_out_of_date(tmp_path):
    root, base = _a_workspace_after_the_fix(tmp_path)

    what_a_revert_broke.record(root, base, DEFECT, "defect_fix_1_0", ["acceptance: test_items.py › [AC-12] creates"])
    told = what_a_revert_broke.told(root, DEFECT)

    assert "Keep each of those tests passing" in told and "out of date" not in told


@pytest.mark.parametrize("text", [what_a_revert_broke.OUT_OF_DATE, what_a_revert_broke.GONE])
def test_what_the_fixer_is_told_names_no_product_and_no_control(text):
    assert not BANNED.search(text)


# --- the kept candidate ------------------------------------------------------------------------------------------------

@pytest.fixture
def candidates_on(monkeypatch):
    monkeypatch.setenv("KEPT_FIX_CANDIDATES", "on")


def test_a_kept_fix_is_not_replayed_on_the_product_it_was_reverted_on(tmp_path, candidates_on):
    (tmp_path / "models.py").write_text("limit = 500\n")
    base = ci.commit(tmp_path, "base")
    (tmp_path / "models.py").write_text("limit = None\n")
    assert kept_fix_candidates.keep(tmp_path, base, DEFECT, "defect_fix_1_0", lambda: True, ["unit: a › b"])
    assert ci.revert_to(tmp_path, base)

    assert kept_fix_candidates.replayed(tmp_path, DEFECT, "defect_fix_2_0") is None
    assert (tmp_path / "models.py").read_text() == "limit = 500\n"
    assert kept_fix_candidates.held_for(tmp_path, DEFECT) is False


def test_a_kept_fix_is_replayed_once_the_product_has_moved_on(tmp_path, candidates_on):
    (tmp_path / "models.py").write_text("limit = 500\n")
    (tmp_path / "test_models.py").write_text("assert limit == 500\n")
    base = ci.commit(tmp_path, "base")
    (tmp_path / "models.py").write_text("limit = None\n")
    kept_fix_candidates.keep(tmp_path, base, DEFECT, "defect_fix_1_0", lambda: True, ["unit: a › b"])
    assert ci.revert_to(tmp_path, base)
    assert kept_fix_candidates.replayed(tmp_path, DEFECT, "defect_fix_2_0") is None
    (tmp_path / "test_models.py").write_text("assert limit is None\n")
    ci.commit(tmp_path, "the out-of-date test changed")

    assert kept_fix_candidates.held_for(tmp_path, DEFECT) is True
    answer = kept_fix_candidates.replayed(tmp_path, DEFECT, "defect_fix_3_0")

    assert answer is not None and answer.changed_files == ["models.py"]
    assert (tmp_path / "models.py").read_text() == "limit = None\n"
