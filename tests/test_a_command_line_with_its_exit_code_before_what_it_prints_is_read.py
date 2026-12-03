"""A contract command line that gives its exit code before what it prints is read and checked (LF.2029).

Measured on one command-line run: all seven command lines were written `AC-n command <argv> -> exit 0 stdout '...'`.
The reader knew `-> stdout '...' exit 0` only, so the review raised "7 lines follow none of the contract's forms", the
release checked none of them, and the open finding took the escalation's rulings for itself.
"""
from __future__ import annotations

from app.acceptance import interface_contract


def _one(line: str):
    checks, unreadable = interface_contract.parse([line])
    assert unreadable == [], unreadable
    return checks[0]


def test_the_exit_code_and_the_printed_text_are_both_read():
    check = _one("AC-4 command ledger total --month 3 -> exit 0 stdout 'total: 12\\ncount: 2'")

    assert (check.kind, check.command, check.exit_code, check.stdout) == (
        "command", "ledger total --month 3", 0, "total: 12\\ncount: 2")


def test_and_between_them_is_read_too():
    check = _one('AC-2 command ledger list -> exit 0 and stdout "no entries"')

    assert (check.exit_code, check.stdout) == (0, "no entries")


def _released(check, printed: str) -> tuple[list[str], list[str]]:
    failed: list[str] = []
    unchecked: list[str] = []
    interface_contract._run_each_command(
        [check], "proj", lambda argv, category, where: {"returncode": 0, "stdout": printed}, failed, unchecked)
    return failed, unchecked


def test_the_release_checks_what_such_a_line_says_it_prints():
    check = _one("AC-4 command ledger total -> exit 0 stdout 'total: 12\\ncount: 2'")

    failed, unchecked = _released(check, "total: 12\ncount: 3\n")

    assert len(failed) == 1 and "count: 3" in failed[0] and unchecked == []


def test_a_line_that_reads_standard_input_is_unchecked_not_failed():
    """The release gives a command no standard input: what it prints for a lone `-` says nothing of the line."""
    check = _one("AC-4 command ledger total - -> exit 0 stdout 'total: 12'")

    failed, unchecked = _released(check, "total: 0\n")

    assert failed == [] and len(unchecked) == 1 and "standard input" in unchecked[0]
