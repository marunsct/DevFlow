"""A contract command line written in code quotes runs as its program at release (Fable review 2026-12-10, B8).

Measured on one command-line run: 16 contract lines were left unchecked at release with "'`python' is not permitted for
role 'testing_specialist'" - each line held its command in backticks, and the
command's opening backtick was read as part of the program's name.

The product is a small real program run as a process; only the sandbox's container is replaced, by a runner that asks
the sandbox's own rule what the testing role may run and then runs it locally.
"""
from __future__ import annotations

import os
import subprocess
import sys

import pytest

from app.acceptance import interface_contract as ic
from app.acceptance import suite
from app.stacks import contract, pack_named
from app.tools import sandbox

PROGRAM = (
    "import sys\n"
    "name = sys.argv[1]\n"
    "try:\n"
    "    text = open(name, encoding='utf-8').read()\n"
    "except OSError:\n"
    "    sys.exit(2)\n"
    "print('words:', len(text.split()))\n"
)


def _released(tmp_path, monkeypatch, lines):
    package = tmp_path / "tool" / "wordstats"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("")
    (package / "__main__.py").write_text(PROGRAM)
    contract.write(tmp_path, pack_named("python-cli"), "tool", "Word Statistics", "wordstats")
    state: dict = {}
    monkeypatch.setattr(suite, "_state", lambda root: state)
    monkeypatch.setattr(suite, "_save_state", lambda root, data: state.update(data))
    ic.record_at_lock(tmp_path, lines)
    ran: list[list[str]] = []

    def runner(argv, category, working_directory):
        try:
            allowed = sandbox.validate_command(argv, "testing_specialist", tmp_path)
        except sandbox.CommandNotAllowed as refused:
            return {"error": str(refused)}
        ran.append(allowed)
        local = [sys.executable, *allowed[1:]] if os.path.basename(allowed[0]) in ("python", "python3") else allowed
        done = subprocess.run(local, cwd=tmp_path / working_directory, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=60)
        return {"returncode": done.returncode, "stdout": done.stdout}

    return runner, ran


@pytest.mark.parametrize("line", [
    "AC-1 command `python -m wordstats <missing_file>` -> exit 2",
    "- AC-1 command `python -m wordstats <missing_file>` -> exit 2",
    "AC-1 command ``python -m wordstats <missing_file>`` -> exit 2",
    "AC-1 command `python -m wordstats no-such-input.txt` -> exit 2",
])
def test_a_command_in_code_quotes_is_run_and_kept(tmp_path, monkeypatch, line):
    runner, ran = _released(tmp_path, monkeypatch, [line])

    gaps = [g for g in ic.what_the_contract_checks_find(tmp_path, runner=runner) if "interface contract" in g]

    assert gaps == []
    assert len(ran) == 1 and ran[0][1:3] == ["-m", "wordstats"] and "`" not in " ".join(ran[0])


def test_a_command_in_code_quotes_that_breaks_its_line_is_still_a_broken_contract(tmp_path, monkeypatch):
    runner, _ = _released(tmp_path, monkeypatch, ["AC-1 command `python -m wordstats <missing_file>` -> exit 0"])

    gaps = ic.what_the_contract_checks_find(tmp_path, runner=runner)

    assert any("does not keep" in g and "exited 2" in g for g in gaps)
