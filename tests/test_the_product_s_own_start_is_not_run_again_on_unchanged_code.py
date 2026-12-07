"""The product's own start is not run again on code unchanged since it last ran (OR.15, `OWN_START_REUSED_ON_UNCHANGED_CODE`).

Measured over seven service runs once the harness's steps were timed: after every green locked suite the product was
started with its own start command and left to run until the start limit ended it - 97 starts, 4-10.5 minutes a run,
every one still running at its limit - and the CI gate's run and the test round's run just after it started the same
product twice. With the switch on, a check on the same product, harness and pack says what the last one said; any
change to the product's files starts it again, and nothing is kept running between the checks.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest import mock

import pytest

from app.acceptance import suite
from app.observability.switch_firing import fired
from app.tools import sandbox

SWITCH = "OWN_START_REUSED_ON_UNCHANGED_CODE"
GREEN = '<testsuite name="s" tests="1"><testcase name="[AC-1] x" classname="c"/></testsuite>'


def _a_locked_product(root: Path) -> Path:
    project = root / "app"
    (project / "acceptance").mkdir(parents=True)
    (project / "acceptance" / "run.json").write_text(json.dumps({"command": ["run"], "report": "r.xml"}))
    (project / "acceptance" / "a.spec.js").write_text("test('[AC-1] x', () => {});\n")
    (project / "start.sh").write_text("exec ./serve\n")
    (project / "server.txt").write_text("version 1\n")
    (root / ".project-directory").write_text("app\n")
    (root / ".gitignore").write_text("app/r.xml\n")
    for argv in (["init", "-q"], ["add", "-A"], ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "one"]):
        subprocess.run(["git", "-C", str(root), *argv], check=True, capture_output=True)
    return project


class _Starts:
    """The sandbox's edge for the product's own start: what each start would print, and how many ran."""

    def __init__(self, returncode: int = 124, said: str = "listening"):
        self.count, self.returncode, self.said = 0, returncode, said

    def __call__(self, argv, *, category="default", **kwargs):
        if category == "start":
            self.count += 1
            return {"returncode": self.returncode, "stdout": self.said, "stderr": ""}
        return {"returncode": 0, "stdout": "", "stderr": ""}


def _measured(root: Path, project: Path, starts: _Starts):
    def runner(argv, category, where):
        (project / "r.xml").write_text(GREEN)
        return {"returncode": "0", "stdout": ""}

    with mock.patch.object(suite, "is_locked", return_value=True), \
            mock.patch.object(sandbox.SandboxExecutor, "execute", side_effect=starts):
        return suite.run(root, runner=runner, save=True)


def test_a_second_check_on_unchanged_code_starts_nothing_and_a_change_starts_it_again(tmp_path, monkeypatch):
    """The reuse is recorded where the switch's firing is read."""
    from app.observability.transcript import read_transcript

    monkeypatch.setenv(SWITCH, "on")
    monkeypatch.setenv("DATA_DIR", str(tmp_path.with_name(tmp_path.name + "-data")))
    monkeypatch.setattr("app.models.model_pin.current_run_id", lambda: "run-r")
    project = _a_locked_product(tmp_path)
    starts = _Starts()

    _measured(tmp_path, project, starts)
    _measured(tmp_path, project, starts)
    unchanged = starts.count
    (project / "server.txt").write_text("version 2\n")
    _measured(tmp_path, project, starts)

    assert unchanged == 1
    assert starts.count == 2
    assert SWITCH in fired(read_transcript("run-r"))


def test_a_start_that_failed_still_fails_the_check_when_reused(tmp_path, monkeypatch):
    monkeypatch.setenv(SWITCH, "on")
    project = _a_locked_product(tmp_path)
    starts = _Starts(returncode=2, said="no such option --port")

    first = _measured(tmp_path, project, starts)
    again = _measured(tmp_path, project, starts)

    assert starts.count == 1
    for result in (first, again):
        assert result.problem.startswith(suite.PRODUCT_DID_NOT_START) and "no such option --port" in result.problem


@pytest.mark.parametrize("switch", ["off", None])
def test_without_the_switch_every_check_starts_the_product(tmp_path, monkeypatch, switch):
    if switch is None:
        monkeypatch.delenv(SWITCH, raising=False)
    else:
        monkeypatch.setenv(SWITCH, switch)
    project = _a_locked_product(tmp_path)
    starts = _Starts()

    _measured(tmp_path, project, starts)
    _measured(tmp_path, project, starts)

    assert starts.count == 2


def test_a_start_that_could_not_run_is_asked_again(tmp_path, monkeypatch):
    monkeypatch.setenv(SWITCH, "on")
    project = _a_locked_product(tmp_path)
    starts = _Starts(returncode="refused")  # no exit code: the start says nothing of the product

    _measured(tmp_path, project, starts)
    _measured(tmp_path, project, starts)

    assert starts.count == 2

