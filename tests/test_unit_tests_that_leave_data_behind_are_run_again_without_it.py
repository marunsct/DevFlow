"""The release's second run of the CI file's unit step starts without the data its first run wrote (LF.2022-2023).

Measured on a service run (every hidden test passed, the locked suite passed in full): the product's own unit tests
were wrong - a fixture pointed the store at a fresh folder after the database path was fixed, so 16 failed with
"no such table", and one read the wrong column of a schema listing - and they wrote their accounts into the product's
own data folder (`data/`, which git ignores). At release the CI file's unit step failed on the 17; the set-aside marked
them skipped and ran the step again, and 13 other tests then failed with "UNIQUE constraint failed" on the accounts
the first run had left. Every mark was put back, the release blocked on the step, and the note said the tests were set
aside while the step still ran them. A stranger's CI run starts from a fresh checkout, without that data.

The release note also named each test's first failure line as `self = <...>`, the first line of pytest's report body;
pytest marks the line that says what failed with `E`.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

from app import completion_verdict
from app.acceptance import stranger_replay, suite
from app.acceptance.criteria import number
from app.graph import unit_test_quarantine as quarantine
from app.stacks import contract, pack_named
from app.stacks.release import ci_workflow

_PROJECT = "items"
_TESTS = f"{_PROJECT}/tests/test_accounts.py"
_SOURCE = """import pytest


class TestHealth:
    def test_health(self, client):
        assert client.get("/health").status_code == 200


class TestSignup:
    def test_signup(self, client):
        assert client.post("/signup", json={"username": "alice"}).status_code == 201


class TestStore:
    def test_create_account(self, store):
        assert store.create_account("alice") == 1
"""


def _a_service(tmp_path: Path, *, ignored: bool = True, seed: bool = False) -> None:
    """A Python service whose locked suite passed in full, with its CI file and a data folder git ignores."""
    pack = pack_named("python-http-api")
    contract.write(tmp_path, pack, _PROJECT, "Items", "items")
    (tmp_path / _TESTS).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / _TESTS).write_text(_SOURCE)
    (tmp_path / _PROJECT / ".gitignore").write_text(".venv/\ntest-results/\n" + ("data/\n" if ignored else ""))
    workflow = tmp_path / ".github" / "workflows" / f"{_PROJECT}.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text(ci_workflow(pack, _PROJECT, "Items"))
    suite.save_criteria(tmp_path, number("# Brief\n## Features\n- Sign up\n"))
    (tmp_path / _PROJECT / "acceptance").mkdir(parents=True)
    (tmp_path / _PROJECT / "acceptance" / "test_signup.py").write_text("def test_ac1_signs_up():\n    pass\n")
    suite.lock(tmp_path)
    (tmp_path / suite.RESULT_FILE).write_text(json.dumps({"ran": True, "passed": 12, "failed": 0}))
    (tmp_path / _PROJECT / "test-results").mkdir(parents=True)
    (tmp_path / _PROJECT / "data").mkdir()
    started = time.time() - 3600
    marker = tmp_path / ".project-directory"
    marker.write_text(_PROJECT)
    os.utime(marker, (started, started))
    if seed:
        kept = tmp_path / _PROJECT / "data" / "seed.json"
        kept.write_text("[]")
        os.utime(kept, (started - 60, started - 60))


def _failure(error: str) -> str:
    """A failed case as pytest's JUnit report writes it: the error as the message, the test's source in the body."""
    return (f"<failure message='{error}'>self = &lt;test_accounts.TestStore object at 0x7f00&gt;\n\n"
            f"    def test_it(self):\n&gt;       assert call()\n\nE       {error}\n</failure>")


class _Pytest:
    """The unit step: `test_signup` fails whenever it runs (the fixture's fault); `test_create_account` fails on the
    account an earlier run left in the product's data folder; each run writes that account there."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.ran = 0

    def __call__(self, argv, category, working_directory):
        self.ran += 1
        source = (self.root / _TESTS).read_text()
        store = self.root / _PROJECT / "data" / "accounts.json"
        cases = []
        for cls, name, error in (
            ("TestHealth", "test_health", ""),
            ("TestSignup", "test_signup", "sqlite3.OperationalError: no such table: accounts"),
            ("TestStore", "test_create_account",
             "sqlite3.IntegrityError: UNIQUE constraint failed: accounts.username" if store.exists() else ""),
        ):
            skipped = f"@pytest.mark.skip(reason=" in source.split(f"def {name}(")[0].rsplit("def ", 1)[-1]
            body = "<skipped/>" if skipped else _failure(error) if error else ""
            cases.append(f"<testcase classname='tests.test_accounts.{cls}' name='{name}'>{body}</testcase>")
        store.write_text('["alice"]')
        report = f"<testsuites><testsuite name='pytest'>{''.join(cases)}</testsuite></testsuites>"
        (self.root / _PROJECT / "test-results" / "unit.xml").write_text(report)
        failed = "<failure" in report
        return {"returncode": 1 if failed else 0, "stdout": "1 failed" if failed else "2 passed, 1 skipped"}


@pytest.fixture
def quarantine_on(monkeypatch):
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")
    monkeypatch.setenv("MEASURE_ONCE", "off")


def _ci_gaps(root: Path, runner: _Pytest) -> list[str]:
    return [g for g in stranger_replay.what_a_stranger_finds(root, runner=runner) if "the CI file's test command" in g]


def test_the_failing_test_is_set_aside_once_the_step_runs_without_what_its_first_run_wrote(tmp_path, quarantine_on):
    """The test that failed in the run only on data earlier runs left was counted set aside there and stays in its
    file; the step that passes runs it, so it is no longer claimed set aside."""
    _a_service(tmp_path)
    left_in_its_file = "pytest › tests.test_accounts.TestStore › test_create_account"
    for state in ("state-one", "state-two"):
        quarantine.after_a_green_measurement(tmp_path, {left_in_its_file: "failed",
                                                        "pytest › tests.test_accounts.TestHealth › test_health": "passed"},
                                             state, _PROJECT)
    runner = _Pytest(tmp_path)

    gaps = _ci_gaps(tmp_path, runner)

    assert gaps == []
    source = (tmp_path / _TESTS).read_text()
    assert source.count("@pytest.mark.skip(reason=") == 1
    assert source.index("@pytest.mark.skip(reason=") < source.index("def test_signup(")
    assert list(quarantine.set_aside(tmp_path)) == ["pytest › tests.test_accounts.TestSignup › test_signup"]


def test_the_release_says_the_tests_leave_data_behind_and_what_failed_on_it(tmp_path, quarantine_on):
    _a_service(tmp_path)

    _ci_gaps(tmp_path, _Pytest(tmp_path))

    notes = quarantine.release_note(tmp_path)
    left = [n for n in notes if "items/data" in n]
    assert len(left) == 1 and not completion_verdict.is_blocking(left[0])
    assert "test_create_account" in left[0] and "UNIQUE constraint failed: accounts.username" in left[0]
    set_aside = [n for n in notes if n not in left]
    assert len(set_aside) == 1 and "no such table: accounts" in set_aside[0] and "self =" not in set_aside[0]


@pytest.mark.parametrize("service", [{"ignored": False}, {"seed": True}], ids=["data-git-keeps", "seed-data"])
def test_data_the_run_cannot_be_shown_to_have_written_alone_is_kept_and_the_step_still_blocks(tmp_path, quarantine_on,
                                                                                               service):
    """A data folder git does not ignore, or one holding a file older than the run, is the product's: nothing is
    removed, the step's failure on it blocks, and nothing is claimed set aside."""
    _a_service(tmp_path, **service)
    runner = _Pytest(tmp_path)

    gaps = _ci_gaps(tmp_path, runner)

    assert len(gaps) == 1 and completion_verdict.is_blocking(gaps[0])
    assert (tmp_path / _PROJECT / "data" / "accounts.json").exists()
    assert "@pytest.mark.skip" not in (tmp_path / _TESTS).read_text()
    assert quarantine.release_note(tmp_path) == []
