"""A contract command line is charged to the product only where the product is what broke it.

Measured on three delivered products that passed every hidden test. One line linked the tool into the machine's
program folder, read-only in the sandbox, and was "a broken contract" (exit 226). One gave wrong figures for the
brief's own sample: the locked suite expected, and the product printed, the right ones. One started the service by its
start file, and was "not checked", since the testing role may run no shell, though every locked test had just been run
against the product started by that file.
"""
from __future__ import annotations

import json

import pytest

from app.acceptance import interface_contract, suite
from app.stacks import contract, pack_named
from app.stacks.custom_setup import PROVEN_SETUP

BALANCES = "AC-3 command splitter sample.csv -> stdout 'anna +40.00 ben +15.25 cara -15.25' exit 0"
PRINTED = {"returncode": "0", "stdout": "anna +40.00\nben -4.75\ncara -35.25\n"}


def _checked(tmp_path, line: str, outcome: dict, *, pack: str = "python-cli", failed_tests: int = 0,
             locked_text: str = "") -> tuple[list[str], list[str]]:
    contract.write(tmp_path, pack_named(pack), "product", "Product")
    spec = tmp_path / "product" / "acceptance" / "test_product.py"
    spec.parent.mkdir(parents=True)
    spec.write_text(f"def test_it():\n    '[AC-3]'\n    expected = {locked_text!r}\n")
    (tmp_path / "product" / "sample.csv").write_text("anna,40\n")
    suite.lock(tmp_path)
    (tmp_path / suite.RESULT_FILE).write_text(json.dumps({"ran": True, "passed": 9, "failed": failed_tests}))
    checks, unreadable = interface_contract.parse([line])
    assert unreadable == []
    failed: list[str] = []
    unchecked: list[str] = []
    interface_contract._run_each_command(checks, "product", lambda argv, category, where: dict(outcome), failed,
                                         unchecked, root=tmp_path)
    return failed, unchecked


@pytest.mark.parametrize("outcome", [
    {"returncode": "226", "stderr": "error code EROFS\nerror syscall symlink\nerror EROFS: read-only file system"},
    {"returncode": "1", "stderr": "OSError: [Errno 28] No space left on device: '/tmp/x'"},
    {"returncode": "1", "stderr": "error Error: EACCES: permission denied, symlink '../x' -> '/usr/local/lib/x'"},
])
def test_a_command_the_sandbox_refused_is_not_checked(tmp_path, outcome):
    failed, (said,) = _checked(tmp_path, "AC-9 command splitter --install -> exit 0", outcome)

    assert failed == [] and "the place it was run in refused it" in said


def test_a_command_the_product_failed_still_breaks_the_line(tmp_path):
    outcome = {"returncode": "1", "stderr": "PermissionError: [Errno 13] Permission denied: 'data/notes.json'"}

    failed, unchecked = _checked(tmp_path, "AC-9 command splitter --install -> exit 0", outcome)

    assert len(failed) == 1 and unchecked == []


def test_an_example_the_passing_suite_contradicts_is_the_specification_s_fault(tmp_path):
    failed, (said,) = _checked(tmp_path, BALANCES, PRINTED, locked_text=PRINTED["stdout"])

    assert failed == [] and "the specification's example differs from the locked suite" in said


@pytest.mark.parametrize(("locked_text", "failed_tests"), [
    ("nothing of the kind", 0),
    ("anna +40.00\nben +15.25\ncara -15.25\n", 0),
    (PRINTED["stdout"], 1),
], ids=["no test expects it", "a test expects the line's text", "the suite does not pass"])
def test_an_example_the_suite_does_not_contradict_still_breaks_the_line(tmp_path, locked_text, failed_tests):
    failed, unchecked = _checked(tmp_path, BALANCES, PRINTED, locked_text=locked_text, failed_tests=failed_tests)

    assert len(failed) == 1 and unchecked == []


REFUSED = {"error": "'sh' is not permitted for role 'testing_specialist'"}


def _a_service(tmp_path):
    (tmp_path / "product").mkdir()
    (tmp_path / "product" / "start.sh").write_text("#!/bin/sh\nexec python3 server.py\n")


@pytest.mark.parametrize("command", ["sh start.sh", "bash product/start.sh", "PORT=8080 DATA_DIR=data sh start.sh"])
def test_a_line_that_starts_the_service_is_kept_by_the_suite_s_own_start(tmp_path, command):
    _a_service(tmp_path)

    assert _checked(tmp_path, f"AC-1 command {command} -> exit 0", REFUSED, pack="python-http-api") == ([], [])


@pytest.mark.parametrize(("line", "failed_tests"), [
    ("AC-1 command sh start.sh -> exit 0", 1),
    ("AC-2 command env -u PORT sh start.sh -> exit 1", 0),
], ids=["a start nothing proved", "a refusal to start"])
def test_a_start_line_nothing_proved_is_still_named_unchecked(tmp_path, line, failed_tests):
    _a_service(tmp_path)

    failed, unchecked = _checked(tmp_path, line, REFUSED, pack="python-http-api", failed_tests=failed_tests)

    assert failed == [] and len(unchecked) == 1


SETUP = {
    "kind": "cli", "language": "python", "install": [], "unit_test": ["python3", "-m", "pytest", "tests"],
    "acceptance_test": ["python3", "-m", "pytest", "acceptance"], "unit_report": "test-results/unit.xml",
    "acceptance_report": "test-results/acceptance.xml", "unit_dir": "tests", "acceptance_dir": "acceptance",
    "unit_pattern": "test_*.py", "acceptance_pattern": "test_*.py", "kept": {},
}


def _argv_of_the_tool(tmp_path, main: str) -> list[str]:
    (tmp_path / "product" / "tally").mkdir(parents=True)
    (tmp_path / "product" / "tally" / main).write_text("print('words: 3')\n")
    (tmp_path / "product" / "sample.txt").write_text("a b c\n")
    (tmp_path / ".harness").mkdir()
    from app.stacks.custom_setup import pack_from

    contract.write(tmp_path, pack_from({"pack": PROVEN_SETUP, "setup": SETUP}), "product", "Product", "tally",
                   extra={"setup": SETUP})
    checks, _ = interface_contract.parse(["AC-1 command tally sample.txt -> exit 0"])
    ran: list[list[str]] = []

    def runner(argv, category, where):
        ran.append(list(argv))
        return {"returncode": "0", "stdout": "words: 3\n"}

    interface_contract._the_commands_kept(checks, tmp_path, "product", runner)
    return ran[0]


def test_a_tool_on_a_proven_setup_is_run_as_the_pack_of_its_kind_runs_one(tmp_path):
    """Measured: ten contract lines of a command-line tool shipped unchecked, its own name "not permitted"."""
    assert _argv_of_the_tool(tmp_path, "__main__.py") == [".venv/bin/python", "-m", "tally", "sample.txt"]


def test_a_tool_without_the_file_that_pack_runs_is_run_as_written(tmp_path):
    assert _argv_of_the_tool(tmp_path, "cli.py") == ["tally", "sample.txt"]
