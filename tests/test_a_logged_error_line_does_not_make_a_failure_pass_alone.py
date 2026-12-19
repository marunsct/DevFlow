"""A failed test is rerun alone by its own name, whatever error lines it logged.

Measured: a failing test logged a line starting `ERROR`; the suite script took the line for a test's name, pytest
refused it as a file that does not exist, nothing was rerun, and every failure was reported as passing alone.
"""
from __future__ import annotations

from pathlib import Path

from tests.test_the_release_candidate_is_planned_cut_and_judged_by_commands import _a_loop_tree, _loop

FAILS_AND_LOGS = """
import logging


def test_fails():
    logging.getLogger("websockets.server").error("opening handshake failed")
    assert False
"""


def test_a_test_that_fails_alone_is_said_to_fail_alone(tmp_path: Path) -> None:
    loop = _a_loop_tree(tmp_path)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_one.py").write_text(FAILS_AND_LOGS)

    said = _loop(loop, "suite").stdout

    assert "FAILED alone too: tests/test_one.py::test_fails" in said
    assert "passed alone" not in said
