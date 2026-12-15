"""A contract command line that runs a test runner - the product's own unit tests - is held to its exit code alone.

Measured on a service run that passed every hidden test: the contract line `python3 -m unittest discover -s tasks-api
-p 'test_*.py' -> stdout "unittest's normal report on stderr ..." exit 0` exited 0, printed nothing on standard output
(the runner writes its report to standard error), and the release called the interface contract broken. A second family
had the same fault with the locked suite's own command (LF.2200, which covers that command word for word only).
"""
from __future__ import annotations

import pytest

from app.acceptance import interface_contract

UNIT_TESTS = ("AC-14 command python3 -m unittest discover -s tasks-api -p 'test_*.py' -> stdout \"unittest's normal "
              "report on stderr (dots and an OK line); the suite spawns the server itself with PORT and DATA_DIR and "
              "needs no other environment variable\" exit 0")
# What that command wrote at release, rerun on the delivered product.
UNIT_TESTS_REPORT = "." * 59 + "\n" + "-" * 70 + "\nRan 59 tests in 16.765s\n\nOK\n"


def _release(line: str, code: int, stdout: str = "", stderr: str = "",
             program: tuple[tuple[str, ...], frozenset[str]] = ((), frozenset())):
    checks, unreadable = interface_contract.parse([line])
    assert unreadable == [], unreadable
    failed: list[str] = []
    unchecked: list[str] = []
    interface_contract._run_each_command(
        checks, "proj", lambda argv, category, where: {"returncode": code, "stdout": stdout, "stderr": stderr},
        failed, unchecked, program)
    return failed, unchecked


def test_the_product_s_own_unit_tests_passing_keep_the_line():
    assert _release(UNIT_TESTS, 0, stderr=UNIT_TESTS_REPORT) == ([], [])


def test_the_product_s_own_unit_tests_failing_break_the_line():
    failed, _ = _release(UNIT_TESTS, 1, stderr="F.\nFAILED (failures=1)\n")

    assert len(failed) == 1 and failed[0].startswith("[AC-14]") and "exited 1" in failed[0]


@pytest.mark.parametrize("command", [
    "npm test",
    "go test ./cmd/hours",
    "cargo test",
    "dotnet test",
    "python -m pytest -q",
    "bundle exec rake test",
    "./vendor/bin/phpunit",
])
def test_a_test_runner_in_any_language_is_held_to_its_exit_code(command):
    line = f"AC-9 command {command} -> stdout 'all tests pass' exit 0"

    assert _release(line, 0, stdout="12 passed in 0.4s") == ([], [])


def test_a_file_named_for_tests_does_not_make_the_product_a_test_runner():
    line = "AC-2 command hours test-entries.txt -> stdout 'total 4h' exit 0"

    failed, _ = _release(line, 0, stdout="total 3h")

    assert len(failed) == 1 and "total 3h" in failed[0]


def test_the_product_s_own_program_with_a_test_subcommand_is_still_checked():
    line = "AC-3 command hours test --json -> stdout '{\"ok\":true}' exit 0"

    failed, _ = _release(line, 0, stdout='{"ok":false}', program=(("node", "bin/hours.js"), frozenset({"hours"})))

    assert len(failed) == 1 and "ok" in failed[0]


def test_a_line_asking_a_test_runner_to_fail_is_unchecked_when_the_tests_pass():
    """A test runner exits 1 only when a test fails; the line says what it does of any product (LF.2256)."""
    line = ("AC-20 command pytest -> stdout \"the failing test's assertion output; exit 1 when any test fails\" "
            "exit 1")

    failed, unchecked = _release(line, 0, stdout="12 passed in 0.4s")

    assert failed == [] and len(unchecked) == 1 and "test runner" in unchecked[0]


def test_a_line_asking_the_product_to_fail_is_still_held_when_it_succeeds():
    line = "AC-4 command hours missing.txt -> stdout 'no such file' exit 1"

    failed, _ = _release(line, 0, stdout="total 0h", program=(("node", "bin/hours.js"), frozenset({"hours"})))

    assert len(failed) == 1 and "a success where the line requires a failure" in failed[0]
