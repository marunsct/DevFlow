"""A unit run that ended with no report is measured again at release, and one stopped from outside is not a failure.

Measured on a service run: the containers were stopped while the unit tests ran. The output ended partway with no
report, was kept under the product's fingerprint, and both release decisions two hours later read it: "the unit tests
did not compile or start", not deliverable. All 75 tests of the shipped product passed.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app import ci, completion_verdict
from app.acceptance import stranger_replay, suite, unmeasured
from app.acceptance.criteria import number
from app.graph import delivery
from app.stacks import pack_named
from app.stacks import scaffold as scaffolding
from app.stacks.scaffold import scaffold
from app.tools.version_control import initialise_repository

PACK = pack_named("browser-javascript")
PASSES = "<testsuites><testsuite><testcase name='adds'/></testsuite></testsuites>"
CUT_SHORT = {"returncode": "137", "stdout": "..........", "stderr": ""}
DOES_NOT_START = {"returncode": "1", "stdout": "", "stderr": "Cannot load the configuration"}


class Runner:
    """Answers each run of the unit command with the next of `answers`; None is a run that passes with its report."""

    def __init__(self, root, *answers):
        self.root, self.answers, self.unit_runs = root, list(answers), 0

    def __call__(self, argv, category, working_directory):
        if category == "test":
            unit = list(argv) == PACK.commands(working_directory)["unit_test"]
            self.unit_runs += unit
            answer = self.answers.pop(0) if unit and self.answers else None
            if answer is not None:
                return dict(answer)
            target = self.root / working_directory / (PACK.unit_report if unit else PACK.acceptance_report)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(PASSES)
        return {"returncode": "0", "stdout": "", "stderr": ""}


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("MEASURE_ONCE", "on")
    monkeypatch.setattr(unmeasured, "RETRY_AFTER_SECONDS", 0.0)
    initialise_repository(tmp_path)
    assert scaffold(tmp_path, PACK, "notes", "Notes", run=Runner(tmp_path)).ok
    suite.save_criteria(tmp_path, number("# Brief\n## Features\n- Add a note\n"))

    def answering(*answers):
        runner = Runner(tmp_path, *answers)
        monkeypatch.setattr(scaffolding, "sandbox_runner", lambda root, **kw: runner)
        return runner

    return SimpleNamespace(root=tmp_path, answering=answering)


def _kept_without_a_report(root):
    command = PACK.commands("notes")["unit_test"]
    ci.keep_the_unit_run(root, command, False, "..........", {ci.UNIT_TESTS_DID_NOT_RUN: "failed"}, False)


def test_the_release_does_not_judge_the_product_on_a_kept_run_that_wrote_no_report(workspace):
    _kept_without_a_report(workspace.root)
    runner = workspace.answering()
    assert delivery._unit_tests_failing(str(workspace.root)) == []
    assert runner.unit_runs == 1


def test_unit_tests_that_do_not_start_when_measured_again_are_still_failing(workspace):
    _kept_without_a_report(workspace.root)
    workspace.answering(DOES_NOT_START)
    assert delivery._unit_tests_failing(str(workspace.root)) == [ci.UNIT_TESTS_DID_NOT_RUN]


def test_a_unit_run_stopped_from_outside_is_run_once_more(workspace):
    runner = workspace.answering(CUT_SHORT)
    assert ci.unit_failures(workspace.root, runner) == []
    assert runner.unit_runs == 2


def test_a_unit_run_stopped_from_outside_twice_is_said_to_be_not_checked_and_does_not_block(workspace):
    workspace.answering(CUT_SHORT, CUT_SHORT)
    assert delivery._unit_tests_failing(str(workspace.root)) == []
    (said,) = delivery._unit_tests_not_checked(str(workspace.root))
    assert said.startswith("Not checked: the project's own unit tests could not be run at release")
    assert "exit 137" in said and not completion_verdict.is_blocking(said)


def test_a_run_the_harness_ended_at_its_own_memory_limit_is_still_the_product_s(workspace):
    ended = {**CUT_SHORT, "error": "Command stopped: its processes together were using 900 MB"}
    assert ci.unit_failures(workspace.root, workspace.answering(ended, ended)) == [ci.UNIT_TESTS_DID_NOT_RUN]


def _a_ci_file(root):
    workflow = root / ".github" / "workflows" / "ci.yml"
    workflow.parent.mkdir(parents=True)
    step = " ".join(PACK.commands("notes")["unit_test"])
    workflow.write_text(f"jobs:\n  test:\n    defaults:\n      run:\n        working-directory: notes\n"
                        f"    steps:\n      - run: {step}\n")


def _the_ci_file_s_gaps(root, runner):
    return [gap for gap in stranger_replay.what_a_stranger_finds(root, runner=runner) if "CI file" in gap]


def test_the_ci_file_s_unit_step_is_run_once_more_when_it_wrote_no_report(workspace):
    _a_ci_file(workspace.root)
    assert _the_ci_file_s_gaps(workspace.root, workspace.answering(DOES_NOT_START)) == []
    (gap,) = _the_ci_file_s_gaps(workspace.root, workspace.answering(DOES_NOT_START, DOES_NOT_START))
    assert stranger_replay.CI_COMMAND_FAILS in gap and completion_verdict.is_blocking(gap)


def test_the_ci_file_s_unit_step_stopped_from_outside_twice_is_a_note(workspace):
    _a_ci_file(workspace.root)
    (gap,) = _the_ci_file_s_gaps(workspace.root, workspace.answering(CUT_SHORT, CUT_SHORT))
    assert gap.startswith(stranger_replay.CI_NOT_CHECKED) and not completion_verdict.is_blocking(gap)


def test_a_passing_kept_run_stands_at_the_release(workspace):
    ci.keep_the_unit_run(workspace.root, PACK.commands("notes")["unit_test"], True, "", {"adds": "passed"}, True)
    runner = workspace.answering()
    assert delivery._unit_tests_failing(str(workspace.root)) == []
    assert runner.unit_runs == 0
    assert json.loads((workspace.root / ci.UNIT_RUN_FILE).read_text())["passed"] is True
