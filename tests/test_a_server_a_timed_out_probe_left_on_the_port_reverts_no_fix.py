"""A server a timed-out probe left holding the product's port neither outlives it nor gets a fix reverted.

Measured on two web runs: one acceptance file's probe met its 60-second limit and the sandbox killed the command's
process group, but the browser runner starts its web server in a group of its own, so the server lived on holding the
port. Every later run of the suite ended in half a second with no test ("http://localhost:3000 is already used ...
set reuseExistingServer:true"); that was read as every test that passed before now broken, each fix of the sprint was
reverted, and the per-file cache replayed the timed-out and port-blocked runs to each defect asked of the product.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from app import ci
from app.acceptance import per_file, stray_services, suite, unmeasured, unstable
from app.acceptance.criteria import Criterion
from app.stacks import contract, pack_named
from app.tools import sandbox

PORT_TAKEN = ("Error: http://localhost:3000 is already used, make sure that nothing is running on the port/url or set "
              "reuseExistingServer:true in config.webServer.")


# (a) What a probe leaves running carries the workspace's mark, and an orphan's whole group is stopped with it.

@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the sandbox's process handling is Linux's")
@pytest.mark.parametrize("category", ["probe", "test"])
def test_a_server_a_probe_starts_in_a_group_of_its_own_carries_the_workspace_s_mark(tmp_path, monkeypatch, category):
    monkeypatch.setattr(sandbox.SandboxExecutor, "_resolve_executable", staticmethod(lambda *a, **k: sys.executable))
    seen = tmp_path / "seen.txt"
    detached = (f"import os; open({str(seen)!r}, 'w').write(os.environ.get('{stray_services.MARK}', ''))")
    starts_a_server = (f"import subprocess, sys; subprocess.Popen([sys.executable, '-c', {detached!r}], "
                       "start_new_session=True).wait()")

    sandbox.SandboxExecutor._execute_here(["python3", "-c", starts_a_server], str(tmp_path), "testing_specialist",
                                          category, 30, None)

    assert seen.read_text() == str(tmp_path.resolve())


def _process(proc: Path, pid: int, parent: int, group: int, environ: dict[str, str]) -> None:
    folder = proc / str(pid)
    folder.mkdir()
    (folder / "stat").write_text(f"{pid} (node server) S {parent} {group} {group} 0")
    (folder / "environ").write_bytes(b"\0".join(f"{k}={v}".encode() for k, v in environ.items()) + b"\0")


def test_an_orphan_leading_a_group_of_its_own_is_stopped_with_its_group(tmp_path, monkeypatch):
    proc, workspace = tmp_path / "proc", tmp_path / "ws"
    proc.mkdir()
    workspace.mkdir()
    marked = {stray_services.MARK: str(workspace.resolve())}
    _process(proc, 201, 1, 201, marked)   # the runner's web server, its runner killed: stopped with its group
    _process(proc, 202, 201, 201, marked)  # what that server's shell started, in the server's group
    _process(proc, 203, 77, 203, marked)   # a server whose command still runs it: kept
    # The machine's process table and signals are the edge: a table of our own, and no real signal sent.
    signalled: list[tuple[str, int]] = []
    monkeypatch.setattr(os, "kill", lambda pid, sig: signalled.append(("process", pid)))
    monkeypatch.setattr(os, "killpg", lambda group, sig: signalled.append(("group", group)))

    stray_services.stop_strays(workspace, proc)

    assert ("group", 201) in signalled
    assert not any(target == 203 for _, target in signalled)


# (b) A run that reached no test because its address was taken measured nothing.

@pytest.mark.parametrize("said", [
    PORT_TAKEN,
    "Error: listen EADDRINUSE: address already in use 127.0.0.1:3000",
    "OSError: [Errno 98] Address already in use",
    "Bind for 0.0.0.0:3000 failed: port is already allocated",
], ids=["browser-runner", "node", "c-library", "container-engine"])
def test_a_run_that_reached_no_test_because_its_address_was_taken_was_not_measured(said):
    assert unmeasured.why({"returncode": "1", "stdout": said}, reached_tests=False)


def test_a_product_s_own_message_that_a_name_is_already_used_is_not_an_address(tmp_path):
    assert not unmeasured.why({"returncode": "1", "stdout": "AssertionError: that username is already used"})


def test_a_suite_whose_port_was_taken_judges_no_criterion(tmp_path, monkeypatch):
    contract.write(tmp_path, pack_named("browser-javascript"), "web", "Web")
    suite.save_criteria(tmp_path, [Criterion("AC-1", "lists notes", "brief"), Criterion("AC-2", "adds one", "brief")])
    monkeypatch.setattr(unmeasured, "RETRY_AFTER_SECONDS", 0)

    result = suite.run(tmp_path, runner=lambda argv, category, project: {"returncode": "1", "stderr": PORT_TAKEN})

    assert result.unmeasured and not result.ran
    assert result.failing() == []


# (d) A suite that ran and reported no test, with no cause stated, broke nothing.

def _snapshot(acceptance: dict[str, str], problem: str = "") -> ci.Snapshot:
    return ci.Snapshot(label="x", acceptance=acceptance, acceptance_ran=True, problem=problem)


def test_a_suite_that_ran_no_test_and_said_no_cause_broke_nothing():
    before = _snapshot({"lists notes": "passed", "adds one": "passed"})

    assert ci.regressions(before, _snapshot({})) == []


def test_a_suite_that_ran_no_test_because_the_product_did_not_start_broke_every_test():
    before = _snapshot({"lists notes": "passed"})
    after = _snapshot({}, problem=f"{suite.PRODUCT_DID_NOT_START}: SyntaxError in src/App.tsx")

    assert ci.regressions(before, after) == ["acceptance: lists notes"]


# (c) A file run that hung or was blocked is not replayed.

RECORD = {"project": "web", "acceptance_dir": "acceptance", "acceptance_pattern": "*.spec.js",
          "acceptance_report": "test-results/acceptance.xml", "acceptance_test": ["npx", "playwright", "test"]}
REPORT = ('<testsuites><testsuite name="a" tests="1"><testcase classname="a.spec.js" name="[AC-1] lists notes"/>'
          '</testsuite></testsuites>')


@pytest.fixture
def web(tmp_path: Path, monkeypatch) -> Path:
    (tmp_path / "web" / "acceptance").mkdir(parents=True)
    (tmp_path / "web" / "acceptance" / "a.spec.js").write_text("test('[AC-1] lists notes', () => {});\n")
    monkeypatch.setattr(unstable, "fingerprint", lambda root: "same-product")
    per_file.forget_runs()
    yield tmp_path
    per_file.forget_runs()


def _first_then_a_real_run(root: Path, first: dict[str, str]):
    def run(argv, category, project):
        run.calls += 1
        if run.calls == 1:
            return first
        path = root / "web" / "test-results" / "acceptance.xml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(REPORT)
        return {"returncode": "0", "stdout": "1 passed"}
    run.calls = 0
    return run


@pytest.mark.parametrize("first", [
    {"returncode": "124", "error": "Command timed out after 60 seconds; it was ended at the time limit."},
    {"returncode": "1", "stderr": PORT_TAKEN},
], ids=["hung", "port-taken"])
def test_a_file_run_that_measured_nothing_is_run_again_for_the_next_defect(web, first):
    run = _first_then_a_real_run(web, first)

    per_file.each_file(web, RECORD, run, naming={"AC-1"})
    again = per_file.each_file(web, RECORD, run, naming={"AC-1"})

    assert run.calls == 2
    assert [r["outcome"] for r in again] == ["finished"]
