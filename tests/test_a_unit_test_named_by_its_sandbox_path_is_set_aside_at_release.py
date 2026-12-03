"""A unit test whose report names its file by the sandbox's path is still found, and set aside at release.

Measured on a web run: Node's JUnit reporter wrote each test's file as the command's container saw it
(`/workspace/<project>/tests/main.test.js`). At release the CI file's unit step failed on one test of a file whose
other tests passed, beside a locked suite that passed in full; the set-aside looked for that path inside the worker's
workspace, found no file, and set nothing aside. The product, right on every hidden test, was refused for a test that
asserted a serialisation no browser produces. The sandbox's mount is the workspace's root, so such a path is the
workspace's file.

A path outside the mount that names no file of the workspace still sets nothing aside.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app import completion_verdict
from app.acceptance import stranger_replay, suite
from app.acceptance.criteria import number
from app.graph import unit_test_quarantine as quarantine
from app.stacks import contract, pack_named
from app.stacks.release import ci_workflow

_PROJECT = "bookmarks"
_MAIN_TEST = f"{_PROJECT}/tests/main.test.js"
_FAILING = "shows a title as typed"
_SAID = "Expected values to be strictly equal"

_JS_BEFORE = """import { describe, it } from 'node:test';
import assert from 'node:assert/strict';

describe('rendering', () => {
  it('shows a title as typed', () => {
    assert.strictEqual(render('<b>'), '&lt;b&gt;');
  });

  it('shows a tag as typed', () => {
    assert.strictEqual(render('x'), 'x');
  });
});
"""


def _a_node_web_project(tmp_path: Path) -> None:
    """A Node web project with its CI file, one unit test file of two tests and a locked suite that passed in full."""
    pack = pack_named("fullstack-node")
    contract.write(tmp_path, pack, _PROJECT, "Bookmarks")
    (tmp_path / _MAIN_TEST).parent.mkdir(parents=True)
    (tmp_path / _MAIN_TEST).write_text(_JS_BEFORE)
    workflow = tmp_path / ".github" / "workflows" / f"{_PROJECT}.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text(ci_workflow(pack, _PROJECT, "Bookmarks"))
    suite.save_criteria(tmp_path, number("# Brief\n## Features\n- Save a bookmark\n"))
    spec = tmp_path / _PROJECT / "acceptance" / "save.spec.js"
    spec.parent.mkdir(parents=True)
    spec.write_text("test('[AC-1] saves', ()=>{});\n")
    suite.lock(tmp_path)
    (tmp_path / suite.RESULT_FILE).write_text(json.dumps({"ran": True, "passed": 3, "failed": 0}))
    (tmp_path / _PROJECT / "test-results").mkdir(parents=True)


class _NodeTest:
    """`npm test` as Node's runner reports it: each test's file as the sandbox sees it; a test under `it.skip` skips."""

    def __init__(self, root: Path, where: str) -> None:
        self.root, self.where = root, where
        self.ran = 0

    def __call__(self, argv, category, working_directory):
        self.ran += 1
        skipped = f"it.skip('{_FAILING}'" in (self.root / _MAIN_TEST).read_text()
        failing = "<skipped/>" if skipped else f"<failure message='{_SAID}'>{_SAID}</failure>"
        cases = (f"<testcase name='{_FAILING}' classname='rendering' file='{self.where}'>{failing}</testcase>"
                 f"<testcase name='shows a tag as typed' classname='rendering' file='{self.where}'/>")
        (self.root / _PROJECT / "test-results" / "unit.xml").write_text(f"<testsuites>{cases}</testsuites>")
        return {"returncode": 0 if skipped else 1, "stdout": "fail 1"}


def _the_ci_run_s(gaps: list[str]) -> list[str]:
    return [gap for gap in gaps if "the CI file's test command" in gap]


@pytest.fixture
def quarantine_on(monkeypatch):
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")
    monkeypatch.setenv("MEASURE_ONCE", "off")


def test_a_failing_test_its_report_names_by_the_sandbox_s_path_is_marked_skipped_and_the_ci_run_passes(
        tmp_path, quarantine_on):
    _a_node_web_project(tmp_path)
    node = _NodeTest(tmp_path, f"/workspace/{_MAIN_TEST}")

    gaps = _the_ci_run_s(stranger_replay.what_a_stranger_finds(tmp_path, runner=node))

    assert gaps == []
    assert node.ran == 2
    assert (tmp_path / _MAIN_TEST).read_text() == _JS_BEFORE.replace(f"it('{_FAILING}'", f"it.skip('{_FAILING}'")
    notes = quarantine.release_note(tmp_path)
    assert len(notes) == 1 and _FAILING in notes[0] and _MAIN_TEST in notes[0] and _SAID in notes[0]
    assert not completion_verdict.is_blocking(notes[0])


@pytest.mark.parametrize("where", [
    f"/elsewhere/{_MAIN_TEST}",  # not under the sandbox's mount
    f"/workspace/{_PROJECT}/tests/other.test.js",  # under it, but no such file
    f"/workspace/../{_MAIN_TEST}",  # out of the mount
])
def test_a_report_path_that_names_no_file_of_the_workspace_sets_nothing_aside(tmp_path, quarantine_on, where):
    _a_node_web_project(tmp_path)
    node = _NodeTest(tmp_path, where)

    gaps = _the_ci_run_s(stranger_replay.what_a_stranger_finds(tmp_path, runner=node))

    assert len(gaps) == 1 and completion_verdict.is_blocking(gaps[0])
    assert node.ran == 1
    assert (tmp_path / _MAIN_TEST).read_text() == _JS_BEFORE
    assert quarantine.release_note(tmp_path) == []


def test_a_test_counted_beside_a_green_suite_by_its_sandbox_path_moves_its_file_once_set_aside(tmp_path,
                                                                                                quarantine_on):
    """The sprint's own count finds the file the same way: a file whose every test failed twice is moved."""
    _a_node_web_project(tmp_path)
    key = f"/workspace/{_MAIN_TEST} › {_FAILING}"
    outcomes = {key: "failed"}

    quarantine.after_a_green_measurement(tmp_path, outcomes, "state-one", _PROJECT)
    still = quarantine.after_a_green_measurement(tmp_path, outcomes, "state-two", _PROJECT)

    assert still == []
    assert quarantine.set_aside(tmp_path)[key]["file"] == _MAIN_TEST
    assert (tmp_path / quarantine.FOLDER / _MAIN_TEST).is_file()
    assert not (tmp_path / _MAIN_TEST).exists()

