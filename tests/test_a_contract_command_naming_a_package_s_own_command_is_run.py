"""A contract command line naming a command the shipped package declares is run through the file it declares.

Measured across scored runs: 89 command lines were left unchecked at release because the check may not run a program
of that name (`split trip.txt`, `hours 2026.txt`): only one pack said how its program is run, though each of these
products' own `package.json` named the command and the file.

The product here is a small real program run as a process; only the sandbox's container is replaced, by a runner that
asks the sandbox's own rule what the testing role may run and then runs it locally.
"""
from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from app.acceptance import interface_contract as ic
from app.acceptance import suite
from app.stacks import contract, pack_named
from app.tools import sandbox

LINES = [
    "AC-1 command split <file> -> exit 0",
    "AC-5 command split <missing_file> -> exit 2",
]

PROGRAM = """const fs = require('fs');
try { fs.readFileSync(process.argv[2], 'utf8'); console.log('ok'); }
catch (e) { console.error('cannot read'); process.exit(MISSING_EXIT); }
"""

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")


def _a_released_tool(tmp_path, monkeypatch, bin_map, missing_exit: int = 2):
    project = tmp_path / "split"
    (project / "bin").mkdir(parents=True)
    (project / "bin" / "split.js").write_text(PROGRAM.replace("MISSING_EXIT", str(missing_exit)))
    (project / "package.json").write_text(json.dumps({"name": "split", "bin": bin_map}))
    contract.write(tmp_path, pack_named("node-cli"), "split", "Split", "split")
    state: dict = {}
    monkeypatch.setattr(suite, "_state", lambda root: state)
    monkeypatch.setattr(suite, "_save_state", lambda root, data: state.update(data))
    ic.record_at_lock(tmp_path, LINES, brief="A file that does not exist exits with status 2.")
    ran: list[list[str]] = []

    def runner(argv, category, working_directory):
        try:
            allowed = sandbox.validate_command(argv, "testing_specialist", tmp_path)
        except sandbox.CommandNotAllowed as refused:
            return {"error": str(refused)}
        ran.append(list(allowed))
        done = subprocess.run(allowed, cwd=tmp_path / working_directory, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=60)
        return {"returncode": done.returncode, "stdout": done.stdout}

    return runner, ran


def _gaps(tmp_path, runner):
    return [g for g in ic.what_the_contract_checks_find(tmp_path, runner=runner) if "interface contract" in g]


@pytest.mark.parametrize("bin_map", [{"split": "bin/split.js"}, "./bin/split.js"], ids=["a map", "one file"])
def test_the_declared_command_is_run_through_its_file(tmp_path, monkeypatch, bin_map):
    runner, ran = _a_released_tool(tmp_path, monkeypatch, bin_map)

    assert _gaps(tmp_path, runner) == []
    assert len(ran) == 2 and all(argv[:2] == ["node", "bin/split.js"] for argv in ran)


def test_a_declared_command_that_answers_otherwise_is_a_broken_contract(tmp_path, monkeypatch):
    runner, _ = _a_released_tool(tmp_path, monkeypatch, {"split": "bin/split.js"}, missing_exit=1)

    gaps = [g for g in _gaps(tmp_path, runner) if "does not keep" in g]

    assert len(gaps) == 1 and "AC-5" in gaps[0]


@pytest.mark.parametrize("bin_map", [{"split": "bin/gone.js"}, {"split": "../outside.js"}],
                         ids=["a file not shipped", "a file outside the project"])
def test_a_command_whose_file_is_not_in_the_product_is_left_unchecked(tmp_path, monkeypatch, bin_map):
    (tmp_path / "outside.js").write_text("")
    runner, ran = _a_released_tool(tmp_path, monkeypatch, bin_map)

    gaps = _gaps(tmp_path, runner)

    assert ran == [] and len(gaps) == 1 and "not checked" in gaps[0]
