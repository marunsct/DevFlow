"""A contract command line is run at release through the product's own program, with values for its placeholders.

Measured on one release of a command-line tool (LF.1741): the six command lines were `wordstats <file> -> exit 0`,
`wordstats - -> exit 0`, `wordstats <missing_file> -> exit 2` and the like. Five were left unchecked as naming a
placeholder, the sixth was refused as "'wordstats' is not permitted for role 'testing_specialist'", and the release
checked none - as on every one of 31 releases of command-line products whose lines named `<file>` or a bare `N`.

Here the product is a small real program run as a process; only the sandbox's container is replaced, by a runner
that asks the sandbox's own rule what the testing role may run and then runs it locally.
"""
from __future__ import annotations

import os
import subprocess
import sys
import textwrap

import pytest

from app.acceptance import interface_contract as ic
from app.acceptance import suite
from app.stacks import contract, pack_named
from app.tools import sandbox

LINES = [
    "AC-1 command wordstats <file> -> exit 0",
    "AC-4 command wordstats - -> exit 0",
    "AC-5 command wordstats <missing_file> -> exit 2",
    "AC-8 command wordstats --top N <file> -> exit 0",
]

PROGRAM = textwrap.dedent('''
    import sys

    def main(argv):
        args = [a for a in argv if a != "--json"]
        top = None
        if args[:1] == ["--top"]:
            top, args = int(args[1]), args[2:]
        name = args[0]
        if name == "-":
            text = sys.stdin.read()
        else:
            try:
                text = open(name, encoding="utf-8").read()
            except OSError:
                print(f"Error: cannot read file {name!r}", file=sys.stderr)
                return MISSING_EXIT
        words = text.split()
        if top is not None:
            for word in sorted(set(words))[:top]:
                print(word, words.count(word))
        else:
            print(f"words: {len(words)}")
        return 0

    sys.exit(main(sys.argv[1:]))
''')


def _a_released_tool(tmp_path, monkeypatch, missing_exit: int = 2, brief: str | None = None):
    package = tmp_path / "tool" / "wordstats"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("")
    (package / "__main__.py").write_text(PROGRAM.replace("MISSING_EXIT", str(missing_exit)))
    contract.write(tmp_path, pack_named("python-cli"), "tool", "Word Statistics", "wordstats")
    state: dict = {}
    monkeypatch.setattr(suite, "_state", lambda root: state)
    monkeypatch.setattr(suite, "_save_state", lambda root, data: state.update(data))
    ic.record_at_lock(tmp_path, LINES, brief=brief)
    ran: list[list[str]] = []

    def runner(argv, category, working_directory):
        try:
            allowed = sandbox.validate_command(argv, "testing_specialist", tmp_path)
        except sandbox.CommandNotAllowed as refused:
            return {"error": str(refused)}
        ran.append(allowed)
        # The product's own environment is the container's; here the interpreter running the suite stands in for it.
        local = [sys.executable, *allowed[1:]] if os.path.basename(allowed[0]) in ("python", "python3") else allowed
        done = subprocess.run(local, cwd=tmp_path / working_directory, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=60)
        return {"returncode": done.returncode, "stdout": done.stdout}

    return runner, ran


def _the_contract_gaps(gaps: list[str]) -> list[str]:
    return [g for g in gaps if "interface contract" in g]


def test_every_line_naming_the_program_and_a_file_is_checked_through_its_own_entry_point(tmp_path, monkeypatch):
    runner, ran = _a_released_tool(tmp_path, monkeypatch)

    gaps = _the_contract_gaps(ic.what_the_contract_checks_find(tmp_path, runner=runner))

    # The `-` line reads standard input, which the release gives a command none of: named unchecked, not run (LF.2060).
    assert len(gaps) == 1 and "not checked" in gaps[0] and "AC-4" in gaps[0] and "standard input" in gaps[0]
    assert len(ran) == 3 and all(argv[:3] == [".venv/bin/python", "-m", "wordstats"] for argv in ran)
    assert not (tmp_path / "tool" / ic.SAMPLE_FILE).exists()


def test_a_missing_file_answered_with_another_exit_the_brief_sets_is_a_broken_contract(tmp_path, monkeypatch):
    runner, _ = _a_released_tool(tmp_path, monkeypatch, missing_exit=1,
                                 brief="A file that does not exist prints an error and exits with status 2.")

    gaps = [g for g in ic.what_the_contract_checks_find(tmp_path, runner=runner) if "does not keep" in g]

    assert len(gaps) == 1
    assert "does not keep its interface contract" in gaps[0] and "AC-5" in gaps[0] and "exited 1" in gaps[0]


@pytest.mark.parametrize("command", [
    "wordstats --top=N <file>",
    "wordstats --format <style> <file>",
    "wordstats <file> ...",
])
def test_a_placeholder_with_no_value_to_give_is_still_left_unchecked(command):
    failed, unchecked, ran = [], [], []
    check = ic.parse([f"AC-1 command {command} -> exit 0"])[0][0]

    ic._run_each_command([check], "tool", lambda argv, c, w: ran.append(argv) or {"returncode": 2}, failed, unchecked)

    assert ran == [] and failed == [] and "names a placeholder" in unchecked[0]


def test_a_line_run_with_the_sample_file_that_exits_otherwise_is_unchecked_not_broken():
    """The sample is a few words of text; a line about `<file>` may mean a kind of file it is not."""
    failed, unchecked = [], []
    check = ic.parse(["AC-1 command wordstats <file> -> exit 0"])[0][0]

    ic._run_each_command([check], "tool", lambda argv, c, w: {"returncode": 1}, failed, unchecked)

    assert failed == [] and "sample" in unchecked[0] and "exited 1" in unchecked[0]
