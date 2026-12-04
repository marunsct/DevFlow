"""A contract command line that depends on standard input is unchecked at release, never failed (LF.2060).

Measured on one command-line release: hidden tests all passed and the locked suite was green, yet the product was
called not deliverable on `AC-4 command tally - (stdin) -> stdout identical to file mode exit 0`. The release
gives a command no standard input, ran the line as `tally - (stdin)` and failed it for exiting 2. LF.2029 left a
lone `-` unchecked only when the line gave the printed text, and knew no other way a line names standard input.

The sandbox is the unmanaged edge here: a runner stands in for it, answering every command with a refusal.
"""
from __future__ import annotations

import pytest

from app.acceptance import interface_contract as ic
from app.acceptance import suite
from app.stacks import contract, pack_named

#: A line that reads no standard input and that the product breaks: it must still fail.
BROKEN = "AC-3 command tally <missing_file> -> exit 2"


def _released(tmp_path, monkeypatch, lines: list[str]) -> list[str]:
    """The release's contract gaps for a product that exits 1 on every command."""
    contract.write(tmp_path, pack_named("python-cli"), "tool", "Tally", "tally")
    state: dict = {}
    monkeypatch.setattr(suite, "_state", lambda root: state)
    monkeypatch.setattr(suite, "_save_state", lambda root, data: state.update(data))
    ic.record_at_lock(tmp_path, lines)
    gaps = ic.what_the_contract_checks_find(tmp_path, runner=lambda argv, category, where: {"returncode": 1, "stdout": ""})
    return [g for g in gaps if "interface contract" in g]


def _failed(gaps: list[str]) -> list[str]:
    return [g for g in gaps if "does not keep its interface contract" in g]


def _unchecked(gaps: list[str]) -> str:
    return " ".join(g for g in gaps if "not checked at release" in g)


@pytest.mark.parametrize("line", [
    "AC-4 command tally - (stdin) -> stdout identical to file mode exit 0",
    "AC-4 command tally - -> exit 0",
    "AC-4 command tally --json - -> exit 0 stdout 'words: 2'",
    "AC-4 command tally --stdin -> exit 0",
    "AC-4 command tally /dev/stdin -> exit 0",
    "AC-4 command tally (standard input) -> exit 0",
    "AC-4 command tally < <file> -> exit 0",
    "AC-4 command tally < notes.txt -> exit 0",
    "AC-4 command tally <<< 'one two' -> exit 0 stdout 'words: 2'",
    "AC-4 command echo 'one two' | tally -> exit 0 stdout 'words: 2'",
    "AC-4 command cat <file> | tally --json -> prints JSON counts and exits 0",
])
def test_a_line_that_depends_on_standard_input_is_unchecked_and_says_why(tmp_path, monkeypatch, line):
    gaps = _released(tmp_path, monkeypatch, [line, BROKEN])

    assert len(_failed(gaps)) == 1 and "AC-3" in _failed(gaps)[0], gaps
    assert "AC-4" in _unchecked(gaps) and "standard input" in _unchecked(gaps), gaps


@pytest.mark.parametrize("line", [
    "AC-4 command tally --version -> prints the version without reading standard input and exits 0",
    "AC-4 command tally --no-stdin notes.txt -> exit 0",
    "AC-4 command tally --output - notes.txt -> exit 0",
    "AC-4 command tally --sep '|' notes.txt -> exit 0",
])
def test_a_line_whose_command_reads_no_standard_input_still_fails(tmp_path, monkeypatch, line):
    """Words about standard input outside the command, a flag turning it off, or `-` for the output hide nothing."""
    gaps = _released(tmp_path, monkeypatch, [line])

    assert len(_failed(gaps)) == 1 and "AC-4" in _failed(gaps)[0] and "exited 1" in _failed(gaps)[0], gaps
