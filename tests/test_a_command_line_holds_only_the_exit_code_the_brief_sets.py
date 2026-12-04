"""A contract command line holds an exact failure code only where the brief sets that code (LF.2079-2080).

Measured on one command-line release: hidden tests all passed, the edge tests all passed and the locked suite was
green, yet the product was called not deliverable on `command <tool> -> exit 1` (run with no arguments): it exited 2,
the usual code of an argument parser's usage error. The brief asked only for "a short error message and a non-zero
exit code"; the exact 1 was the specification's own. A failure line is held to a non-zero exit unless the brief sets
its code, a success line still to 0, and neither a success nor a crash's traceback is ever a refusal.

The sandbox is the unmanaged edge here: a runner stands in for it, answering every command the same way.
"""
from __future__ import annotations

import pytest

from app.acceptance import interface_contract as ic
from app.acceptance import suite
from app.stacks import contract, pack_named

BRIEF_SETTING_NO_CODE = ("If the file doesn't exist or can't be read, I want a short error message and a non-zero "
                         "exit code so my scripts notice, not a traceback.")
BRIEF_SETTING_THE_CODE = "If the file doesn't exist, it prints a short error and exits with status 1."

PYTHON_CRASH = ('Traceback (most recent call last):\n  File "/workspace/tool/tally/__main__.py", line 4, in <module>\n'
                "    main()\nFileNotFoundError: [Errno 2] No such file or directory: 'x.csv'\n")
NODE_CRASH = ("Error: ENOENT: no such file or directory, open 'x.csv'\n"
              "    at Object.openSync (node:fs:573:18)\n    at main (/workspace/tool/src/cli.js:12:20)\n")
RUST_CRASH = "thread 'main' panicked at src/main.rs:9:41:\ncalled `Result::unwrap()` on an `Err` value\n"
JAVA_CRASH = 'Exception in thread "main" java.io.FileNotFoundException: x.csv\n\tat tally.Main.main(Main.java:7)\n'


def _released(tmp_path, monkeypatch, line: str, brief: str, *, code: int, stderr: str = "") -> list[str]:
    """The release's broken-contract gaps for a product answering every command with `code` and `stderr`."""
    contract.write(tmp_path, pack_named("python-cli"), "tool", "Tally", "tally")
    state: dict = {}
    monkeypatch.setattr(suite, "_state", lambda root: state)
    monkeypatch.setattr(suite, "_save_state", lambda root, data: state.update(data))
    ic.record_at_lock(tmp_path, [line], brief=brief)
    gaps = ic.what_the_contract_checks_find(
        tmp_path, runner=lambda argv, category, where: {"returncode": str(code), "stdout": "", "stderr": stderr})
    return [g for g in gaps if "does not keep its interface contract" in g]


@pytest.mark.parametrize("line", ["AC-1 command tally -> exit 1", "AC-1 command tally <missing_file> -> exit 1"])
def test_another_failure_code_keeps_a_line_whose_code_the_brief_never_sets(tmp_path, monkeypatch, line):
    assert _released(tmp_path, monkeypatch, line, BRIEF_SETTING_NO_CODE, code=2, stderr="usage: tally <file>\n") == []


def test_a_code_the_brief_sets_is_still_held_exactly(tmp_path, monkeypatch):
    broken = _released(tmp_path, monkeypatch, "AC-1 command tally <missing_file> -> exit 1", BRIEF_SETTING_THE_CODE,
                       code=2, stderr="error: no such file\n")

    assert len(broken) == 1 and "AC-1" in broken[0] and "exited 2" in broken[0]


def test_a_success_never_keeps_a_failure_line(tmp_path, monkeypatch):
    broken = _released(tmp_path, monkeypatch, "AC-1 command tally <missing_file> -> exit 1", BRIEF_SETTING_NO_CODE,
                       code=0)

    assert len(broken) == 1 and "AC-1" in broken[0] and "exited 0" in broken[0]


@pytest.mark.parametrize("crash", [PYTHON_CRASH, NODE_CRASH, RUST_CRASH, JAVA_CRASH])
@pytest.mark.parametrize("brief", [BRIEF_SETTING_NO_CODE, BRIEF_SETTING_THE_CODE])
def test_a_crash_s_traceback_is_never_a_refusal(tmp_path, monkeypatch, crash, brief):
    broken = _released(tmp_path, monkeypatch, "AC-1 command tally <missing_file> -> exit 1", brief,
                       code=1, stderr=crash)

    assert len(broken) == 1 and "AC-1" in broken[0] and "traceback" in broken[0]


def test_a_success_line_is_still_held_to_zero(tmp_path, monkeypatch):
    broken = _released(tmp_path, monkeypatch, "AC-2 command tally --help -> exit 0", BRIEF_SETTING_NO_CODE, code=2)

    assert len(broken) == 1 and "AC-2" in broken[0] and "exited 2" in broken[0]


@pytest.mark.parametrize("text, codes", [
    (BRIEF_SETTING_NO_CODE, set()),
    ("It exits non-zero on any error.", set()),
    (BRIEF_SETTING_THE_CODE, {1}),
    ("A missing file gives exit code 2.", {2}),
    ("Errors go to standard error with an exit code of 3.", {3}),
    ("It returns exit codes 1 and 2 for a missing and an unreadable file.", {1, 2}),
    ("It exits 0 on success and 2 on a usage error.", {0, 2}),
    ("It prints 3 for a file with three rows.", set()),
])
def test_the_exit_codes_a_brief_sets_are_read_from_its_words(text, codes):
    assert ic.exit_codes_the_brief_sets(text) == codes
