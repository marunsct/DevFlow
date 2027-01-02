"""A unit test that still fails on the product about to ship gets one fix, and is named first when it still fails.

Measured over 156 runs: 4 of the 12 that shipped a truly failing unit test lost a hidden test, against 11 of the other
144. Two of those tests named the behaviour the product got wrong; both had been set aside beside a green locked suite,
no fixer was asked, and the release called them a cut, below a page of remarks.

The workspaces here are real files under git; the model (its replies) and the sandbox (the project's unit command, run
with this interpreter's pytest) are the edges stubbed.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage

from app import completion_verdict, delivery_notes
from app.graph import release_with_failing_unit_tests
from app.graph import unit_test_quarantine as quarantine
from app.stacks import contract, pack_named

PROJECT = "notes-api"
CODE, TEST = f"{PROJECT}/notes_api/main.py", f"{PROJECT}/tests/test_main.py"
BRIEF = "Notes are merged when their titles differ only in case."
BANNED = re.compile(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

#: The product is wrong: the brief merges titles that differ only in case.
WRONG = '''\
def titles(notes):
    return sorted(set(notes))


def count(notes):
    return len(notes)
'''
RIGHT = WRONG.replace("sorted(set(notes))", "sorted({n.lower() for n in notes})")
BREAKS_COUNT = RIGHT.replace("return len(notes)", "return 0")

TESTS = '''\
from notes_api.main import count, titles


def test_merges_titles_that_differ_in_case():
    assert titles(["A", "a"]) == ["a"]


def test_counts_every_note():
    assert count(["a", "b"]) == 2
'''
MERGES_ONLY = TESTS.split("\n\ndef test_counts")[0].replace("count, ", "") + "\n"
#: The test is wrong: nothing asks for a count of distinct notes.
WRONG_TEST = TESTS.replace('count(["a", "b"]) == 2', 'count(["a", "a"]) == 1')
SKIPPED = WRONG_TEST.replace("def test_counts", 'import pytest\n\n\n@pytest.mark.skip(reason="no")\ndef test_counts')


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=root, check=True,
                          capture_output=True, text=True).stdout


def _a_workspace(root: Path, product: str, tests: str) -> None:
    contract.write(root, pack_named("python-http-api"), PROJECT, "Notes")
    (root / ".project-directory").write_text(f"{PROJECT}\n")
    for path, text in {f"{PROJECT}/notes_api/__init__.py": "", CODE: product, TEST: tests,
                       ".gitignore": "test-results/\n.harness/\n__pycache__/\n"}.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text)
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "built")


@pytest.fixture(autouse=True)
def _edges(monkeypatch):
    def sandbox(root):
        def run(command, purpose, project):
            argv = [sys.executable if str(part).endswith("bin/python") else str(part) for part in command]
            done = subprocess.run([*argv, "-p", "no:cacheprovider"], cwd=Path(root) / project, capture_output=True,
                                  text=True, timeout=120,
                                  env={**os.environ, "PYTHONPATH": str(Path(root) / project),
                                       "PYTHONDONTWRITEBYTECODE": "1"})
            return {"returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr}
        return run

    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")
    monkeypatch.setenv("RELEASE_WITH_FAILING_UNIT_TESTS", "on")
    monkeypatch.setattr("app.stacks.scaffold.sandbox_runner", sandbox)


class _Model:
    """Answers each request with the next of `replies`, the last for every later one."""

    def __init__(self, *replies: str) -> None:
        self.replies, self.asked = list(replies), []

    def invoke(self, messages, **_):
        self.asked.append("\n".join(str(m.content) for m in messages))
        return AIMessage(content=self.replies.pop(0) if len(self.replies) > 1 else self.replies[0])


def _file(text: str) -> str:
    return f"```python\n{text}```"


CHANGE_THE_PRODUCT = f"Change instead: {CODE}"


def _release_once(root: Path, model) -> list[str]:
    """The unit tests still failing once the release gave each its one fix, set aside or not."""
    from app.graph import delivery, unit_test_one_fix

    state = {"repository": SimpleNamespace(root_path=str(root)), "document": SimpleNamespace(text=BRIEF)}
    return unit_test_one_fix.each_once(
        state, SimpleNamespace(judgement_model=None, model=model), root, delivery._unit_tests_failing(str(root)),
        lambda: delivery._unit_tests_failing(str(root)))


def _set_aside(root: Path, *, moved: bool) -> None:
    """The failing tests set aside beside a green locked suite, as two measurements of the product do it."""
    from app import ci

    ci.unit_failures(root)
    outcomes, _ = ci.unit_outcomes_in_the_pack_s_report(root)
    for state in ("one", "two"):
        quarantine.after_a_green_measurement(root, outcomes, state, PROJECT)
    assert quarantine.set_aside(root) and (root / TEST).exists() is not moved


def test_a_right_test_gets_the_product_corrected(tmp_path):
    _a_workspace(tmp_path, WRONG, TESTS)

    assert _release_once(tmp_path, _Model(CHANGE_THE_PRODUCT, _file(RIGHT))) == []
    assert (tmp_path / CODE).read_text() == RIGHT
    assert (tmp_path / TEST).read_text() == TESTS


def test_a_test_set_aside_in_its_file_gets_its_fix_too(tmp_path):
    _a_workspace(tmp_path, WRONG, TESTS)
    _set_aside(tmp_path, moved=False)

    assert _release_once(tmp_path, _Model(CHANGE_THE_PRODUCT, _file(RIGHT))) == []
    quarantine.withdraw_what_passes(tmp_path)
    assert quarantine.release_note(tmp_path) == []


def test_a_test_moved_out_of_its_folder_is_brought_back_and_fixed(tmp_path):
    _a_workspace(tmp_path, WRONG, MERGES_ONLY)
    (tmp_path / f"{PROJECT}/tests/test_other.py").write_text("def test_other():\n    assert True\n")
    _set_aside(tmp_path, moved=True)

    assert _release_once(tmp_path, _Model(CHANGE_THE_PRODUCT, _file(RIGHT))) == []
    assert (tmp_path / TEST).read_text() == MERGES_ONLY
    quarantine.withdraw_what_passes(tmp_path)
    assert quarantine.release_note(tmp_path) == []


def test_a_moved_test_whose_fix_did_not_hold_goes_out_again_and_is_still_named(tmp_path):
    _a_workspace(tmp_path, WRONG, MERGES_ONLY)
    (tmp_path / f"{PROJECT}/tests/test_other.py").write_text("def test_other():\n    assert True\n")
    _set_aside(tmp_path, moved=True)

    assert _release_once(tmp_path, _Model(CHANGE_THE_PRODUCT, _file(WRONG + "\n\nX = 1\n"))) == []
    assert not (tmp_path / TEST).exists()
    assert (tmp_path / CODE).read_text() == WRONG
    (note,) = quarantine.release_note(tmp_path)
    assert "test_merges_titles_that_differ_in_case" in note
    assert completion_verdict.verdict([note]) == "delivered_with_known_defects"


def test_a_wrong_test_is_corrected_and_the_release_says_the_test_was_changed(tmp_path):
    from app.graph import unit_test_one_fix

    _a_workspace(tmp_path, RIGHT, WRONG_TEST)

    assert _release_once(tmp_path, _Model(_file(TESTS))) == []
    assert (tmp_path / CODE).read_text() == RIGHT
    (note,) = unit_test_one_fix.at_release(tmp_path)
    assert TEST in note and "test_counts_every_note" in note and "not the product" in note
    assert completion_verdict.verdict([note]) == "delivered"


@pytest.mark.parametrize("product, tests, replies", [
    (WRONG, TESTS, [CHANGE_THE_PRODUCT, _file(BREAKS_COUNT)]),
    (RIGHT, WRONG_TEST, [_file(SKIPPED)]),
    (RIGHT, WRONG_TEST, [_file(MERGES_ONLY)]),
], ids=["a-passing-test-broken", "the-test-skipped", "the-test-removed"])
def test_a_change_that_is_no_fix_is_put_back_and_the_test_still_fails(tmp_path, product, tests, replies):
    _a_workspace(tmp_path, product, tests)

    (still,) = _release_once(tmp_path, _Model(*replies))

    assert "test_merges" in still or "test_counts" in still
    assert (tmp_path / CODE).read_text() == product
    assert (tmp_path / TEST).read_text() == tests


def test_a_right_correction_stays_though_its_own_test_then_stops_at_a_mistake_of_its_own(tmp_path):
    """One test held a right assertion and a wrong one: the corrected product was put back for it and shipped wrong."""
    both = TESTS.replace('titles(["A", "a"]) == ["a"]', 'titles(["A", "a"]) == ["a"]\n    assert titles(["b"]) == []')
    _a_workspace(tmp_path, WRONG, both)
    other = tmp_path / PROJECT / "tests/test_titles.py"
    other.write_text(MERGES_ONLY.replace("test_merges_titles_that_differ_in_case", "test_case_makes_no_second_title"))
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "a second test file")

    still = _release_once(tmp_path, _Model(CHANGE_THE_PRODUCT, _file(RIGHT)))

    assert (tmp_path / CODE).read_text() == RIGHT
    assert [key.rsplit(" ", 1)[-1] for key in still] == ["test_merges_titles_that_differ_in_case"]


def test_what_was_put_back_says_why(tmp_path):
    from app.graph import unit_test_one_fix

    _a_workspace(tmp_path, WRONG, TESTS)
    _release_once(tmp_path, _Model(CHANGE_THE_PRODUCT, _file(WRONG + "\n# no change that matters\n")))

    (entry,) = json.loads((tmp_path / unit_test_one_fix.STORE).read_text()).values()
    assert entry["outcome"] == unit_test_one_fix.PUT_BACK and "did not fall" in entry["why"]


def test_a_failing_test_is_given_one_fix_in_a_run_not_one_at_every_release(tmp_path):
    _a_workspace(tmp_path, WRONG, TESTS)
    _release_once(tmp_path, _Model(_file(TESTS)))
    again = _Model(CHANGE_THE_PRODUCT, _file(RIGHT))

    (still,) = _release_once(tmp_path, again)

    assert again.asked == [] and "test_merges" in still


def test_an_error_raised_in_the_product_leaves_no_way_to_change_the_test(tmp_path):
    raises = WRONG.replace("return sorted(set(notes))", 'raise KeyError("notes")')
    _a_workspace(tmp_path, raises, TESTS)

    _release_once(tmp_path, _Model(f"Change instead: {TEST}", _file("def test_nothing():\n    assert True\n")))

    assert (tmp_path / TEST).read_text() == TESTS


def test_the_fixer_is_told_either_side_may_be_wrong_and_is_shown_the_brief_and_the_product(tmp_path):
    _a_workspace(tmp_path, WRONG, TESTS)
    model = _Model(_file(TESTS))

    _release_once(tmp_path, model)

    asked = model.asked[0]
    assert "Either side may be wrong" in asked and "Never remove, skip or weaken a test" in asked
    assert BRIEF in asked and "return sorted(set(notes))" in asked


@pytest.mark.parametrize("why", ["", "the error is raised in `a`"])
def test_what_the_fixer_is_told_names_no_banned_word(why):
    from app.graph.unit_test_one_fix import the_defect

    defect = the_defect("a", "b", brief="c", the_product_s=why, product={"d": "e"})
    assert not BANNED.search(" ".join([defect.description, defect.expected_behavior]))


def test_a_set_aside_test_the_product_no_longer_holds_is_said_apart_and_decides_nothing(tmp_path):
    from app import ci

    _a_workspace(tmp_path, WRONG, TESTS)
    _set_aside(tmp_path, moved=False)
    (tmp_path / TEST).write_text(TESTS.replace("def test_merges", "def test_lists").replace('== ["a"]', '== ["A", "a"]'))
    assert ci.unit_failures(tmp_path) == []

    quarantine.withdraw_what_passes(tmp_path)

    (note,) = quarantine.release_note(tmp_path)
    assert "test_merges_titles_that_differ_in_case" in note
    assert completion_verdict.verdict([note]) == "delivered"


def test_a_set_aside_test_that_still_fails_in_its_file_stays_a_known_defect(tmp_path):
    from app import ci

    _a_workspace(tmp_path, WRONG, TESTS)
    _set_aside(tmp_path, moved=False)
    ci.unit_failures(tmp_path)

    quarantine.withdraw_what_passes(tmp_path)

    assert completion_verdict.verdict(quarantine.release_note(tmp_path)) == "delivered_with_known_defects"


# --- the release --------------------------------------------------------------------------------------------------


def _released(monkeypatch, root: Path, model, **state) -> dict:
    """The release of a product whose locked suite passes, up to the decision it records: the update so far."""
    from app.graph import delivery

    monkeypatch.setattr("app.graph.engineering.before_a_fix", lambda _root, _stage: _git(root, "rev-parse", "HEAD").strip())
    monkeypatch.setattr("app.graph.engineering.after_a_fix", lambda *_args, **_more: [])
    green = SimpleNamespace(failing=lambda: [], summary=lambda: "17 passed", ran=True)
    monkeypatch.setattr(delivery.suite, "is_locked", lambda _root: True)
    monkeypatch.setattr(delivery.suite, "run", lambda _root, **_: green)
    monkeypatch.setattr(delivery.suite, "vacuous_green", lambda _root, _result: [])
    return _decided(monkeypatch, root, model, **state)


def _decided(monkeypatch, root: Path, model, **state) -> dict:
    from app.graph import delivery

    recorded: dict = {}

    class _Decided(Exception):
        pass

    def record(_state, update, **kwargs):
        recorded.update(kwargs, gaps=update.get("completion_gaps"))
        raise _Decided

    monkeypatch.setattr("app.decisions.record_decision", record)
    with pytest.raises(_Decided):
        delivery.release({"repository": SimpleNamespace(root_path=str(root)), **state}, {"configurable": {}},
                         SimpleNamespace(judgement_model=None, model=model))
    return recorded


def test_the_release_has_the_product_corrected_instead_of_holding_it_back_for_the_failing_test(tmp_path, monkeypatch):
    # No suite is locked here, so the fix is measured by the project's own unit tests, and nothing is stubbed.
    _a_workspace(tmp_path, WRONG, TESTS)

    recorded = _decided(monkeypatch, tmp_path, _Model(CHANGE_THE_PRODUCT, _file(RIGHT)))

    # Held for the README this workspace lacks, no longer for its unit test.
    assert recorded["decision"] != "fix the failing criteria first"
    assert (tmp_path / CODE).read_text() == RIGHT


def test_a_test_that_still_fails_after_its_fix_is_the_first_thing_the_release_says(tmp_path, monkeypatch):
    _a_workspace(tmp_path, WRONG, TESTS)

    recorded = _released(monkeypatch, tmp_path, _Model(_file(TESTS)), release_attempts=2,
                         work_order_problems=["a note of the plan"])

    first = recorded["gaps"][0]
    assert "test_merges_titles_that_differ_in_case" in first and "assert" in first
    assert len(recorded["gaps"]) > 1
    assert completion_verdict.verdict([first]) == "delivered_with_known_defects"
    assert first in recorded["rationale"].split("known defects")[1]


def test_a_failing_unit_test_is_shown_before_every_other_known_defect_and_cut():
    failing = release_with_failing_unit_tests.gap(["test_merges"], {"test_merges": "assert 2 == 1"})
    cut = "AC-2 ships deferred, unproven by the suite: its fixes ran out"

    shown = delivery_notes.capped([cut, failing, "The sprint plan is the harness's own"])["shown"]

    assert shown == [failing, cut] and "assert 2 == 1" in failing


def test_the_record_of_a_fix_says_which_side_was_changed(tmp_path):
    from app.graph import unit_test_one_fix

    _a_workspace(tmp_path, WRONG, TESTS)
    _release_once(tmp_path, _Model(CHANGE_THE_PRODUCT, _file(RIGHT)))

    (entry,) = json.loads((tmp_path / unit_test_one_fix.STORE).read_text()).values()
    assert entry["changed"] == [CODE]
    assert unit_test_one_fix.at_release(tmp_path) == []
