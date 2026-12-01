"""A batch of work orders that leaves the product unable to start is undone at its first measurement (LF.1900).

Measured on one run: with every acceptance criterion passing and only unit tests open, a re-planned sprint's work order
rewrote the service, the product stopped starting and no test ran for about half an hour before the best attempt came
back; another run, whose product still started after the same kind of batch (3 of 18), had its best back at once. The
put-back read "did not start" as "nothing measured" (None), and an empty report as a suite of another size.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from app.acceptance import suite
from app.graph import best_attempt

NOT_STARTING = f"{suite.PRODUCT_DID_NOT_START}: no test could reach it. Its output:\nFatal error in Service"


@pytest.fixture(autouse=True)
def _on(monkeypatch):
    monkeypatch.setenv("KEEP_THE_BEST_ATTEMPT", "on")
    monkeypatch.setattr(suite, "run", lambda root, **kwargs: None)


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                   check=True, capture_output=True)


def _repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init", "-q")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "service.code").write_text("the service that passes every criterion\n")
    (tmp_path / "acceptance").mkdir()
    (tmp_path / "acceptance" / "api.spec").write_text("locked suite\n")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "first")
    return tmp_path


def _measured(monkeypatch, root: Path, **result) -> None:
    monkeypatch.setattr(suite, "last_result", lambda repo: {"ran": True, **result})
    monkeypatch.setattr(suite, "suite_files", lambda repo: [root / "acceptance" / "api.spec"])


def _a_batch_that_breaks_the_start(monkeypatch, root: Path, **result) -> None:
    _measured(monkeypatch, root, passed=18, failed=0, problem="")
    best_attempt.note(root)
    (root / "src" / "service.code").write_text("the service rewritten to handle every exception, and broken\n")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "Work orders: Fix the service to handle all exceptions")
    _measured(monkeypatch, root, **result)


@pytest.mark.parametrize("result", [
    {"passed": 0, "failed": 0, "problem": NOT_STARTING},   # the runner reached nothing: an empty report
    {"passed": 0, "failed": 18, "problem": NOT_STARTING},  # every test failed on the start
], ids=["no-test-ran", "every-test-failed-on-the-start"])
def test_the_first_measurement_after_the_batch_puts_the_best_back(tmp_path, monkeypatch, result):
    root = _repo(tmp_path)
    _a_batch_that_breaks_the_start(monkeypatch, root, **result)

    said = best_attempt.after_a_redraft(root, test_round=3, replans=0)

    assert (root / "src" / "service.code").read_text() == "the service that passes every criterion\n"
    assert "did not start for the suite" in said and "passed 18 at its best" in said


def test_a_product_that_does_not_start_is_still_never_recorded_as_the_best(tmp_path, monkeypatch):
    root = _repo(tmp_path)
    _a_batch_that_breaks_the_start(monkeypatch, root, passed=18, failed=0, problem=NOT_STARTING)
    before = best_attempt._read(root)

    best_attempt.note(root)

    assert best_attempt._read(root) == before


def test_a_run_the_harness_could_not_measure_still_puts_nothing_back(tmp_path, monkeypatch):
    root = _repo(tmp_path)
    _a_batch_that_breaks_the_start(monkeypatch, root, passed=0, failed=0, problem="")
    monkeypatch.setattr(suite, "last_result", lambda repo: {"ran": False, "problem": "the runner wrote no report"})

    assert best_attempt.after_a_redraft(root, test_round=3, replans=0) == ""
    assert "broken" in (root / "src" / "service.code").read_text()
