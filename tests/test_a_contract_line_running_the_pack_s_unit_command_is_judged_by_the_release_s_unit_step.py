"""A contract line that runs the pack's own unit test command is judged where the release judges that command.

Measured on a notes-api release (9/9 hidden tests): `AC-4 command .venv/bin/python -m pytest tests -q
--junitxml=test-results/unit.xml -> stdout 'The unit suite passes ...' exit 0` was reported as a broken contract, "it
exited 1". The replay ran in the same folder, with the same interpreter and the same command as the build: one of the
product's own unit tests asserted the wrong table list and had failed in the build too. Beside a locked suite that
passed in full the release sets such a test aside when its CI file's unit step - this very command - runs (the
stranger replay), and blocks when it cannot; the contract probe, which runs first, charged the same failure a second
time. The line's exit is now left to that step: unchecked here, with the reason, while any other command that exits
non-zero where the line promises success still breaks it.
"""
from __future__ import annotations

from app.acceptance import interface_contract
from app.stacks import contract, pack_named

THE_LINE = ("AC-4 command .venv/bin/python -m pytest tests -q --junitxml=test-results/unit.xml -> stdout 'The unit "
            "suite passes and writes test-results/unit.xml; no external service is reachable.' exit 0")
# What the command printed at release: one of 54 unit tests failed, as it had in the build.
PRINTED = ("..............F.......................................                   [100%]\n"
           "FAILED tests/test_store.py::test_init_db_creates_the_table_AC_2 - AssertionError\n"
           "1 failed, 53 passed in 0.71s\n")


def _release(tmp_path, line: str, code: int, printed: str = PRINTED):
    contract.write(tmp_path, pack_named("python-flask-api"), "notes-api", "Notes API", "notes_api")
    checks, unreadable = interface_contract.parse([line])
    assert unreadable == []
    failed: list[str] = []
    unchecked: list[str] = []
    interface_contract._run_each_command(
        checks, "notes-api", lambda argv, category, where: {"returncode": code, "stdout": printed},
        failed, unchecked, root=tmp_path)
    return failed, unchecked


def test_the_pack_s_unit_command_failing_is_left_to_the_release_s_unit_step(tmp_path):
    failed, unchecked = _release(tmp_path, THE_LINE, code=1)

    assert failed == [] and len(unchecked) == 1
    assert THE_LINE in unchecked[0] and "unit" in unchecked[0] and "exited 1" in unchecked[0]


def test_the_pack_s_unit_command_passing_keeps_the_line(tmp_path):
    assert _release(tmp_path, THE_LINE, code=0, printed="54 passed in 0.70s\n") == ([], [])


def test_another_test_command_that_fails_still_breaks_the_line(tmp_path):
    line = "AC-4 command .venv/bin/python -m pytest tests/test_store.py -q -> exit 0"

    failed, unchecked = _release(tmp_path, line, code=1)

    assert unchecked == [] and len(failed) == 1 and "it exited 1" in failed[0]


def test_the_product_failing_a_line_that_runs_it_still_breaks_the_line(tmp_path):
    line = "AC-2 command .venv/bin/python -m notes_api --check -> exit 0"

    failed, unchecked = _release(tmp_path, line, code=2, printed="")

    assert unchecked == [] and len(failed) == 1 and "it exited 2" in failed[0]
