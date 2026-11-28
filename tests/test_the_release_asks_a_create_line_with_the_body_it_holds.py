"""At release a create line is asked with the example bodies the probes already hold (review item 8).

Measured: 41 of the last 60 scored runs listed `AC-n POST /notes -> 201` (and the like) as "a write that succeeds only
with a body; the probe sends none", while the lock held the specification's example bodies that the other probes
send. A line the locked suite's own tests of its criterion passed is covered there, and is not listed as unchecked.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from types import SimpleNamespace

from app.acceptance import interface_contract as ic
from app.acceptance import junit, suite
from app.stacks import contract

from tests.test_a_python_service_s_contract_is_probed import CONFTEST

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
BODIES = [{"username": "a"}, {"title": "Milk", "body": "two"}]
CREATE = ic.Check(criterion="AC-1", kind="http", line="AC-1 POST /notes -> 201", method="POST", path="/notes",
                  status=201, statuses=(201,))


def _run(project, checks):
    (project / "acceptance").mkdir(exist_ok=True)
    (project / "acceptance" / "conftest.py").write_text(CONFTEST)
    (project / ic.PYTEST_PROBE_FILE).write_text(ic.pytest_checks(checks))
    subprocess.run([sys.executable, "-m", "pytest", ic.PYTEST_PROBE_FILE, "-q", "-p", "no:cacheprovider",
                    f"--junitxml={ic.REPORT_FILE}"], cwd=project, capture_output=True, timeout=120)
    return [t.outcome for t in junit.read(project / ic.REPORT_FILE).tests]


def test_a_create_line_passes_on_the_first_example_body_the_service_takes(tmp_path):
    assert _run(tmp_path, ic.with_its_example_body([CREATE], BODIES)) == ["passed"]


def test_a_create_line_answered_with_another_success_fails(tmp_path):
    wrong = ic.Check(criterion="AC-1", kind="http", line="AC-1 POST /notes -> 200", method="POST", path="/notes",
                     status=200, statuses=(200,))

    assert _run(tmp_path, ic.with_its_example_body([wrong], BODIES)) == ["failed"]


def test_a_create_line_that_refuses_every_example_body_is_skipped_not_failed(tmp_path):
    assert _run(tmp_path, ic.with_its_example_body([CREATE], [{"username": "a"}])) == ["skipped"]


def test_the_browser_probe_sends_the_bodies_in_turn_and_skips_when_none_is_taken():
    spec = ic.playwright_checks(ic.with_its_example_body([CREATE], BODIES))

    assert '"title": "Milk"' in spec and "for (const data of bodies)" in spec
    assert ic.NO_EXAMPLE_BODY_TAKEN in spec


def _locked(tmp_path, monkeypatch, bodies):
    """A contract of one create line, locked; `bodies` the example bodies the lock kept."""
    state: dict = {}
    (tmp_path / "app").mkdir()
    monkeypatch.setattr(suite, "_state", lambda root: state)
    monkeypatch.setattr(suite, "_save_state", lambda root, data: state.update(data))
    pack = SimpleNamespace(files={"playwright.config.js": ""}, probe_runner="playwright")
    monkeypatch.setattr(contract, "the_pack", lambda root: (pack, {"project": "app"}))
    ic.record_at_lock(tmp_path, ["AC-1 POST /notes -> 201"])
    state["interface_contract_bodies"] = bodies


def test_at_release_a_create_line_asked_with_its_body_is_no_unchecked_line(tmp_path, monkeypatch):
    _locked(tmp_path, monkeypatch, BODIES)
    asked = {}

    def runner(argv, category, working_directory):
        project = tmp_path / working_directory
        asked["spec"] = (project / ic.CHECK_DIR / "contract.spec.js").read_text()
        (project / "test-results").mkdir(exist_ok=True)
        (project / ic.REPORT_FILE).write_text(
            '<testsuites><testsuite name="c" tests="1">'
            '<testcase name="[AC-1] contract 1: AC-1 POST /notes -&gt; 201"/></testsuite></testsuites>')
        return {"returncode": "0"}

    gaps = ic.what_the_contract_checks_find(tmp_path, runner=runner)

    assert gaps == []
    assert json.dumps(BODIES[1]) in asked["spec"]


def test_at_release_a_create_line_that_took_no_example_body_says_so(tmp_path, monkeypatch):
    _locked(tmp_path, monkeypatch, BODIES)

    def runner(argv, category, working_directory):
        project = tmp_path / working_directory
        (project / "test-results").mkdir(exist_ok=True)
        (project / ic.REPORT_FILE).write_text(
            '<testsuites><testsuite name="c" tests="1"><testcase name="[AC-1] contract 1: AC-1 POST /notes -&gt; 201">'
            "<skipped/></testcase></testsuite></testsuites>")
        return {"returncode": "0"}

    gaps = ic.what_the_contract_checks_find(tmp_path, runner=runner)

    assert gaps == ["1 line(s) of the interface contract were not checked at release: AC-1 POST /notes -> 201 "
                    f"({ic.NO_EXAMPLE_BODY_TAKEN})"]
    assert not BANNED.search(" ".join(gaps))


def test_at_release_a_create_line_the_locked_suite_covers_is_not_listed(tmp_path, monkeypatch):
    _locked(tmp_path, monkeypatch, [])
    monkeypatch.setattr(suite, "last_result", lambda root: {"criteria": {"AC-1": {"tests": [{"outcome": "passed"}]}}})

    gaps = ic.what_the_contract_checks_find(tmp_path, runner=lambda *a: 1 / 0)

    assert gaps == []
