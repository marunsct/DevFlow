"""A suite ended at the time limit wrote no report because it was ended, and is told so.

Measured: a page suite written before its product waited out every test's own limit, was ended at the command's, and
the writer was told "the fault is how that command asks for its report" - a setting that was right.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from app.acceptance import suite

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def _problem(root: Path, code: str) -> str:
    project = root / "app"
    (project / "acceptance").mkdir(parents=True)
    (project / "acceptance" / "run.json").write_text(json.dumps({"command": ["run"], "report": "out/first.xml"}))
    (root / ".project-directory").write_text("app\n")

    def runner(argv, category, project):
        return {"returncode": code, "stdout": "Running 14 tests\n  3 failed"}

    return suite.run(root, runner=runner, save=False).problem


def test_it_says_the_run_was_ended_and_what_to_shorten(tmp_path: Path) -> None:
    problem = _problem(tmp_path, "124")

    assert "ended at its time limit" in problem
    assert "shorten how long a failing test waits" in problem
    assert "how that command asks for its report" not in problem
    assert not BANNED.search(problem)


def test_a_run_that_ended_by_itself_is_still_told_about_its_report(tmp_path: Path) -> None:
    assert "how that command asks for its report" in _problem(tmp_path, "1")
