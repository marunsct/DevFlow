"""A contract command line of a product with no stack record runs in the project's folder, not the workspace root.

Measured on one release (hidden 9/9): the custom setup could not be proven, so no stack contract was written, the
line `npm test -> exit 0` ran in the workspace root, found no manifest there, and the delivery said the product does
not keep its interface contract.
"""
from __future__ import annotations

import os
import subprocess
import sys

from app.acceptance import interface_contract as ic
from app.acceptance import suite
from app.tools import sandbox
from app.tools.repository import PROJECT_MARKER


def test_the_line_runs_where_the_project_is(tmp_path, monkeypatch):
    (tmp_path / "tool").mkdir()
    (tmp_path / "tool" / "greet.py").write_text("print('hello')\n")
    (tmp_path / PROJECT_MARKER).write_text("tool\n")
    state: dict = {}
    monkeypatch.setattr(suite, "_state", lambda root: state)
    monkeypatch.setattr(suite, "_save_state", lambda root, data: state.update(data))
    ic.record_at_lock(tmp_path, ["AC-1 command python greet.py -> exit 0"])
    folders: list[str] = []

    def runner(argv, category, working_directory):
        folders.append(working_directory)
        allowed = sandbox.validate_command(argv, "testing_specialist", tmp_path)
        local = [sys.executable, *allowed[1:]] if os.path.basename(allowed[0]) in ("python", "python3") else allowed
        done = subprocess.run(local, cwd=tmp_path / working_directory, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=60)
        return {"returncode": done.returncode, "stdout": done.stdout}

    gaps = [g for g in ic.what_the_contract_checks_find(tmp_path, runner=runner) if "does not keep" in g]

    assert gaps == []
    assert folders == ["tool"]
