"""A CI file leaves out the one case of a parametrized test a dispute ruled wrong, and runs the others (LF.2470)."""
from __future__ import annotations

import subprocess
import sys

from app.stacks.packs import _python

TESTS = '''import pytest


@pytest.mark.parametrize("n", ["may-3", "june-4"])
def test_total(n):
    assert n == "june-4"
'''


def test_the_command_skips_that_case_alone(tmp_path):
    (tmp_path / "test_report.py").write_text(TESTS)

    command = _python.pytest_exclusion([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], ["test_total[may-3]"])
    done = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True, check=False)

    assert done.returncode == 0 and "1 passed, 1 deselected" in done.stdout


def test_a_case_the_runner_s_expression_cannot_hold_is_left_in():
    assert _python.pytest_exclusion(["pytest"], ["test_total[c d]"]) is None
