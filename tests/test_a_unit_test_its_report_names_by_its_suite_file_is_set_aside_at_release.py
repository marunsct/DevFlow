"""A unit test whose report names its file as its suite and its class is found, marked skipped and set aside at release.

Measured on a page-with-a-service run: Vitest's JUnit report names a test's file twice, as the suite around it and as
its class (`tests/client/ui.test.js › tests/client/ui.test.js › save button feedback > ...`), and gives no `file`. The
set-aside took everything before the test's name as one path, found no file, and stood down at release; the two tests
the run had already set aside - one Vitest, one pytest, each in a file whose other tests pass - stayed in their files,
the CI file's unit step ran them and failed, and a product that passed every hidden test was refused. Each part of
where a test lives is now tried as a path in turn.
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
_PAGE_TEST = f"{_PROJECT}/tests/client/ui.test.js"
_SERVICE_TEST = f"{_PROJECT}/tests/test_main.py"
_PAGE_FAILING = "does not show Saved on validation failure"
_SERVICE_FAILING = "test_exception_handler_returns_generic_json"

_PAGE_BEFORE = """import { describe, it, expect } from 'vitest';

describe('save feedback', () => {
  it('shows Saved after a save', async () => {
    expect(1).toBe(1);
  });

  it('does not show Saved on validation failure', async () => {
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });
});
"""

_SERVICE_BEFORE = """from fastapi.testclient import TestClient


def test_health_endpoint(client: TestClient):
    assert client.get("/health").status_code == 200


def test_exception_handler_returns_generic_json(client: TestClient):
    assert client.get("/boom").status_code == 500
"""


def _a_page_with_a_service(tmp_path: Path) -> None:
    """A page with its own service: one Vitest file and one pytest file, its CI file, and a locked suite that passed."""
    pack = pack_named("fullstack-page-fastapi")
    contract.write(tmp_path, pack, _PROJECT, "Bookmarks")
    for path, source in ((_PAGE_TEST, _PAGE_BEFORE), (_SERVICE_TEST, _SERVICE_BEFORE)):
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(source)
    workflow = tmp_path / ".github" / "workflows" / f"{_PROJECT}.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text(ci_workflow(pack, _PROJECT, "Bookmarks"))
    suite.save_criteria(tmp_path, number("# Brief\n## Features\n- Save a bookmark\n"))
    spec = tmp_path / _PROJECT / "acceptance" / "save.spec.js"
    spec.parent.mkdir(parents=True)
    spec.write_text("test('[AC-1] saves', ()=>{});\n")
    suite.lock(tmp_path)
    (tmp_path / suite.RESULT_FILE).write_text(json.dumps({"ran": True, "passed": 47, "failed": 0}))
    (tmp_path / _PROJECT / "test-results").mkdir(parents=True)


class _NpmTest:
    """`npm test` running Vitest then pytest into one report, as their JUnit reporters write it; a skipped test skips."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.ran = 0

    def __call__(self, argv, category, working_directory):
        self.ran += 1
        page = (self.root / _PAGE_TEST).read_text()
        service = (self.root / _SERVICE_TEST).read_text()
        page_skipped = f"it.skip('{_PAGE_FAILING}'" in page
        service_skipped = "@pytest.mark.skip" in service
        page_case = "<skipped/>" if page_skipped else "<failure message='expected spy not to be called'/>"
        service_case = "<skipped/>" if service_skipped else "<failure message='assert 200 == 500'/>"
        file = "tests/client/ui.test.js"
        report = (
            f"<testsuites><testsuite name='{file}'>"
            f"<testcase classname='{file}' name='save feedback &gt; shows Saved after a save'/>"
            f"<testcase classname='{file}' name='save feedback &gt; {_PAGE_FAILING}'>{page_case}</testcase>"
            "</testsuite><testsuite name='pytest'>"
            "<testcase classname='tests.test_main' name='test_health_endpoint'/>"
            f"<testcase classname='tests.test_main' name='{_SERVICE_FAILING}'>{service_case}</testcase>"
            "</testsuite></testsuites>"
        )
        (self.root / _PROJECT / "test-results" / "unit.xml").write_text(report)
        passed = page_skipped and service_skipped
        return {"returncode": 0 if passed else 1, "stdout": "" if passed else "1 failed"}


@pytest.fixture
def quarantine_on(monkeypatch):
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")
    monkeypatch.setenv("MEASURE_ONCE", "off")


def test_both_failing_tests_are_marked_skipped_in_their_files_and_the_ci_run_passes(tmp_path, quarantine_on):
    _a_page_with_a_service(tmp_path)
    npm = _NpmTest(tmp_path)

    gaps = [g for g in stranger_replay.what_a_stranger_finds(tmp_path, runner=npm) if "the CI file's test command" in g]

    assert gaps == []
    assert npm.ran == 2
    assert f"it.skip('{_PAGE_FAILING}'" in (tmp_path / _PAGE_TEST).read_text()
    assert f"@pytest.mark.skip(reason=" in (tmp_path / _SERVICE_TEST).read_text()
    assert "it('shows Saved after a save'" in (tmp_path / _PAGE_TEST).read_text(), "the passing test still runs"
    notes = quarantine.release_note(tmp_path)
    assert len(notes) == 1 and _PAGE_TEST in notes[0] and _SERVICE_TEST in notes[0]
    assert not completion_verdict.is_blocking(notes[0])


def test_a_test_counted_by_its_suite_file_names_its_file_once_set_aside(tmp_path, quarantine_on):
    """The run's own count names the file too, where the measured record said none."""
    _a_page_with_a_service(tmp_path)
    key = f"tests/client/ui.test.js › tests/client/ui.test.js › save feedback > {_PAGE_FAILING}"
    outcomes = {key: "failed", "tests/client/ui.test.js › tests/client/ui.test.js › save feedback > "
                               "shows Saved after a save": "passed"}

    quarantine.after_a_green_measurement(tmp_path, outcomes, "state-one", _PROJECT)
    quarantine.after_a_green_measurement(tmp_path, outcomes, "state-two", _PROJECT)

    assert quarantine.set_aside(tmp_path)[key]["file"] == _PAGE_TEST
    assert (tmp_path / _PAGE_TEST).is_file(), "a file holding a passing test stays"


def test_a_test_set_aside_in_the_run_that_the_ci_run_still_fails_on_is_no_longer_claimed(tmp_path, quarantine_on):
    """Set aside in the run but left in its file, and not markable at release (its title twice): the CI file's step
    still runs it and fails, so the release does not say it was set aside; the replay's gap blocks."""
    _a_page_with_a_service(tmp_path)
    (tmp_path / _PAGE_TEST).write_text(_PAGE_BEFORE + f"it('{_PAGE_FAILING}', () => {{}});\n")
    (tmp_path / _SERVICE_TEST).write_text(_SERVICE_BEFORE.replace(
        f"def {_SERVICE_FAILING}", f"@pytest.mark.skip(reason='kept')\ndef {_SERVICE_FAILING}"))
    key = f"tests/client/ui.test.js › tests/client/ui.test.js › save feedback > {_PAGE_FAILING}"
    outcomes = {key: "failed", "tests/client/ui.test.js › tests/client/ui.test.js › save feedback > "
                               "shows Saved after a save": "passed"}
    quarantine.after_a_green_measurement(tmp_path, outcomes, "state-one", _PROJECT)
    quarantine.after_a_green_measurement(tmp_path, outcomes, "state-two", _PROJECT)
    npm = _NpmTest(tmp_path)

    gaps = [g for g in stranger_replay.what_a_stranger_finds(tmp_path, runner=npm) if "the CI file's test command" in g]

    assert len(gaps) == 1 and completion_verdict.is_blocking(gaps[0])
    assert npm.ran == 1
    assert not any(_PAGE_FAILING in note for note in quarantine.release_note(tmp_path))
