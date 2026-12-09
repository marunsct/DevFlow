"""A deliberate change is run as written, never as the change before it.

Measured on one release: the locked suite was said not to notice a library's `False` made `True`, while the same change
made by hand failed 15 tests. Two changes of the same size, written to one file within one second, look the same to
Python's bytecode cache (it keys on the file's time to the second and its size), so the second ran the first's code.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

from app.acceptance.mutation import apply

MODULE = "FIRST = False\nSECOND = False\n"


def _what_python_runs(folder) -> str:
    environment = {key: value for key, value in os.environ.items() if key != "PYTHONDONTWRITEBYTECODE"}
    return subprocess.run(
        [sys.executable, "-c", "import flags; print(flags.FIRST, flags.SECOND)"],
        cwd=folder, env=environment, capture_output=True, text=True, check=True, timeout=30,
    ).stdout.strip()


def _at_the_start_of_a_second() -> None:
    """Room in the current second for the two changes, so on a cache keyed to the second they share one."""
    while time.time() % 1 > 0.3:
        pass


def test_a_second_change_written_within_the_second_of_the_first_is_run_as_itself(tmp_path):
    module = tmp_path / "flags.py"
    module.write_text(MODULE)
    _at_the_start_of_a_second()
    apply(tmp_path, {"file": "flags.py", "line": 1, "column": 8, "original": "False", "replacement": "True"})
    assert _what_python_runs(tmp_path) == "True False"
    module.write_text(MODULE)

    apply(tmp_path, {"file": "flags.py", "line": 2, "column": 9, "original": "False", "replacement": "True"})

    assert _what_python_runs(tmp_path) == "False True"
